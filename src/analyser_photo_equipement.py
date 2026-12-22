"""Analyse candidate d'une photographie d'équipement par le VLM local.

Le module accepte seulement une image du répertoire autorisé. Il produit
un brouillon à relire. Il n'indexe rien, n'ouvre pas PGVector et ne
déclenche aucune action sur un équipement.
"""

import base64
import hashlib
import io
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Literal

from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_PARTIE_2 = RACINE / "data" / "partie_2"
DOSSIER_PHOTOS = DOSSIER_PARTIE_2 / "photos"
DOSSIER_RESULTATS = DOSSIER_PARTIE_2 / "resultats"
DOSSIER_RAPPORTS = DOSSIER_PARTIE_2 / "rapports"
DOSSIER_ARTICLE = RACINE / "data" / "extracted"

URL_OLLAMA = "http://127.0.0.1:11434/api/chat"
NOM_MODELE = "qwen2.5vl:3b"
STATUT_VALIDATION = "PENDING_HUMAN_VALIDATION"
NOTE_MODULE = (
    "Note du module : brouillon en attente de validation humaine. "
    "Aucune panne n'est constatée. Aucune action sur l'équipement n'est autorisée."
)

TAILLE_MAX_OCTETS = 8 * 1024 * 1024
COTE_MIN_PIXELS = 32
COTE_MAX_PIXELS = 4096
PIXELS_MAX = 12_000_000
CONTEXTE_TOKENS = 8192
REPONSE_MAX_TOKENS = 900
DELAI_OLLAMA_SECONDES = 300

EXTENSIONS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}
SIGNATURES = {"PNG": b"\x89PNG\r\n\x1a\n", "JPEG": b"\xff\xd8\xff"}
CHAMPS_LISTE = (
    "visible_components",
    "readable_labels",
    "indicator_lights",
    "visible_connections",
)

CONSIGNE = """Observe uniquement cette photographie d'équipement.
Réponds par un seul objet JSON, sans texte autour, avec exactement ces clés :
- visible_components : liste de chaînes. Nomme seulement un composant, un boîtier ou une pièce que tu vois.
- readable_labels : liste de chaînes. Recopie un texte seulement s'il est lisible, en conservant les caractères lus. Liste vide si aucun texte n'est lisible.
- indicator_lights : liste de chaînes. Décris un voyant seulement si tu le vois, avec sa couleur si elle est visible. Liste vide sinon.
- visible_connections : liste de chaînes. Décris un câble, un tuyau ou une liaison seulement si tu les vois.
- technical_description : observations visibles. Si tu proposes une interprétation, commence la phrase par « Interprétation possible : ».
- uncertainties : liste de chaînes. Texte flou, élément coupé, reflet, ou lecture incertaine.
N'invente aucune marque, aucune référence, aucune valeur et aucun défaut.
Ne conclus pas à une panne.
Ne propose aucune action sur l'équipement.
Si un élément n'est pas visible, laisse sa liste vide et explique-le dans uncertainties."""


class AnalysePhotoError(Exception):
    """Erreur d'analyse, sans écriture dans un index."""


class ImageRefusee(AnalysePhotoError):
    """L'image ne peut pas être envoyée au VLM."""

    def __init__(self, motif: str, message: str) -> None:
        self.motif = motif
        super().__init__(message)


class OllamaIndisponible(AnalysePhotoError):
    """Le service local ne peut pas répondre."""


class ReponseVlmIllisible(AnalysePhotoError):
    """La réponse du modèle ne contient pas un objet JSON exploitable."""


class ImageControlee:
    """Image déjà contrôlée, prête à être envoyée."""

    def __init__(
        self,
        contenu: bytes,
        chemin_relatif: str,
        image_id: str,
        largeur: int,
        hauteur: int,
        format_reel: str,
    ) -> None:
        self.contenu = contenu
        self.chemin_relatif = chemin_relatif
        self.image_id = image_id
        self.largeur = largeur
        self.hauteur = hauteur
        self.format_reel = format_reel


class AnalysePhotoEquipement(BaseModel):
    """Brouillon visuel. Le statut reste en attente de relecture humaine."""

    model_config = ConfigDict(extra="forbid")

    image_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    image_path: str
    model_name: str
    visible_components: list[str]
    readable_labels: list[str]
    indicator_lights: list[str]
    visible_connections: list[str]
    technical_description: str
    uncertainties: list[str]
    requires_human_validation: bool
    validation_status: Literal["PENDING_HUMAN_VALIDATION"]
    processing_time_seconds: float = Field(ge=0)

    @model_validator(mode="before")
    @classmethod
    def forcer_relecture(cls, valeur):
        if isinstance(valeur, dict):
            valeur = dict(valeur)
            valeur["requires_human_validation"] = True
            valeur["validation_status"] = STATUT_VALIDATION
        return valeur

    @field_validator("image_path")
    @classmethod
    def chemin_interne(cls, valeur: str) -> str:
        chemin = Path(valeur)
        if chemin.is_absolute() or ".." in chemin.parts or valeur.strip() == "":
            raise ValueError("Le chemin enregistré reste relatif au répertoire autorisé.")
        return valeur

    @field_validator("model_name")
    @classmethod
    def modele_installe(cls, valeur: str) -> str:
        if valeur != NOM_MODELE:
            raise ValueError("Le brouillon doit nommer le VLM local déjà installé.")
        return valeur


def controler_image(
    chemin: str | Path,
    racine_autorisee: str | Path | None = None,
    taille_max_octets: int = TAILLE_MAX_OCTETS,
    cote_max_pixels: int = COTE_MAX_PIXELS,
    pixels_max: int = PIXELS_MAX,
) -> ImageControlee:
    """Vérifie l'emplacement, le format réel, la taille et les dimensions."""
    racine = Path(racine_autorisee or DOSSIER_PHOTOS).resolve()
    demande = Path(chemin)
    resolu = (demande if demande.is_absolute() else racine / demande).resolve()
    try:
        relatif = resolu.relative_to(racine)
    except ValueError as erreur:
        raise ImageRefusee(
            "chemin",
            "Le chemin sort du répertoire autorisé.",
        ) from erreur
    if not resolu.is_file() or any(partie == ".." for partie in relatif.parts):
        raise ImageRefusee(
            "chemin",
            "Le chemin ne désigne pas un fichier du répertoire autorisé.",
        )
    extension = resolu.suffix.lower()
    format_attendu = EXTENSIONS.get(extension)
    if format_attendu is None:
        raise ImageRefusee(
            "extension",
            "Format refusé. Les fichiers acceptés sont PNG et JPEG.",
        )
    taille = resolu.stat().st_size
    if taille > taille_max_octets:
        raise ImageRefusee(
            "taille",
            f"Fichier trop volumineux : {taille} octets pour une limite de {taille_max_octets}.",
        )
    contenu = resolu.read_bytes()
    signature = SIGNATURES[format_attendu]
    if not contenu.startswith(signature):
        raise ImageRefusee(
            "format_reel",
            "Le contenu du fichier ne correspond pas à son extension.",
        )
    largeur, hauteur = _dimensions(contenu, cote_max_pixels, pixels_max)
    return ImageControlee(
        contenu=contenu,
        chemin_relatif=relatif.as_posix(),
        image_id=hashlib.sha256(contenu).hexdigest(),
        largeur=largeur,
        hauteur=hauteur,
        format_reel=format_attendu,
    )


def analyser_photo(
    chemin: str | Path,
    racine_autorisee: str | Path | None = None,
    client: Callable[[dict], str] | None = None,
    taille_max_octets: int = TAILLE_MAX_OCTETS,
    cote_max_pixels: int = COTE_MAX_PIXELS,
    pixels_max: int = PIXELS_MAX,
) -> AnalysePhotoEquipement:
    """Envoie une image contrôlée au VLM et retourne un brouillon."""
    image = controler_image(
        chemin,
        racine_autorisee=racine_autorisee,
        taille_max_octets=taille_max_octets,
        cote_max_pixels=cote_max_pixels,
        pixels_max=pixels_max,
    )
    appel = client or client_ollama
    debut = time.perf_counter()
    try:
        texte = appel(construire_requete(image.contenu))
    except OllamaIndisponible:
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError) as erreur:
        raise OllamaIndisponible(f"Ollama injoignable : {erreur}") from erreur
    duree = time.perf_counter() - debut
    if not isinstance(texte, str) or not texte.strip():
        raise ReponseVlmIllisible("Le modèle a renvoyé une réponse vide.")
    return construire_analyse(image, extraire_objet(texte), duree)


def construire_requete(contenu: bytes) -> dict:
    """Prépare l'appel local, avec une fenêtre déjà utilisée sur cette machine."""
    return {
        "model": NOM_MODELE,
        "stream": False,
        "messages": [
            {
                "role": "user",
                "content": CONSIGNE,
                "images": [base64.b64encode(contenu).decode("ascii")],
            }
        ],
        "options": {
            "temperature": 0,
            "num_ctx": CONTEXTE_TOKENS,
            "num_predict": REPONSE_MAX_TOKENS,
        },
    }


def client_ollama(corps: dict) -> str:
    """Appelle Ollama. N'installe aucun modèle."""
    requete = urllib.request.Request(
        URL_OLLAMA,
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_OLLAMA_SECONDES) as reponse:
            brut = reponse.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        detail = erreur.read().decode("utf-8", errors="replace")[:500]
        raise OllamaIndisponible(f"Ollama a répondu {erreur.code} : {detail}") from erreur
    except urllib.error.URLError as erreur:
        raise OllamaIndisponible(f"Ollama injoignable : {erreur}") from erreur
    try:
        charge = json.loads(brut)
    except json.JSONDecodeError as erreur:
        raise OllamaIndisponible("Ollama a renvoyé une réponse qui n'est pas du JSON.") from erreur
    return str(charge.get("message", {}).get("content", ""))


def extraire_objet(texte: str) -> dict:
    """Isole le premier objet JSON, sans inventer les champs absents."""
    debut = texte.find("{")
    fin = texte.rfind("}")
    if debut < 0 or fin <= debut:
        raise ReponseVlmIllisible("Aucun objet JSON dans la réponse.")
    brut = texte[debut : fin + 1]
    candidats = [brut, brut.replace(",\n  }", "\n  }").replace(",\n}", "\n}")]
    derniere: json.JSONDecodeError | None = None
    for candidat in candidats:
        try:
            valeur = json.loads(candidat)
        except json.JSONDecodeError as erreur:
            derniere = erreur
            continue
        if not isinstance(valeur, dict):
            raise ReponseVlmIllisible("Le JSON renvoyé n'est pas un objet.")
        return valeur
    raise ReponseVlmIllisible(f"JSON illisible : {derniere}")


def construire_analyse(
    image: ImageControlee,
    objet: dict,
    duree: float,
) -> AnalysePhotoEquipement:
    """Range la réponse du modèle. Les champs absents restent vides."""
    incertitudes: list[str] = []
    listes = {
        nom: _normaliser_liste(objet.get(nom) if nom in objet else None, nom, incertitudes)
        for nom in CHAMPS_LISTE
    }
    if "uncertainties" in objet:
        incertitudes = _normaliser_liste(objet.get("uncertainties"), "uncertainties", incertitudes) + [
            element
            for element in incertitudes
            if not element.startswith("Réponse du modèle : le champ uncertainties")
        ]
    else:
        incertitudes.append(
            "Réponse du modèle : le champ uncertainties est absent. Aucune incertitude visuelle n'a été ajoutée."
        )
    description = objet.get("technical_description") if "technical_description" in objet else None
    if isinstance(description, str):
        description = description.strip()
    else:
        if description is not None:
            incertitudes.append(
                "Réponse du modèle : technical_description n'était pas une chaîne. Aucun texte n'a été recopié."
            )
        elif "technical_description" not in objet:
            incertitudes.append(
                "Réponse du modèle : le champ technical_description est absent. Aucune description n'a été ajoutée."
            )
        description = ""
    if "Interprétation possible" in description:
        incertitudes.append(
            "Le modèle a marqué au moins une interprétation. Elle reste à confirmer par un humain."
        )
    if "possible_interpretations" in objet:
        for element in _normaliser_liste(
            objet.get("possible_interpretations"),
            "possible_interpretations",
            incertitudes,
        ):
            incertitudes.append(f"Interprétation possible, non vérifiée : {element}")
    incertitudes.append(NOTE_MODULE)
    return AnalysePhotoEquipement(
        image_id=image.image_id,
        image_path=image.chemin_relatif,
        model_name=NOM_MODELE,
        visible_components=listes["visible_components"],
        readable_labels=listes["readable_labels"],
        indicator_lights=listes["indicator_lights"],
        visible_connections=listes["visible_connections"],
        technical_description=description,
        uncertainties=incertitudes,
        requires_human_validation=True,
        validation_status=STATUT_VALIDATION,
        processing_time_seconds=round(max(0.0, duree), 3),
    )


def ecrire_resultat(
    analyse: AnalysePhotoEquipement,
    dossier: str | Path | None = None,
) -> Path:
    """Écrit le brouillon hors des descriptions de l'article."""
    destination = Path(dossier or DOSSIER_RESULTATS).resolve()
    article = DOSSIER_ARTICLE.resolve()
    if destination == article or article in destination.parents:
        raise ImageRefusee(
            "destination",
            "Un brouillon de photographie ne s'écrit pas avec les descriptions de l'article.",
        )
    destination.mkdir(parents=True, exist_ok=True)
    chemin = destination / f"{analyse.image_id}.json"
    chemin.write_text(
        json.dumps(analyse.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return chemin


def _dimensions(contenu: bytes, cote_max: int, pixels_max: int) -> tuple[int, int]:
    """Lit l'en-tête, puis refuse les dimensions avant de décoder les pixels."""
    precedent = Image.MAX_IMAGE_PIXELS
    try:
        try:
            Image.MAX_IMAGE_PIXELS = None
            with Image.open(io.BytesIO(contenu)) as image:
                largeur, hauteur = image.size
                if (
                    largeur < COTE_MIN_PIXELS
                    or hauteur < COTE_MIN_PIXELS
                    or largeur > cote_max
                    or hauteur > cote_max
                    or largeur * hauteur > pixels_max
                ):
                    raise ImageRefusee(
                        "dimensions",
                        f"Dimensions refusées : {largeur}×{hauteur} pixels.",
                    )
                Image.MAX_IMAGE_PIXELS = pixels_max
                image.load()
        except ImageRefusee:
            raise
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as erreur:
            raise ImageRefusee("corrompue", f"Image illisible : {erreur}") from erreur
    finally:
        Image.MAX_IMAGE_PIXELS = precedent
    return largeur, hauteur


def _normaliser_liste(valeur, nom: str, incertitudes: list[str]) -> list[str]:
    if valeur is None:
        incertitudes.append(
            f"Réponse du modèle : le champ {nom} est absent. Aucun élément n'a été ajouté."
        )
        return []
    if isinstance(valeur, list):
        resultat = []
        for element in valeur:
            if isinstance(element, str):
                texte = element.strip()
            else:
                texte = json.dumps(element, ensure_ascii=False)
                incertitudes.append(
                    f"Réponse du modèle : un élément de {nom} n'était pas une chaîne. "
                    "Sa représentation est conservée sans correction."
                )
            if texte:
                resultat.append(texte)
        return resultat
    if isinstance(valeur, str) and valeur.strip():
        incertitudes.append(
            f"Réponse du modèle : le champ {nom} n'était pas une liste. Le texte est conservé tel quel."
        )
        return [valeur.strip()]
    incertitudes.append(
        f"Réponse du modèle : le champ {nom} est vide ou d'un type inattendu. Aucun élément n'a été ajouté."
    )
    return []
