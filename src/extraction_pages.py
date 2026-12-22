"""Détection de la couche texte d'un PDF. L'OCR n'est pas installé.

PyMuPDF lit le texte déjà présent. Une page sans texte reste marquée
bloquée tant que Tesseract n'est pas disponible sur la machine.
"""

import shutil
from pathlib import Path

import pymupdf

STATUT_OCR_NON_REQUIS = "NON_REQUIS"
STATUT_OCR_BLOQUE = "BLOQUE_MOTEUR_ABSENT"


def moteur_ocr_disponible() -> bool:
    """Vrai seulement si la commande tesseract est déjà installée."""
    return shutil.which("tesseract") is not None


def analyser_pdf(chemin: str | Path) -> dict:
    """Compte la couche texte de chaque page, sans télécharger d'OCR."""
    document = pymupdf.open(chemin)
    try:
        pages = []
        for numero, page in enumerate(document, start=1):
            texte = page.get_text("text").strip()
            pages.append(
                {
                    "page": numero,
                    "caracteres": len(texte),
                    "couche_texte": bool(texte),
                }
            )
    finally:
        document.close()
    sans_texte = [page["page"] for page in pages if not page["couche_texte"]]
    if not sans_texte:
        ocr = {"moteur": None, "statut": STATUT_OCR_NON_REQUIS, "detail": ""}
    elif moteur_ocr_disponible():
        ocr = {
            "moteur": "tesseract",
            "statut": "DISPONIBLE_NON_EXECUTE",
            "detail": "Le moteur est présent. Aucune reconnaissance n'est lancée par ce contrôle.",
        }
    else:
        ocr = {
            "moteur": None,
            "statut": STATUT_OCR_BLOQUE,
            "detail": "tesseract est absent. Aucun composant n'a été téléchargé.",
        }
    return {"pages": pages, "pages_sans_texte": sans_texte, "ocr": ocr}
