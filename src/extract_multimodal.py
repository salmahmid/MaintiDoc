"""Extraction des figures et des tableaux, sans indexation ni modèle."""

import json
import re
from pathlib import Path

import pymupdf
from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
CHEMIN_PDF = RACINE / "data" / "attention.pdf"
DOSSIER_IMAGES = RACINE / "data" / "extracted" / "images"
DOSSIER_TABLEAUX = RACINE / "data" / "extracted" / "tables"
CHEMIN_MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
NOM_SOURCE = "attention.pdf"
ZOOM_APERCU = 2

FIGURES_ATTENDUES = (
    {"page": 3, "nombre": 1, "noms": ("figure_1_page_3",)},
    {
        "page": 4,
        "nombre": 2,
        "noms": ("figure_2_left_page_4", "figure_2_right_page_4"),
    },
)
TABLEAUX_ATTENDUS = (
    {"numero": 1, "page": 6, "identifiant": "table_1_page_6"},
    {"numero": 2, "page": 8, "identifiant": "table_2_page_8"},
    {"numero": 3, "page": 9, "identifiant": "table_3_page_9"},
)


def chemin_relatif(chemin: Path) -> str:
    """Chemin du fichier extrait, relatif à la racine du projet."""
    return chemin.relative_to(RACINE).as_posix()


def normaliser_espaces(texte: str) -> str:
    """Réunit les espaces de justification sans changer les mots."""
    return re.sub(r"\s+", " ", texte).strip()


def legende(page, prefixe: str) -> str:
    """Retrouve le bloc de légende qui commence par Figure N ou Table N."""
    motif = re.compile(rf"^{re.escape(prefixe)}\s*:", re.IGNORECASE)
    for bloc in page.get_text("dict")["blocks"]:
        if bloc.get("type") != 0:
            continue
        texte = " ".join(
            span["text"]
            for ligne in bloc["lines"]
            for span in ligne["spans"]
        )
        texte = normaliser_espaces(texte)
        if motif.match(texte):
            return texte
    raise RuntimeError(f"Légende introuvable : {prefixe}, page {page.number + 1}.")


def verifier_png(chemin: Path, largeur: int, hauteur: int) -> None:
    """Contrôle la signature, l'ouverture et les dimensions du PNG original."""
    signature = chemin.read_bytes()[:8]
    if signature != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"PNG invalide : {chemin.name}")
    with Image.open(chemin) as image:
        image.verify()
    with Image.open(chemin) as image:
        image.load()
        if image.format != "PNG" or image.size != (largeur, hauteur):
            raise RuntimeError(
                f"Dimensions inattendues pour {chemin.name} : {image.size}."
            )


def extraire_figures(document) -> list[dict]:
    """Écrit les trois PNG embarqués, sans les recompresser."""
    DOSSIER_IMAGES.mkdir(parents=True, exist_ok=True)
    elements = []
    for attente in FIGURES_ATTENDUES:
        page = document[attente["page"] - 1]
        images = sorted(
            page.get_image_info(xrefs=True),
            key=lambda info: info["bbox"][0],
        )
        if len(images) != attente["nombre"]:
            raise RuntimeError(
                f"Page {attente['page']} : {len(images)} images, "
                f"{attente['nombre']} attendues."
            )
        titre = legende(page, f"Figure {1 if attente['page'] == 3 else 2}")
        for nom, info in zip(attente["noms"], images):
            extrait = document.extract_image(info["xref"])
            if extrait["ext"] != "png":
                raise RuntimeError(f"{nom} n'est pas un PNG embarqué.")
            chemin = DOSSIER_IMAGES / f"{nom}.png"
            chemin.write_bytes(extrait["image"])
            verifier_png(chemin, extrait["width"], extrait["height"])
            elements.append(
                {
                    "id": nom,
                    "type": "figure",
                    "source_file": NOM_SOURCE,
                    "page": attente["page"],
                    "caption": titre,
                    "path": chemin_relatif(chemin),
                    "status": "OK",
                    "width": extrait["width"],
                    "height": extrait["height"],
                }
            )
    return elements


def anomalies_cellules(cellules: list[list]) -> list[dict]:
    """Signale les cellules vides ou plusieurs valeurs empilées, sans les corriger."""
    anomalies = []
    largeur = max((len(ligne) for ligne in cellules), default=0)
    for indice_ligne, ligne in enumerate(cellules):
        if len(ligne) != largeur:
            anomalies.append(
                {
                    "type": "largeur_de_ligne_differente",
                    "ligne": indice_ligne,
                    "colonnes": len(ligne),
                }
            )
        for indice_colonne, cellule in enumerate(ligne):
            if cellule is None or (isinstance(cellule, str) and not cellule.strip()):
                anomalies.append(
                    {
                        "type": "cellule_vide_ou_absente",
                        "ligne": indice_ligne,
                        "colonne": indice_colonne,
                    }
                )
            elif isinstance(cellule, str) and "\n" in cellule:
                anomalies.append(
                    {
                        "type": "valeurs_regroupees_dans_une_cellule",
                        "ligne": indice_ligne,
                        "colonne": indice_colonne,
                        "nombre_de_segments": len(cellule.split("\n")),
                    }
                )
    return anomalies


def extraire_tableaux(document) -> list[dict]:
    """Exporte les cellules brutes et une image de contrôle de chaque tableau."""
    DOSSIER_TABLEAUX.mkdir(parents=True, exist_ok=True)
    elements = []
    for attente in TABLEAUX_ATTENDUS:
        page = document[attente["page"] - 1]
        tables = list(page.find_tables().tables)
        if len(tables) != 1:
            raise RuntimeError(
                f"Page {attente['page']} : {len(tables)} tableaux détectés, 1 attendu."
            )
        tableau = tables[0]
        cellules = tableau.extract()
        anomalies = anomalies_cellules(cellules)
        titre = legende(page, f"Table {attente['numero']}")
        identifiant = attente["identifiant"]
        chemin_json = DOSSIER_TABLEAUX / f"{identifiant}.json"
        chemin_image = DOSSIER_TABLEAUX / f"{identifiant}.png"
        position = [round(valeur, 2) for valeur in tableau.bbox]
        apercu = page.get_pixmap(
            matrix=pymupdf.Matrix(ZOOM_APERCU, ZOOM_APERCU),
            clip=pymupdf.Rect(tableau.bbox),
            alpha=False,
        )
        apercu.save(chemin_image)
        contenu = {
            "id": identifiant,
            "source_file": NOM_SOURCE,
            "page": attente["page"],
            "caption": titre,
            "position": position,
            "rows": len(cellules),
            "columns": len(cellules[0]) if cellules else 0,
            "cells": cellules,
            "anomalies": anomalies,
            "preview": {
                "path": chemin_relatif(chemin_image),
                "zoom": ZOOM_APERCU,
                "note": "Rendu visuel de la zone détectée, distinct des cellules brutes.",
            },
        }
        chemin_json.write_text(
            json.dumps(contenu, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        elements.append(
            {
                "id": identifiant,
                "type": "tableau",
                "source_file": NOM_SOURCE,
                "page": attente["page"],
                "caption": titre,
                "path": chemin_relatif(chemin_json),
                "preview_path": chemin_relatif(chemin_image),
                "status": "REVIEW_REQUIRED" if anomalies else "OK",
            }
        )
    return elements


def ecrire_manifeste(elements: list[dict]) -> None:
    """Écrit le manifeste des figures et des tableaux extraits."""
    manifeste = {"source_file": NOM_SOURCE, "elements": elements}
    CHEMIN_MANIFESTE.write_text(
        json.dumps(manifeste, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    if not CHEMIN_PDF.is_file():
        raise FileNotFoundError(f"PDF introuvable : {CHEMIN_PDF}")
    document = pymupdf.open(CHEMIN_PDF)
    try:
        if document.page_count != 11:
            raise RuntimeError(f"Le PDF contient {document.page_count} pages, 11 attendues.")
        elements = extraire_figures(document) + extraire_tableaux(document)
    finally:
        document.close()
    ecrire_manifeste(elements)
    print(f"Éléments extraits : {len(elements)}")
    for element in elements:
        print(f"- {element['id']} | page {element['page']} | {element['status']}")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, RuntimeError) as erreur:
        print(f"Erreur : {erreur}")
        raise SystemExit(1)
