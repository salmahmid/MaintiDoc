"""Contrôle de couche texte sur des PDF synthétiques temporaires."""

import sys
import tempfile
from pathlib import Path

import pymupdf

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from extraction_pages import analyser_pdf, moteur_ocr_disponible  # noqa: E402


def ecrire(chemin: Path, avec_texte: bool) -> None:
    document = pymupdf.open()
    page = document.new_page()
    if avec_texte:
        page.insert_text((72, 72), "PAGE SYNTHETIQUE")
    document.save(chemin)
    document.close()


def test() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        dossier = Path(tmp)
        texte = dossier / "texte.pdf"
        vide = dossier / "vide.pdf"
        ecrire(texte, True)
        ecrire(vide, False)
        lu = analyser_pdf(texte)
        assert lu["pages_sans_texte"] == []
        assert lu["ocr"]["statut"] == "NON_REQUIS"
        blanc = analyser_pdf(vide)
        assert blanc["pages_sans_texte"] == [1]
        assert blanc["ocr"]["statut"] == "BLOQUE_MOTEUR_ABSENT"
        assert moteur_ocr_disponible() is False
    print("EXTRACTION_PAGES_OK")


if __name__ == "__main__":
    test()
