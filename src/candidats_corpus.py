"""Catalogue des documents candidats. Aucun fichier n'est téléchargé ici.

Une autorisation de consultation ou un téléchargement public ne vaut pas
droit d'extraction ni d'indexation. Le doute reste AUTORISATION_A_CONFIRMER.
"""

import json
from pathlib import Path

SEUIL_ESPACE_GIO = 8.0
OPERATIONS = ("telechargement", "conservation", "extraction", "indexation")
STATUTS = {"AUTORISATION_A_CONFIRMER", "DROIT_CONSTATE_NON_INGERE"}


def charger_candidats(chemin: Path) -> list[dict]:
    """Lit le catalogue déposé. Le fichier ne contient pas les PDF."""
    contenu = json.loads(chemin.read_text(encoding="utf-8"))
    candidats = contenu["candidats"]
    if not isinstance(candidats, list) or not candidats:
        raise ValueError("Le catalogue de candidats est vide ou illisible.")
    return candidats


def peut_ingerer(candidat: dict, espace_libre_gio: float) -> dict:
    """Décide l'ingestion. La collection historique n'est jamais proposée."""
    if candidat.get("ingere") is True:
        raise ValueError("Le catalogue ne peut pas déclarer un document déjà ingéré.")
    if candidat.get("statut") not in STATUTS:
        raise ValueError("Statut de candidat inconnu.")
    droits = all(candidat.get(operation) == "permis" for operation in OPERATIONS)
    if candidat.get("licence_constatee") in (None, "") or not droits:
        return {"ingerer": False, "collection": None, "motif": "AUTORISATION_A_CONFIRMER"}
    if espace_libre_gio < SEUIL_ESPACE_GIO:
        return {"ingerer": False, "collection": None, "motif": "espace disque insuffisant"}
    if not candidat.get("fichier_depose"):
        return {"ingerer": False, "collection": None, "motif": "fichier absent du dépôt"}
    return {"ingerer": True, "collection": "corpus_maintenance", "motif": ""}


def resume(candidats: list[dict], espace_libre_gio: float) -> dict:
    """Compte les décisions sans écrire de vecteur."""
    decisions = [peut_ingerer(candidat, espace_libre_gio) for candidat in candidats]
    return {
        "effectif": len(candidats),
        "ingeres": sum(1 for candidat in candidats if candidat.get("ingere")),
        "ingerables": sum(1 for decision in decisions if decision["ingerer"]),
        "a_confirmer": sum(1 for decision in decisions if decision["motif"] == "AUTORISATION_A_CONFIRMER"),
    }
