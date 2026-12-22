"""Étape 1 : charger un PDF et extraire son texte avec LlamaIndex."""

from pathlib import Path

from llama_index.core import SimpleDirectoryReader

# Racine du projet MaintiDoc (dossier parent de src/).
RACINE = Path(__file__).resolve().parent.parent
CHEMIN_PDF = RACINE / "data" / "attention.pdf"


def charger_documents(chemin_pdf: Path):
    """Lit le PDF avec SimpleDirectoryReader et retourne les documents."""
    if not chemin_pdf.is_file():
        raise FileNotFoundError(
            f"Le fichier PDF est absent : {chemin_pdf}\n"
            "Placez attention.pdf dans le dossier data/ à la racine du projet."
        )

    try:
        # Un document LlamaIndex est produit par page (comportement par défaut).
        lecteur = SimpleDirectoryReader(
            input_files=[str(chemin_pdf)],
            raise_on_error=True,
        )
        return lecteur.load_data()
    except Exception as erreur:
        raise RuntimeError(
            f"Le fichier PDF est illisible : {chemin_pdf}\nDétail : {erreur}"
        ) from erreur


def main() -> None:
    documents = charger_documents(CHEMIN_PDF)

    if not documents:
        raise RuntimeError("Aucun document n'a été extrait du PDF.")

    texte = "\n".join(document.text or "" for document in documents)

    print("PDF chargé avec succès.")
    print(f"Nombre de documents extraits : {len(documents)}")
    print("--- 1 000 premiers caractères ---")
    print(texte[:1000])


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, RuntimeError) as erreur:
        print(f"Erreur : {erreur}")
        raise SystemExit(1)
