"""Indexation des tableaux validés dans un index PGVector indépendant."""

import hashlib
import json
import os
import re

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
    TABLE_PHYSIQUE_TABLEAUX,
    charger_environnement,
    creer_magasin_tableaux,
    creer_modele,
    message_sans_secret,
)

MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
IDENTIFIANTS_LIGNE = {"layer_type", "model", "group"}


def charger_manifeste() -> dict:
    """Lit le manifeste d'extraction sans le modifier."""
    return json.loads(MANIFESTE.read_text(encoding="utf-8"))


def tableaux_valides(manifeste: dict) -> list[dict]:
    """Retient uniquement les tableaux dont le manifeste et le JSON disent VALIDATED."""
    retenus = []
    for element in manifeste["elements"]:
        if element.get("type") != "tableau":
            continue
        if element.get("status") != "VALIDATED":
            print(
                f"Table ignorée : {element['id']} "
                f"(statut manifeste {element.get('status')})."
            )
            continue
        chemin = RACINE / element["validated_path"]
        if not chemin.is_file():
            raise RuntimeError(f"JSON validé absent : {chemin}")
        tableau = json.loads(chemin.read_text(encoding="utf-8"))
        if tableau.get("status") != "VALIDATED":
            raise RuntimeError(
                f"{element['id']} n'a pas le statut VALIDATED dans son JSON."
            )
        if tableau.get("id") != element["id"]:
            raise RuntimeError(f"Identifiant incohérent pour {chemin.name}.")
        retenus.append(tableau)
        print(f"Table retenue : {tableau['id']}, page {tableau['page']}.")
    return retenus


def numero_table(tableau: dict) -> str:
    """Extrait le numéro depuis l'identifiant stable, par exemple table_1_page_6."""
    correspondance = re.fullmatch(r"table_(\d+)_page_\d+", tableau["id"])
    if not correspondance:
        raise RuntimeError(f"Identifiant de tableau inattendu : {tableau['id']}")
    return correspondance.group(1)


def libelle_ligne(ligne: dict) -> str:
    """Nom de la ligne tel qu'il est imprimé dans le tableau."""
    for cle in ("layer_type", "model", "group"):
        if ligne.get(cle):
            return str(ligne[cle])
    raise RuntimeError("Ligne sans nom de modèle ou de variante.")


def passage_ligne(tableau: dict, ligne: dict) -> str:
    """Linéarise une ligne sans transformer une cellule vide en zéro."""
    numero = numero_table(tableau)
    lignes = [
        (
            f"Table {numero}, identifiant {tableau['id']}, "
            f"page {tableau['page']}, document {tableau['source_file']}."
        ),
        f"Titre : {tableau['title']}",
        "Colonnes : "
        + " | ".join(
            entete["label"] for entete in tableau["headers"] if entete["label"]
        )
        + ".",
        f"Ligne : {libelle_ligne(ligne)}.",
    ]
    if ligne.get("span_text"):
        lignes.append(f"Note de la ligne : {ligne['span_text']}.")

    presentes = []
    absentes = []
    for entete in tableau["headers"]:
        if entete["id"] in IDENTIFIANTS_LIGNE or not entete["label"]:
            continue
        valeur = ligne.get(entete["id"])
        if valeur is None or valeur == "":
            absentes.append(entete["label"])
            continue
        presentes.append(f"{entete['label']} : {valeur}.")
    lignes.extend(presentes)

    if absentes:
        lignes.append(
            "Cellules non listées : " + ", ".join(absentes) + ". "
            "Ces cellules sont vides. Elles ne valent pas zéro."
        )
    regle = tableau.get("interpretation_rule")
    if regle:
        lignes.append(f"Règle d'interprétation : {regle}")
    return "\n".join(lignes)


def construire_noeuds(tableaux: list[dict]) -> list[TextNode]:
    """Crée un passage par ligne, avec les métadonnées de citation."""
    noeuds = []
    for tableau in tableaux:
        for rang, ligne in enumerate(tableau["rows"], start=1):
            texte = passage_ligne(tableau, ligne)
            row_id = f"{tableau['id']}_row_{rang:02d}"
            contenu = "|".join([tableau["id"], row_id, texte])
            metadonnees = {
                "file_name": tableau["source_file"],
                "page_label": str(tableau["page"]),
                "table_id": tableau["id"],
                "table_number": numero_table(tableau),
                "row_id": row_id,
                "content_type": "table",
            }
            noeud = TextNode(
                text=texte,
                id_=hashlib.sha256(contenu.encode("utf-8")).hexdigest(),
                metadata=metadonnees,
                excluded_embed_metadata_keys=list(metadonnees.keys()),
            )
            noeuds.append(noeud)
    return noeuds


def longueur_e5(tokenizer, texte: str) -> int:
    """Compte les tokens E5, préfixe de passage et tokens spéciaux inclus."""
    return len(
        tokenizer.encode(
            f"{PREFIXE_DOCUMENT}{texte}",
            add_special_tokens=True,
        )
    )


def controler_longueurs(modele, noeuds: list[TextNode]) -> None:
    """Refuse l'indexation si un passage dépasse la fenêtre E5."""
    tokenizer = modele._model.tokenizer
    longueurs = [longueur_e5(tokenizer, noeud.text) for noeud in noeuds]
    depasse = [
        (noeud.metadata["row_id"], taille)
        for noeud, taille in zip(noeuds, longueurs)
        if taille > LIMITE_TOKENS
    ]
    print(
        f"Passages : {len(noeuds)}. "
        f"Tokens E5 : min {min(longueurs)}, max {max(longueurs)}, limite {LIMITE_TOKENS}."
    )
    if depasse:
        for row_id, taille in depasse:
            print(f"- {row_id} : {taille} tokens.")
        raise RuntimeError("Un passage de tableau dépasse 512 tokens E5.")


def verifier_modele(modele) -> None:
    """Vérifie la dimension, la normalisation et les préfixes E5."""
    invites = modele._model.prompts
    if invites.get("text") != PREFIXE_DOCUMENT or invites.get("query") != PREFIXE_QUESTION:
        raise RuntimeError(f"Préfixes du modèle inattendus : {invites}")
    vecteur = modele.get_text_embedding("contrôle de dimension")
    norme = sum(valeur * valeur for valeur in vecteur) ** 0.5
    if len(vecteur) != DIMENSIONS or abs(norme - 1.0) > 0.01:
        raise RuntimeError(
            f"Embedding inattendu : dimension {len(vecteur)}, norme {norme:.4f}."
        )


def retirer_anciens_tableaux(magasin) -> None:
    """Supprime les passages de tableaux déjà présents dans cet index seulement."""
    magasin.delete_nodes(
        filters=MetadataFilters(
            filters=[
                MetadataFilter(
                    key="content_type",
                    value="table",
                    operator=FilterOperator.EQ,
                )
            ]
        )
    )


def compter_lignes(table: str) -> int:
    """Compte les lignes d'une table physique, sans afficher le mot de passe."""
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


def afficher_stockage(nombre_attendu: int, lignes_texte_avant: int) -> None:
    """Contrôle les vecteurs de tableaux et l'index textuel existant."""
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            curseur.execute(f"SELECT COUNT(*) FROM {TABLE_PHYSIQUE}")
            lignes_texte = curseur.fetchone()[0]
            curseur.execute(
                f"""
                SELECT
                    COUNT(*) AS lignes,
                    COUNT(DISTINCT node_id) AS identifiants,
                    COUNT(DISTINCT metadata_->>'row_id') AS lignes_tableau,
                    MIN(vector_dims(embedding)) AS dimension_min,
                    MAX(vector_dims(embedding)) AS dimension_max,
                    MIN(-(embedding <#> embedding)) AS produit_min,
                    MAX(-(embedding <#> embedding)) AS produit_max,
                    COUNT(*) FILTER (WHERE metadata_->>'content_type' = 'table') AS type_table,
                    COUNT(DISTINCT metadata_->>'table_id') AS tableaux,
                    COUNT(DISTINCT metadata_->>'file_name') AS documents
                FROM {TABLE_PHYSIQUE_TABLEAUX}
                """
            )
            (
                lignes,
                identifiants,
                lignes_tableau,
                dimension_min,
                dimension_max,
                produit_min,
                produit_max,
                type_table,
                tableaux,
                documents,
            ) = curseur.fetchone()
            curseur.execute(
                f"""
                SELECT metadata_->>'table_id', metadata_->>'page_label',
                       metadata_->>'row_id', metadata_->>'file_name'
                FROM {TABLE_PHYSIQUE_TABLEAUX}
                ORDER BY metadata_->>'row_id'
                """
            )
            references = curseur.fetchall()
    finally:
        connexion.close()

    print(f"Table physique des tableaux : {TABLE_PHYSIQUE_TABLEAUX}")
    print(f"Vecteurs stockés : {lignes}")
    print(f"Identifiants distincts : {identifiants}")
    print(f"row_id distincts : {lignes_tableau}")
    print(f"Dimensions : {dimension_min} à {dimension_max}")
    print(f"Produit scalaire : {produit_min:.4f} à {produit_max:.4f}")
    print(f"Passages content_type=table : {type_table}")
    print(f"Tableaux distincts : {tableaux}")
    print(f"Documents distincts : {documents}")
    print(f"Chunks textuels {TABLE_PHYSIQUE} : {lignes_texte} (avant : {lignes_texte_avant})")
    for table_id, page, row_id, fichier in references:
        print(f"- {row_id} | {table_id} | page {page} | {fichier}")

    if lignes != nombre_attendu or identifiants != nombre_attendu:
        raise RuntimeError("Le nombre de vecteurs ne correspond pas aux passages préparés.")
    if dimension_min != DIMENSIONS or dimension_max != DIMENSIONS:
        raise RuntimeError("Dimension différente de 384.")
    if lignes_texte != lignes_texte_avant:
        raise RuntimeError("L'index textuel existant a changé.")


def main() -> None:
    charger_environnement()
    manifeste = charger_manifeste()
    tableaux = tableaux_valides(manifeste)
    if not tableaux:
        raise RuntimeError("Aucun tableau validé à indexer.")

    noeuds = construire_noeuds(tableaux)
    modele = creer_modele()
    verifier_modele(modele)
    controler_longueurs(modele, noeuds)

    lignes_texte_avant = compter_lignes(TABLE_PHYSIQUE)
    magasin = creer_magasin_tableaux()
    retirer_anciens_tableaux(magasin)
    VectorStoreIndex(
        noeuds,
        storage_context=StorageContext.from_defaults(vector_store=magasin),
        embed_model=modele,
        show_progress=True,
    )
    afficher_stockage(len(noeuds), lignes_texte_avant)
    print(f"Tableaux indexés : {len(tableaux)}.")
    print("Indexation des tableaux terminée.")


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
