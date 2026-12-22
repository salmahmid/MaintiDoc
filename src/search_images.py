"""Recherche texte-image CLIP dans l'index des figures."""

import sys

from llama_index.core.vector_stores import VectorStoreQuery

from index_images import charger_clip, encoder_texte
from read_pdf import CHEMIN_PDF, charger_documents
from reglages import (
    charger_environnement,
    creer_magasin_images,
    message_sans_secret,
)

NOMBRE_RESULTATS = 3


def pages_du_pdf() -> set[str]:
    """Relit les numéros de page réellement extraits du PDF."""
    documents = charger_documents(CHEMIN_PDF)
    return {str(document.metadata.get("page_label")) for document in documents}


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print('Usage : python src/search_images.py "votre question en anglais"')
        raise SystemExit(1)

    charger_environnement()
    pages_valides = pages_du_pdf()
    modele, processeur = charger_clip()
    vecteur = encoder_texte(modele, processeur, question)
    del modele, processeur

    resultat = creer_magasin_images().query(
        VectorStoreQuery(
            query_embedding=vecteur,
            similarity_top_k=NOMBRE_RESULTATS,
        )
    )
    couples = sorted(
        zip(resultat.similarities, resultat.nodes, resultat.ids),
        key=lambda couple: couple[0],
        reverse=True,
    )

    print(f"Question : {question}")
    print(f"Résultats : {len(couples)}")
    print()
    if len(couples) != NOMBRE_RESULTATS:
        raise RuntimeError(f"{len(couples)} résultat(s) au lieu de {NOMBRE_RESULTATS}.")

    for rang, (score, noeud, identifiant) in enumerate(couples, start=1):
        metadonnees = noeud.metadata
        page = str(metadonnees.get("page_label", "inconnue"))
        print(f"--- Résultat {rang} ---")
        print(f"Similarité cosinus : {score:.4f}")
        print(f"Identifiant : {identifiant}")
        print(f"Figure : {metadonnees.get('figure_name', 'inconnue')}")
        print(f"Identifiant de figure : {metadonnees.get('figure_id', 'inconnu')}")
        print(f"Page : {page}")
        print(f"Page présente dans le PDF : {'oui' if page in pages_valides else 'non'}")
        print(f"Image : {metadonnees.get('image_path', 'inconnue')}")
        print(f"Document : {metadonnees.get('file_name', 'inconnu')}")
        print(f"Type : {metadonnees.get('content_type', 'inconnu')}")
        print()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
