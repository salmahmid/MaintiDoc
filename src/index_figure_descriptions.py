"""Index E5 des descriptions de figures validées, hors des index existants."""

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
    TABLE_PHYSIQUE_DESCRIPTIONS,
    TABLE_PHYSIQUE_IMAGES,
    TABLE_PHYSIQUE_LEGENDES,
    TABLE_PHYSIQUE_TABLEAUX,
    charger_environnement,
    creer_magasin_descriptions,
    creer_modele,
    message_sans_secret,
)

DOSSIER = RACINE / "data" / "extracted" / "figures" / "descriptions_validated"
FIGURES_ATTENDUES = (
    "figure_1_page_3",
    "figure_2_left_page_4",
    "figure_2_right_page_4",
)
TABLES_EXISTANTES = (
    TABLE_PHYSIQUE,
    TABLE_PHYSIQUE_TABLEAUX,
    TABLE_PHYSIQUE_IMAGES,
    TABLE_PHYSIQUE_LEGENDES,
)


def charger_descriptions() -> list[dict]:
    """Lit uniquement les trois descriptions au statut VALIDATED."""
    descriptions = []
    for figure_id in FIGURES_ATTENDUES:
        chemin = DOSSIER / f"{figure_id}.json"
        if not chemin.is_file():
            raise RuntimeError(f"Description validée absente : {chemin}")
        description = json.loads(chemin.read_text(encoding="utf-8"))
        if description.get("validation_status") != "VALIDATED":
            raise RuntimeError(f"{figure_id} n'est pas au statut VALIDATED.")
        if description.get("figure_id") != figure_id:
            raise RuntimeError(f"Identifiant incohérent : {chemin.name}")
        if not (RACINE / description["image_path"]).is_file():
            raise RuntimeError(f"Image absente : {description['image_path']}")
        descriptions.append(description)
    return descriptions


def parties(description: dict) -> list[tuple[str, str]]:
    """Sépare le contenu observé sur l'image et les explications du PDF."""
    entete = (
        f"Figure {description['figure_id']}, page {description['page_label']}, "
        f"document {description['file_name']}, "
        f"image {description['image_path']}."
    )
    observe = "\n".join(
        [
            entete,
            "Partie : éléments observés dans l'image.",
            description["technical_description"],
            "Étiquettes visibles :",
            *[f"- {etiquette}" for etiquette in description["visible_labels"]],
            "Connexions visibles :",
            *[f"- {connexion}" for connexion in description["visible_connections"]],
        ]
    )
    documentaire = "\n".join(
        [
            entete,
            "Partie : explications issues du texte du PDF, non imprimées comme étiquettes du dessin.",
            *[f"- {explication}" for explication in description["documentary_explanations"]],
        ]
    )
    return [("visible", observe), ("documentary", documentaire)]


def decouper(tokenizer, figure_id: str, partie: str, texte: str) -> list[str]:
    """Découpe un passage trop long en conservant la référence sur chaque morceau."""
    lignes = [ligne for ligne in texte.split("\n") if ligne.strip()]
    if len(lignes) < 3:
        raise RuntimeError(f"{figure_id} / {partie} n'a pas de référence de document.")
    entete = "\n".join(lignes[:2])
    if longueur(tokenizer, entete) >= LIMITE_TOKENS:
        raise RuntimeError(f"La référence de {figure_id} dépasse {LIMITE_TOKENS} tokens.")
    if longueur(tokenizer, texte) <= LIMITE_TOKENS:
        return [texte]

    morceaux = []
    courant = entete
    for ligne in lignes[2:]:
        candidat = f"{courant}\n{ligne}"
        if longueur(tokenizer, candidat) <= LIMITE_TOKENS:
            courant = candidat
            continue
        if courant != entete:
            morceaux.append(courant)
            courant = f"{entete}\n{ligne}"
        if longueur(tokenizer, courant) > LIMITE_TOKENS:
            raise RuntimeError(
                f"{figure_id} / {partie} contient un bloc supérieur à {LIMITE_TOKENS} tokens. "
                "Aucune troncature n'a été appliquée."
            )
    if courant != entete:
        morceaux.append(courant)
    return morceaux


def longueur(tokenizer, texte: str) -> int:
    """Compte les tokens E5, préfixe de passage et tokens spéciaux inclus."""
    return len(tokenizer.encode(f"{PREFIXE_DOCUMENT}{texte}", add_special_tokens=True))


def construire_noeuds(tokenizer, descriptions: list[dict]) -> list[TextNode]:
    """Prépare les passages et leurs identifiants stables."""
    noeuds = []
    for description in descriptions:
        for partie, texte in parties(description):
            for rang, morceau in enumerate(
                decouper(tokenizer, description["figure_id"], partie, texte),
                start=1,
            ):
                passage_id = f"{description['figure_id']}_{partie}_{rang:02d}"
                metadonnees = {
                    "file_name": description["file_name"],
                    "page_label": str(description["page_label"]),
                    "figure_id": description["figure_id"],
                    "image_path": description["image_path"],
                    "content_type": "figure_description",
                    "description_part": partie,
                    "passage_id": passage_id,
                }
                noeuds.append(
                    TextNode(
                        text=morceau,
                        id_=hashlib.sha256(
                            f"{passage_id}|{morceau}".encode("utf-8")
                        ).hexdigest(),
                        metadata=metadonnees,
                        excluded_embed_metadata_keys=list(metadonnees.keys()),
                    )
                )
                print(f"{passage_id} : {longueur(tokenizer, morceau)} tokens E5.")
    return noeuds


def verifier_modele(modele) -> None:
    """Vérifie les préfixes, la dimension et la normalisation."""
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


def afficher_stockage(avant: dict[str, int], nombre_attendu: int) -> None:
    """Contrôle le nouvel index et les index déjà présents."""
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
            for nom in TABLES_EXISTANTES:
                curseur.execute(f"SELECT COUNT(*) FROM {nom}")
                comptes[nom] = curseur.fetchone()[0]
            curseur.execute(
                f"""
                SELECT
                    COUNT(*) AS lignes,
                    COUNT(DISTINCT node_id) AS identifiants,
                    COUNT(DISTINCT metadata_->>'passage_id') AS passages,
                    MIN(vector_dims(embedding)) AS dimension_min,
                    MAX(vector_dims(embedding)) AS dimension_max,
                    MIN(-(embedding <#> embedding)) AS produit_min,
                    MAX(-(embedding <#> embedding)) AS produit_max
                FROM {TABLE_PHYSIQUE_DESCRIPTIONS}
                """
            )
            ligne = curseur.fetchone()
            curseur.execute(
                f"""
                SELECT metadata_->>'passage_id', metadata_->>'figure_id',
                       metadata_->>'page_label', metadata_->>'file_name',
                       metadata_->>'content_type', metadata_->>'description_part'
                FROM {TABLE_PHYSIQUE_DESCRIPTIONS}
                ORDER BY metadata_->>'passage_id'
                """
            )
            references = curseur.fetchall()
    finally:
        connexion.close()

    lignes, identifiants, passages, dimension_min, dimension_max, produit_min, produit_max = ligne
    print(f"Table physique : {TABLE_PHYSIQUE_DESCRIPTIONS}")
    print(f"Vecteurs stockés : {lignes}")
    print(f"Identifiants distincts : {identifiants}")
    print(f"Passages distincts : {passages}")
    print(f"Dimensions : {dimension_min} à {dimension_max}")
    print(f"Produit scalaire : {produit_min:.4f} à {produit_max:.4f}")
    for nom, valeur in comptes.items():
        print(f"{nom} : {valeur} (avant : {avant[nom]})")
    for reference in references:
        print("- " + " | ".join(str(valeur) for valeur in reference))
    if lignes != nombre_attendu or identifiants != nombre_attendu or passages != nombre_attendu:
        raise RuntimeError("Le nombre de vecteurs ne correspond pas aux passages préparés.")
    if dimension_min != DIMENSIONS or dimension_max != DIMENSIONS:
        raise RuntimeError("Dimension différente de 384.")
    if any(comptes[nom] != avant[nom] for nom in avant):
        raise RuntimeError("Un index existant a changé.")


def main() -> None:
    charger_environnement()
    descriptions = charger_descriptions()
    avant = {nom: compter(nom) for nom in TABLES_EXISTANTES}
    modele = creer_modele()
    verifier_modele(modele)
    noeuds = construire_noeuds(modele._model.tokenizer, descriptions)
    if any(longueur(modele._model.tokenizer, noeud.text) > LIMITE_TOKENS for noeud in noeuds):
        raise RuntimeError("Un passage dépasse 512 tokens E5.")
    magasin = creer_magasin_descriptions()
    magasin.delete_nodes(
        filters=MetadataFilters(
            filters=[
                MetadataFilter(
                    key="content_type",
                    value="figure_description",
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
    afficher_stockage(avant, len(noeuds))
    print("Indexation des descriptions terminée.")


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
