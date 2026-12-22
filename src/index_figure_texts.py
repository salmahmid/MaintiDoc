"""Index E5 des textes documentaires des figures, hors des index existants."""

import hashlib
import json
import os

import psycopg2
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.schema import TextNode
from llama_index.core.vector_stores import (
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)

from reglages import (
    DIMENSIONS,
    LIMITE_TOKENS,
    PREFIXE_DOCUMENT,
    PREFIXE_QUESTION,
    RACINE,
    TABLE_PHYSIQUE,
    TABLE_PHYSIQUE_IMAGES,
    TABLE_PHYSIQUE_LEGENDES,
    TABLE_PHYSIQUE_TABLEAUX,
    charger_environnement,
    creer_magasin_legendes,
    creer_modele,
    message_sans_secret,
)

FICHIER_TEXTES = RACINE / "data" / "extracted" / "figures" / "figure_texts.json"
FIGURES_ATTENDUES = (
    "figure_1_page_3",
    "figure_2_left_page_4",
    "figure_2_right_page_4",
)


def charger_textes() -> list[dict]:
    """Lit les trois textes documentaires et vérifie leurs références."""
    figures = json.loads(FICHIER_TEXTES.read_text(encoding="utf-8"))
    identifiants = [figure["figure_id"] for figure in figures]
    if identifiants != list(FIGURES_ATTENDUES):
        raise RuntimeError(f"Figures inattendues : {identifiants}")
    for figure in figures:
        chemin = RACINE / figure["image_path"]
        if not chemin.is_file():
            raise RuntimeError(f"Image absente : {chemin}")
        if not figure["text"].strip() or not figure["caption"].strip():
            raise RuntimeError(f"Texte documentaire vide : {figure['figure_id']}")
    return figures


def construire_noeuds(figures: list[dict]) -> list[TextNode]:
    """Prépare un passage E5 par figure."""
    noeuds = []
    for figure in figures:
        metadonnees = {
            "file_name": figure["source_file"],
            "page_label": str(figure["page"]),
            "figure_id": figure["figure_id"],
            "figure_name": figure["figure_name"],
            "image_path": figure["image_path"],
            "content_type": "figure_text",
        }
        contenu = "|".join([figure["figure_id"], figure["text"]])
        noeuds.append(
            TextNode(
                text=figure["text"],
                id_=hashlib.sha256(contenu.encode("utf-8")).hexdigest(),
                metadata=metadonnees,
                excluded_embed_metadata_keys=list(metadonnees.keys()),
            )
        )
    return noeuds


def controler_longueurs(modele, noeuds: list[TextNode]) -> None:
    """Refuse l'indexation si un passage dépasse la fenêtre E5."""
    tokenizer = modele._model.tokenizer
    longueurs = [
        len(tokenizer.encode(f"{PREFIXE_DOCUMENT}{noeud.text}", add_special_tokens=True))
        for noeud in noeuds
    ]
    print(
        f"Passages : {len(noeuds)}. "
        f"Tokens E5 : min {min(longueurs)}, max {max(longueurs)}, limite {LIMITE_TOKENS}."
    )
    if max(longueurs) > LIMITE_TOKENS:
        raise RuntimeError("Un texte de figure dépasse 512 tokens E5.")


def verifier_modele(modele) -> None:
    """Vérifie les préfixes E5, la dimension et la normalisation."""
    invites = modele._model.prompts
    if invites.get("text") != PREFIXE_DOCUMENT or invites.get("query") != PREFIXE_QUESTION:
        raise RuntimeError(f"Préfixes du modèle inattendus : {invites}")
    vecteur = modele.get_text_embedding("contrôle de dimension")
    norme = sum(valeur * valeur for valeur in vecteur) ** 0.5
    if len(vecteur) != DIMENSIONS or abs(norme - 1.0) > 0.01:
        raise RuntimeError(
            f"Embedding inattendu : dimension {len(vecteur)}, norme {norme:.4f}."
        )


def compter(table: str) -> int:
    """Compte les lignes d'une table physique."""
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            curseur.execute(f"SELECT COUNT(*) FROM {table}")
            return curseur.fetchone()[0]
    finally:
        connexion.close()


def afficher_stockage(avant: dict[str, int]) -> None:
    """Contrôle les trois textes et l'intégrité des index déjà présents."""
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            comptes = {}
            for nom in (TABLE_PHYSIQUE, TABLE_PHYSIQUE_TABLEAUX, TABLE_PHYSIQUE_IMAGES):
                curseur.execute(f"SELECT COUNT(*) FROM {nom}")
                comptes[nom] = curseur.fetchone()[0]
            curseur.execute(
                f"""
                SELECT
                    COUNT(*) AS lignes,
                    COUNT(DISTINCT node_id) AS identifiants,
                    COUNT(DISTINCT metadata_->>'figure_id') AS figures,
                    MIN(vector_dims(embedding)) AS dimension_min,
                    MAX(vector_dims(embedding)) AS dimension_max,
                    MIN(-(embedding <#> embedding)) AS produit_min,
                    MAX(-(embedding <#> embedding)) AS produit_max
                FROM {TABLE_PHYSIQUE_LEGENDES}
                """
            )
            (
                lignes,
                identifiants,
                figures,
                dimension_min,
                dimension_max,
                produit_min,
                produit_max,
            ) = curseur.fetchone()
            curseur.execute(
                f"""
                SELECT metadata_->>'figure_id', metadata_->>'figure_name',
                       metadata_->>'page_label', metadata_->>'image_path',
                       metadata_->>'file_name', metadata_->>'content_type'
                FROM {TABLE_PHYSIQUE_LEGENDES}
                ORDER BY metadata_->>'figure_id'
                """
            )
            references = curseur.fetchall()
    finally:
        connexion.close()

    print(f"Table physique des légendes : {TABLE_PHYSIQUE_LEGENDES}")
    print(f"Vecteurs stockés : {lignes}")
    print(f"Identifiants distincts : {identifiants}")
    print(f"Figures distinctes : {figures}")
    print(f"Dimensions : {dimension_min} à {dimension_max}")
    print(f"Produit scalaire : {produit_min:.4f} à {produit_max:.4f}")
    for nom, valeur in comptes.items():
        print(f"{nom} : {valeur} (avant : {avant[nom]})")
    for figure_id, nom, page, chemin, fichier, type_contenu in references:
        print(
            f"- {figure_id} | {nom} | page {page} | {chemin} | "
            f"{fichier} | {type_contenu}"
        )

    if lignes != 3 or identifiants != 3 or figures != 3:
        raise RuntimeError("Le nombre de textes indexés n'est pas 3.")
    if dimension_min != DIMENSIONS or dimension_max != DIMENSIONS:
        raise RuntimeError("Dimension différente de 384.")
    if any(comptes[nom] != avant[nom] for nom in avant):
        raise RuntimeError("Un index existant a changé.")


def main() -> None:
    charger_environnement()
    figures = charger_textes()
    avant = {
        TABLE_PHYSIQUE: compter(TABLE_PHYSIQUE),
        TABLE_PHYSIQUE_TABLEAUX: compter(TABLE_PHYSIQUE_TABLEAUX),
        TABLE_PHYSIQUE_IMAGES: compter(TABLE_PHYSIQUE_IMAGES),
    }
    noeuds = construire_noeuds(figures)
    modele = creer_modele()
    verifier_modele(modele)
    controler_longueurs(modele, noeuds)
    magasin = creer_magasin_legendes()
    magasin.delete_nodes(
        filters=MetadataFilters(
            filters=[
                MetadataFilter(
                    key="content_type",
                    value="figure_text",
                    operator=FilterOperator.EQ,
                )
            ]
        )
    )
    VectorStoreIndex(
        noeuds,
        storage_context=StorageContext.from_defaults(vector_store=magasin),
        embed_model=modele,
        show_progress=True,
    )
    afficher_stockage(avant)
    print("Indexation des textes de figures terminée.")


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
