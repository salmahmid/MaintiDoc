"""Contrôles techniques de l'analyse photo, sans VLM réel.

Les images sont synthétiques. Le client Ollama est simulé. Un succès ne
mesure pas la lecture d'étiquettes, de voyants ou de pannes.
"""

import ast
import hashlib
import json
import sys
import tempfile
import urllib.error
from pathlib import Path

from PIL import Image, ImageDraw
from pydantic import ValidationError

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from analyser_photo_equipement import (  # noqa: E402
    DOSSIER_ARTICLE,
    NOM_MODELE,
    NOTE_MODULE,
    STATUT_VALIDATION,
    AnalysePhotoEquipement,
    ImageRefusee,
    OllamaIndisponible,
    ReponseVlmIllisible,
    analyser_photo,
    ecrire_resultat,
)
from consultation_documents import etat_index  # noqa: E402

ATTENDU = {
    "data_chunks": 25,
    "data_maintidoc_table_embeddings": 24,
    "data_maintidoc_image_embeddings": 3,
    "data_maintidoc_figure_text_embeddings": 3,
    "data_maintidoc_figure_description_embeddings": 7,
}
FIGURE_ARTICLE = RACINE / "data" / "extracted" / "images" / "figure_1_page_3.png"
ETIQUETTE = "TEST SYNTH SN-4401/B"


def empreintes(dossier: Path) -> dict[str, str]:
    """Empreintes des fichiers existants, en lecture seule."""
    return {
        chemin.relative_to(dossier).as_posix(): hashlib.sha256(chemin.read_bytes()).hexdigest()
        for chemin in sorted(dossier.rglob("*"))
        if chemin.is_file()
    }


def dessiner(chemin: Path, taille: tuple[int, int], format_pil: str) -> None:
    """Crée une image synthétique identifiable, sans photographie réelle."""
    image = Image.new("RGB", taille, (210, 210, 210))
    dessin = ImageDraw.Draw(image)
    dessin.rectangle((0, 0, taille[0] - 1, taille[1] - 1), outline=(0, 0, 0))
    if taille[0] >= 64 and taille[1] >= 32:
        dessin.text((4, 8), "TEST SYNTH", fill=(0, 0, 0))
    image.save(chemin, format=format_pil)


def client_json(objet: dict, appels: list[dict]):
    """Retourne un JSON fixe et enregistre l'appel qui aurait visé Ollama."""

    def client(corps: dict) -> str:
        appels.append(corps)
        return json.dumps(objet, ensure_ascii=False)

    return client


def attendre(exception, motif: str, action) -> Exception:
    """Vérifie qu'une entrée est refusée pour le motif attendu."""
    try:
        action()
    except exception as erreur:
        obtenu = getattr(erreur, "motif", type(erreur).__name__)
        assert obtenu == motif, (motif, obtenu, erreur)
        return erreur
    raise AssertionError(f"entrée acceptée : {motif}")


def objet_complet() -> dict:
    """Réponse simulée. Le statut proposé est volontairement incorrect."""
    return {
        "visible_components": ["rectangle gris"],
        "readable_labels": [ETIQUETTE],
        "indicator_lights": [],
        "visible_connections": [],
        "technical_description": (
            "Un rectangle gris est visible. "
            "Interprétation possible : ce rectangle n'est pas un équipement."
        ),
        "uncertainties": ["Image synthétique, pas une photographie d'équipement."],
        "possible_interpretations": ["pompe hydraulique"],
        "validation_status": "VALIDATED",
        "requires_human_validation": False,
        "defect": "panne inventée par le client simulé",
    }


def test() -> None:
    extrait = empreintes(RACINE / "data" / "extracted")
    partie_2 = empreintes(RACINE / "data" / "partie_2")
    limite_pillow = Image.MAX_IMAGE_PIXELS
    avant = etat_index()
    assert avant["disponible"] is True, avant["detail"]
    assert avant["comptes"] == ATTENDU
    appels: list[dict] = []

    with tempfile.TemporaryDirectory() as tmp:
        racine = Path(tmp) / "photos"
        racine.mkdir()
        png = racine / "synthetique.png"
        jpeg = racine / "synthetique.jpg"
        jpeg_long = racine / "synthetique.jpeg"
        dessiner(png, (96, 64), "PNG")
        dessiner(jpeg, (96, 64), "JPEG")
        dessiner(jpeg_long, (32, 32), "JPEG")

        png_ok = analyser_photo(png, racine_autorisee=racine, client=client_json(objet_complet(), appels))
        assert png_ok.validation_status == STATUT_VALIDATION
        assert png_ok.requires_human_validation is True
        assert png_ok.model_name == NOM_MODELE
        assert png_ok.image_path == "synthetique.png"
        assert png_ok.image_id == hashlib.sha256(png.read_bytes()).hexdigest()
        assert png_ok.readable_labels == [ETIQUETTE]
        assert png_ok.visible_components == ["rectangle gris"]
        assert "Interprétation possible :" in png_ok.technical_description
        assert "pompe hydraulique" not in png_ok.visible_components
        assert "pompe hydraulique" not in png_ok.readable_labels
        assert any(texte.startswith("Interprétation possible, non vérifiée : ") for texte in png_ok.uncertainties)
        assert any("confirmer par un humain" in texte for texte in png_ok.uncertainties)
        assert png_ok.uncertainties[-1] == NOTE_MODULE
        assert "defect" not in png_ok.model_dump()
        assert png_ok.processing_time_seconds >= 0
        corps = appels[-1]
        assert corps["model"] == NOM_MODELE
        assert corps["options"]["temperature"] == 0
        assert base64_egal(corps["messages"][0]["images"][0], png.read_bytes())

        jpeg_ok = analyser_photo(jpeg, racine_autorisee=racine, client=client_json(objet_complet(), appels))
        assert jpeg_ok.image_path == "synthetique.jpg"
        assert jpeg_ok.validation_status == STATUT_VALIDATION
        assert jpeg_ok.readable_labels == [ETIQUETTE]
        long_ok = analyser_photo(
            "synthetique.jpeg",
            racine_autorisee=racine,
            client=client_json(objet_complet(), appels),
        )
        assert long_ok.image_path == "synthetique.jpeg"
        assert long_ok.requires_human_validation is True

        (racine / "faux.png").write_bytes(b"ceci n'est pas une image")
        attendre(ImageRefusee, "format_reel", lambda: analyser_photo(
            racine / "faux.png", racine_autorisee=racine, client=client_json(objet_complet(), appels)
        ))
        (racine / "corrompu.png").write_bytes(b"\x89PNG\r\n\x1a\ntronque")
        attendre(ImageRefusee, "corrompue", lambda: analyser_photo(
            racine / "corrompu.png", racine_autorisee=racine, client=client_json(objet_complet(), appels)
        ))
        (racine / "note.gif").write_bytes(b"GIF89a" + b"\x00" * 16)
        attendre(ImageRefusee, "extension", lambda: analyser_photo(
            racine / "note.gif", racine_autorisee=racine, client=client_json(objet_complet(), appels)
        ))
        attendre(ImageRefusee, "taille", lambda: analyser_photo(
            png, racine_autorisee=racine, client=client_json(objet_complet(), appels), taille_max_octets=16
        ))
        petite = racine / "petite.png"
        dessiner(petite, (16, 16), "PNG")
        attendre(ImageRefusee, "dimensions", lambda: analyser_photo(
            petite, racine_autorisee=racine, client=client_json(objet_complet(), appels)
        ))
        attendre(ImageRefusee, "dimensions", lambda: analyser_photo(
            png, racine_autorisee=racine, client=client_json(objet_complet(), appels), cote_max_pixels=48
        ))
        attendre(ImageRefusee, "dimensions", lambda: analyser_photo(
            png, racine_autorisee=racine, client=client_json(objet_complet(), appels), pixels_max=1000
        ))

        dehors = Path(tmp) / "dehors.png"
        dessiner(dehors, (64, 64), "PNG")
        attendre(ImageRefusee, "chemin", lambda: analyser_photo(
            dehors, racine_autorisee=racine, client=client_json(objet_complet(), appels)
        ))
        attendre(ImageRefusee, "chemin", lambda: analyser_photo(
            racine / ".." / dehors.name, racine_autorisee=racine, client=client_json(objet_complet(), appels)
        ))
        appels_figure: list[dict] = []
        assert FIGURE_ARTICLE.is_file()
        attendre(ImageRefusee, "chemin", lambda: analyser_photo(
            FIGURE_ARTICLE, client=client_json(objet_complet(), appels_figure)
        ))
        assert appels_figure == []

        attendre(ImageRefusee, "destination", lambda: ecrire_resultat(
            png_ok, DOSSIER_ARTICLE / "figures" / "descriptions_validated"
        ))
        attendre(ImageRefusee, "destination", lambda: ecrire_resultat(png_ok, DOSSIER_ARTICLE))
        dossier_sortie = Path(tmp) / "resultats"
        ecrit = ecrire_resultat(png_ok, dossier_sortie)
        assert ecrit.parent == dossier_sortie.resolve()
        assert ecrit.name == f"{png_ok.image_id}.json"
        relu = json.loads(ecrit.read_text(encoding="utf-8"))
        assert relu["validation_status"] == "PENDING_HUMAN_VALIDATION"
        assert relu["requires_human_validation"] is True
        assert relu["readable_labels"] == [ETIQUETTE]
        assert "defect" not in relu
        assert not any(DOSSIER_ARTICLE.resolve() in chemin.parents for chemin in ecrit.parents)

        def coupe(corps: dict) -> str:
            raise urllib.error.URLError("connexion refusee")

        attendre(OllamaIndisponible, "OllamaIndisponible", lambda: analyser_photo(
            png, racine_autorisee=racine, client=coupe
        ))
        attendre(OllamaIndisponible, "OllamaIndisponible", lambda: analyser_photo(
            png, racine_autorisee=racine, client=lambda corps: (_ for _ in ()).throw(TimeoutError("delai"))
        ))
        attendre(ReponseVlmIllisible, "ReponseVlmIllisible", lambda: analyser_photo(
            png, racine_autorisee=racine, client=lambda corps: "Je vois une pompe, sans JSON."
        ))
        attendre(ReponseVlmIllisible, "ReponseVlmIllisible", lambda: analyser_photo(
            png, racine_autorisee=racine, client=lambda corps: "{\"visible_components\": ["
        ))
        attendre(ReponseVlmIllisible, "ReponseVlmIllisible", lambda: analyser_photo(
            png, racine_autorisee=racine, client=lambda corps: "[\"pas un objet\"]"
        ))

        partiel = analyser_photo(
            png,
            racine_autorisee=racine,
            client=lambda corps: json.dumps({"readable_labels": [ETIQUETTE]}),
        )
        assert partiel.readable_labels == [ETIQUETTE]
        assert partiel.visible_components == []
        assert partiel.technical_description == ""
        assert partiel.validation_status == STATUT_VALIDATION
        assert partiel.requires_human_validation is True
        assert any("technical_description est absent" in texte for texte in partiel.uncertainties)
        assert any("uncertainties est absent" in texte for texte in partiel.uncertainties)
        assert partiel.uncertainties[-1] == NOTE_MODULE

        forcer = AnalysePhotoEquipement(
            image_id="ab" * 32,
            image_path="photo.png",
            model_name=NOM_MODELE,
            visible_components=[],
            readable_labels=["ABC-12"],
            indicator_lights=[],
            visible_connections=[],
            technical_description="observation seule",
            uncertainties=[],
            requires_human_validation=False,
            validation_status="PENDING_HUMAN_VALIDATION",
            processing_time_seconds=0,
        )
        force_dict = forcer.model_dump()
        force_dict["requires_human_validation"] = False
        force_dict["validation_status"] = "VALIDATED"
        relu_modele = AnalysePhotoEquipement.model_validate(force_dict)
        assert relu_modele.requires_human_validation is True
        assert relu_modele.validation_status == STATUT_VALIDATION
        assert relu_modele.readable_labels == ["ABC-12"]
        for mauvais in (
            {**force_dict, "model_name": "autre-modele", "validation_status": STATUT_VALIDATION},
            {**force_dict, "image_path": "/tmp/photo.png"},
            {**force_dict, "image_path": "../photo.png"},
            {**force_dict, "image_id": "court"},
            {**force_dict, "processing_time_seconds": -1},
            {**force_dict, "panne": "inventee"},
        ):
            try:
                AnalysePhotoEquipement.model_validate(mauvais)
            except ValidationError:
                continue
            raise AssertionError(f"schéma accepté : {sorted(mauvais)}")

        assert appels_figure == []
        assert len(appels) == 3

    source = (RACINE / "src" / "analyser_photo_equipement.py").read_text(encoding="utf-8")
    arbre = ast.parse(source)
    imports = []
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            imports.extend(alias.name for alias in noeud.names)
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            imports.append(noeud.module)
    for nom in imports:
        assert not nom.startswith(("psycopg", "llama_index", "sqlalchemy")), nom
    assert Image.MAX_IMAGE_PIXELS == limite_pillow
    assert empreintes(RACINE / "data" / "extracted") == extrait
    assert empreintes(RACINE / "data" / "partie_2") == partie_2
    apres = etat_index()
    assert apres["disponible"] is True, apres["detail"]
    assert apres["comptes"] == avant["comptes"] == ATTENDU
    print("ANALYSE_PHOTO_OK")
    print("INDEX", apres["comptes"])


def base64_egal(codage: str, contenu: bytes) -> bool:
    import base64

    return base64.b64decode(codage) == contenu


if __name__ == "__main__":
    test()
