"""Recherche sémantique dans l'index des tableaux validés."""

import sys

from llama_index.core import VectorStoreIndex

from read_pdf import CHEMIN_PDF, charger_documents
from reglages import (
    charger_environnement,
    creer_magasin_tableaux,
    creer_modele,
    message_sans_secret,
)

NOMBRE_RESULTATS = 3


def pages_du_pdf() -> set[str]:
    """Relit les numéros de page réellement extraits du PDF."""
    documents = charger_documents(CHEMIN_PDF)
    return {str(document.metadata.get("page_label")) for document in documents}


def afficher_resultat(rang: int, resultat, pages_valides: set[str]) -> None:
    """Affiche le passage, son score et ses références documentaires."""
    noeud = resultat.node
    metadonnees = noeud.metadata
    document = metadonnees.get("file_name", "inconnu")
    page = str(metadonnees.get("page_label", "inconnue"))
    numero = metadonnees.get("table_number", "inconnu")
    page_valide = page in pages_valides

    print(f"--- Résultat {rang} ---")
    print(f"Similarité cosinus : {resultat.score:.4f}")
    print(f"Identifiant : {noeud.node_id}")
    print(f"Tableau : {numero} ({metadonnees.get('table_id', 'inconnu')})")
    print(f"Ligne : {metadonnees.get('row_id', 'inconnue')}")
    print(f"Document : {document}")
    print(f"Page : {page}")
    print(f"Page présente dans le PDF : {'oui' if page_valide else 'non'}")
    print(f"Type : {metadonnees.get('content_type', 'inconnu')}")
    print("Passage :")
    print(noeud.text)
    print()


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print('Usage : python src/search_tables.py "votre question"')
        raise SystemExit(1)

    charger_environnement()
    pages_valides = pages_du_pdf()
    modele = creer_modele()
    index = VectorStoreIndex.from_vector_store(
        vector_store=creer_magasin_tableaux(),
        embed_model=modele,
    )
    resultats = index.as_retriever(similarity_top_k=NOMBRE_RESULTATS).retrieve(question)

    print(f"Question : {question}")
    print(f"Résultats : {len(resultats)}")
    print()
    if not resultats:
        raise RuntimeError("Aucun passage de tableau trouvé.")
    for rang, resultat in enumerate(resultats, start=1):
        afficher_resultat(rang, resultat, pages_valides)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
