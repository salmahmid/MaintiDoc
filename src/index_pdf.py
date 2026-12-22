"""Étape 3 : embeddings locaux et indexation des chunks dans PGVector."""

import hashlib
import os

import psycopg2
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.vector_stores import (
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)

from chunk_pdf import decouper_documents
from read_pdf import CHEMIN_PDF, charger_documents
from reglages import (
    DIMENSIONS,
    LIMITE_TOKENS,
    PREFIXE_DOCUMENT,
    PREFIXE_QUESTION,
    TABLE_PHYSIQUE,
    charger_environnement,
    creer_magasin,
    creer_modele,
    message_sans_secret,
)


def identifiant_stable(noeud, rang: int) -> str:
    """Identifiant reproductible pour éviter les doublons entre deux exécutions."""
    contenu = "|".join(
        [
            str(noeud.metadata.get("file_name", "")),
            str(noeud.metadata.get("page_label", "")),
            str(rang),
            noeud.text or "",
        ]
    )
    return hashlib.sha256(contenu.encode("utf-8")).hexdigest()


def longueur_e5(tokenizer, texte: str) -> int:
    """Compte les tokens E5, préfixe de passage et tokens spéciaux inclus."""
    return len(
        tokenizer.encode(
            f"{PREFIXE_DOCUMENT}{texte}",
            add_special_tokens=True,
        )
    )


def controler_longueurs(modele, chunks) -> None:
    """Arrête l'indexation si un chunk ne tient pas dans la fenêtre du modèle."""
    tokenizer = modele._model.tokenizer
    longueurs = [longueur_e5(tokenizer, noeud.text or "") for noeud in chunks]
    depasse = [
        (rang, taille, chunks[rang - 1])
        for rang, taille in enumerate(longueurs, start=1)
        if taille > LIMITE_TOKENS
    ]

    print(f"Tokens E5 : min {min(longueurs)}, max {max(longueurs)}, limite {LIMITE_TOKENS}.")
    if not depasse:
        print("Aucun chunk ne dépasse la limite du modèle.")
        return

    print(f"{len(depasse)} chunk(s) dépassent la limite. Indexation annulée.")
    for rang, taille, noeud in depasse:
        print(
            f"- Chunk {rang}, page {noeud.metadata.get('page_label')} : "
            f"{taille} tokens."
        )
    print(
        "Le découpage validé compte en tokens tiktoken. E5 utilise son propre "
        "tokenizer et s'arrête à 512 tokens, préfixe et tokens spéciaux inclus.\n"
        "Correction proposée, à valider avant toute modification : baisser "
        "TAILLE_CHUNK dans src/chunk_pdf.py, par exemple à 256, puis relancer "
        "l'indexation. Le chunking validé n'a pas été modifié."
    )
    raise SystemExit(1)


def verifier_modele(modele) -> None:
    """Vérifie la dimension, la normalisation et le préfixe du modèle."""
    invites = modele._model.prompts
    if invites.get("text") != PREFIXE_DOCUMENT or invites.get("query") != PREFIXE_QUESTION:
        raise RuntimeError(f"Préfixes du modèle inattendus : {invites}")

    vecteur = modele.get_text_embedding("contrôle de dimension")
    norme = sum(valeur * valeur for valeur in vecteur) ** 0.5
    if len(vecteur) != DIMENSIONS:
        raise RuntimeError(f"Dimension inattendue : {len(vecteur)} au lieu de {DIMENSIONS}.")
    if abs(norme - 1.0) > 0.01:
        raise RuntimeError(f"Vecteur non normalisé, norme {norme:.4f}.")
    print(f"Modèle prêt : {DIMENSIONS} dimensions, norme {norme:.4f}.")


def retirer_ancien_document(magasin, noms_fichiers) -> None:
    """Supprime les chunks déjà indexés pour ces fichiers avant une nouvelle insertion."""
    for nom in sorted(noms_fichiers):
        magasin.delete_nodes(
            filters=MetadataFilters(
                filters=[
                    MetadataFilter(
                        key="file_name",
                        value=nom,
                        operator=FilterOperator.EQ,
                    )
                ]
            )
        )
        print(f"Anciens chunks retirés pour {nom}.")


def preparer_chunks(chunks) -> None:
    """Fixe les identifiants et réserve les métadonnées aux citations."""
    for rang, noeud in enumerate(chunks, start=1):
        noeud.id_ = identifiant_stable(noeud, rang)
        cles = list(noeud.metadata.keys())
        noeud.excluded_embed_metadata_keys = cles


def afficher_stockage() -> None:
    """Affiche le nombre de lignes et la dimension réellement stockés."""
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            curseur.execute(
                f"""
                SELECT
                    COUNT(*) AS lignes,
                    COUNT(DISTINCT node_id) AS identifiants,
                    MIN(vector_dims(embedding)) AS dimension_min,
                    MAX(vector_dims(embedding)) AS dimension_max,
                    MIN(-(embedding <#> embedding)) AS produit_min,
                    MAX(-(embedding <#> embedding)) AS produit_max
                FROM {TABLE_PHYSIQUE}
                """
            )
            lignes, identifiants, dimension_min, dimension_max, produit_min, produit_max = (
                curseur.fetchone()
            )
    finally:
        connexion.close()

    print(f"Lignes stockées : {lignes}")
    print(f"Identifiants distincts : {identifiants}")
    print(f"Dimensions : {dimension_min} à {dimension_max}")
    print(f"Produit scalaire d'un vecteur avec lui-même : {produit_min:.4f} à {produit_max:.4f}")


def main() -> None:
    charger_environnement()
    documents = charger_documents(CHEMIN_PDF)
    chunks = decouper_documents(documents)
    if not chunks:
        raise RuntimeError("Aucun chunk à indexer.")

    print(f"Chunks à indexer : {len(chunks)}")
    modele = creer_modele()
    verifier_modele(modele)
    controler_longueurs(modele, chunks)
    preparer_chunks(chunks)

    magasin = creer_magasin()
    noms = {noeud.metadata.get("file_name") for noeud in chunks if noeud.metadata.get("file_name")}
    retirer_ancien_document(magasin, noms)

    VectorStoreIndex(
        chunks,
        storage_context=StorageContext.from_defaults(vector_store=magasin),
        embed_model=modele,
        show_progress=True,
    )
    afficher_stockage()
    print("Indexation terminée.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
