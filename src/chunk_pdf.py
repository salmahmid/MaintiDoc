"""Étape 2 : découper le texte du PDF en chunks et conserver les métadonnées."""

from llama_index.core.node_parser import SentenceSplitter

from read_pdf import CHEMIN_PDF, charger_documents

# Taille validée : 448 tokens tiktoken, pour rester sous les 512 tokens E5.
TAILLE_CHUNK = 448
CHEVAUCHEMENT = 50
NOMBRE_APERCU = 3


def decouper_documents(documents):
    """Découpe chaque page en chunks et conserve ses métadonnées."""
    decoupeur = SentenceSplitter(
        chunk_size=TAILLE_CHUNK,
        chunk_overlap=CHEVAUCHEMENT,
    )
    return decoupeur.get_nodes_from_documents(documents)


def afficher_chunk(rang: int, noeud) -> None:
    """Affiche le texte d'un chunk et les métadonnées conservées."""
    metadonnees = noeud.metadata
    print(f"--- Chunk {rang} ---")
    print(f"Identifiant : {noeud.node_id}")
    print(f"Nom du fichier : {metadonnees.get('file_name', 'inconnu')}")
    print(f"Numéro de page : {metadonnees.get('page_label', 'inconnu')}")
    print("Métadonnées :")
    for cle in sorted(metadonnees):
        print(f"  {cle} : {metadonnees[cle]}")
    print("Texte :")
    print(noeud.text)
    print()


def main() -> None:
    documents = charger_documents(CHEMIN_PDF)
    if not documents:
        raise RuntimeError("Aucun document n'a été extrait du PDF.")

    try:
        chunks = decouper_documents(documents)
    except Exception as erreur:
        raise RuntimeError(f"Le découpage a échoué.\nDétail : {erreur}") from erreur

    if not chunks:
        raise RuntimeError("Aucun chunk n'a été produit.")

    print("Découpage terminé.")
    print(f"Documents sources : {len(documents)}")
    print(f"Nombre total de chunks : {len(chunks)}")
    print()

    for rang, noeud in enumerate(chunks[:NOMBRE_APERCU], start=1):
        afficher_chunk(rang, noeud)


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, RuntimeError) as erreur:
        print(f"Erreur : {erreur}")
        raise SystemExit(1)
