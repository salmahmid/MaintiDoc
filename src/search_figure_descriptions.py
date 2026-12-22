"""Recherche dans les descriptions de figures validées."""

import sys

from llama_index.core import VectorStoreIndex

from read_pdf import CHEMIN_PDF, charger_documents
from reglages import (
    charger_environnement,
    creer_magasin_descriptions,
    creer_modele,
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
        print('Usage : python src/search_figure_descriptions.py "votre question"')
        raise SystemExit(1)

    charger_environnement()
    pages_valides = pages_du_pdf()
    index = VectorStoreIndex.from_vector_store(
        vector_store=creer_magasin_descriptions(),
        embed_model=creer_modele(),
    )
    resultats = index.as_retriever(similarity_top_k=NOMBRE_RESULTATS).retrieve(question)
    print(f"Question : {question}")
    print(f"Résultats : {len(resultats)}")
    print()
    if len(resultats) != NOMBRE_RESULTATS:
        raise RuntimeError(f"{len(resultats)} résultat(s) au lieu de {NOMBRE_RESULTATS}.")
    for rang, resultat in enumerate(resultats, start=1):
        metadonnees = resultat.node.metadata
        page = str(metadonnees.get("page_label", "inconnue"))
        print(f"--- Résultat {rang} ---")
        print(f"Similarité cosinus : {resultat.score:.4f}")
        print(f"Identifiant : {resultat.node.node_id}")
        print(f"Passage : {metadonnees.get('passage_id', 'inconnu')}")
        print(f"Figure : {metadonnees.get('figure_id', 'inconnue')}")
        print(f"Partie : {metadonnees.get('description_part', 'inconnue')}")
        print(f"Page : {page}")
        print(f"Page présente dans le PDF : {'oui' if page in pages_valides else 'non'}")
        print(f"Document : {metadonnees.get('file_name', 'inconnu')}")
        print(f"Image : {metadonnees.get('image_path', 'inconnue')}")
        print(f"Type : {metadonnees.get('content_type', 'inconnu')}")
        print("Texte :")
        print(resultat.node.text)
        print()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
