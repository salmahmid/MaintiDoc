"""Protocoles de validation réelle. Ils ne produisent pas de résultat absent.

Aucun modèle n'est appelé. Un protocole bloqué renvoie un résultat nul.
"""

import importlib.util
from pathlib import Path

from reranking import CONFIGURATIONS, evaluer

EXTENSIONS_PHOTO = {".png", ".jpg", ".jpeg"}


def protocole_vlm(dossier_photos: Path) -> dict:
    """Constate la présence d'une photo. Ne lance pas le VLM."""
    photos = [
        chemin.name
        for chemin in sorted(dossier_photos.glob("*"))
        if chemin.is_file() and chemin.suffix.lower() in EXTENSIONS_PHOTO
    ]
    if not photos:
        return {
            "statut": "BLOQUE",
            "resultat_vlm": None,
            "motif": "aucune photographie autorisée dans le dossier",
        }
    return {
        "statut": "PRET_NON_EXECUTE",
        "resultat_vlm": None,
        "motif": f"{len(photos)} fichier(s) image présent(s). Aucun appel VLM n'est lancé par ce protocole.",
    }


def protocole_reranking(jugements: dict[str, int] | None) -> dict:
    """Prépare les trois configurations et ne calcule un score que sur des jugements."""
    mesure = evaluer([], jugements or {})
    return {
        "configurations": list(CONFIGURATIONS),
        "ndcg_at_5": mesure["ndcg_at_5"],
        "mrr_at_10": mesure["mrr_at_10"],
        "mesure": mesure["mesure"],
    }


def protocole_mcp() -> dict:
    """Ne lance pas de client. Le paquet peut être présent sans qu'une session soit ouverte ici."""
    return {
        "statut": "BLOQUE",
        "paquet_present": importlib.util.find_spec("mcp") is not None,
        "resultat": None,
    }


def protocole_bot(token: str | None) -> dict:
    """Refuse de simuler une campagne Telegram ou Discord."""
    if token:
        return {
            "statut": "PRET_NON_EXECUTE",
            "resultat": None,
            "motif": "Un jeton a été fourni à l'appel. Aucune connexion n'est ouverte.",
        }
    return {"statut": "BLOQUE", "resultat": None, "motif": "aucun jeton autorisé"}
