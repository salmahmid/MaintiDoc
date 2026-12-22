"""Interfaces de reranking et mesures. Aucun score n'est inventé.

Les trois configurations sont : sans reranker, reranker initial et
reranker adapté. Aucun poids de modèle n'est chargé.
"""

import math
import time
from typing import Callable

CONFIGURATIONS = ("sans_reranker", "reranker_initial", "reranker_adapte")


class RerankerIndisponible(RuntimeError):
    """Le reranker adapté n'a pas de fonction de score fournie."""


class SansReranker:
    """Conserve l'ordre déjà produit par la recherche."""

    nom = "sans_reranker"

    def ordonner(self, question: str, passages: list[dict]) -> list[dict]:
        return list(passages)


class RerankerInitial:
    """Réordonne avec une fonction de score injectée, pas avec un modèle."""

    nom = "reranker_initial"

    def __init__(self, scoreur: Callable[[str, dict], float]) -> None:
        self.scoreur = scoreur

    def ordonner(self, question: str, passages: list[dict]) -> list[dict]:
        return sorted(passages, key=lambda passage: self.scoreur(question, passage), reverse=True)


class RerankerAdapte(RerankerInitial):
    """Même mécanisme, réservé à un scoreur d'adaptation explicitement fourni."""

    nom = "reranker_adapte"

    def __init__(self, scoreur: Callable[[str, dict], float] | None) -> None:
        if scoreur is None:
            raise RerankerIndisponible(
                "Aucun scoreur adapté n'est fourni. Aucun modèle n'a été téléchargé."
            )
        super().__init__(scoreur)


def mesurer(reranker, question: str, passages: list[dict]) -> dict:
    """Chronomètre un réordonnancement et n'ajoute pas de jugement."""
    debut = time.perf_counter()
    ordre = reranker.ordonner(question, passages)
    duree = time.perf_counter() - debut
    return {
        "configuration": reranker.nom,
        "ordre": [passage.get("passage_id") for passage in ordre],
        "temps_secondes": duree,
        "ndcg_at_5": None,
        "mrr_at_10": None,
        "mesure": False,
    }


def evaluer(ordre_ids: list[str], jugements: dict[str, int]) -> dict:
    """Calcule nDCG@5 et MRR@10 seulement si des jugements sont fournis."""
    if not jugements:
        return {
            "ndcg_at_5": None,
            "mrr_at_10": None,
            "mesure": False,
            "motif": "aucun jugement fourni",
        }
    return {
        "ndcg_at_5": _ndcg(ordre_ids, jugements, 5),
        "mrr_at_10": _mrr(ordre_ids, jugements, 10),
        "mesure": True,
        "motif": "",
    }


def _ndcg(ordre_ids: list[str], jugements: dict[str, int], k: int) -> float:
    def dcg(identifiants: list[str]) -> float:
        total = 0.0
        for rang, identifiant in enumerate(identifiants[:k], start=1):
            gain = max(0, int(jugements.get(identifiant, 0)))
            total += gain / math.log2(rang + 1)
        return total

    ideal = sorted(jugements, key=lambda identifiant: jugements[identifiant], reverse=True)
    reference = dcg(ideal)
    if reference == 0:
        return 0.0
    return dcg(ordre_ids) / reference


def _mrr(ordre_ids: list[str], jugements: dict[str, int], k: int) -> float:
    for rang, identifiant in enumerate(ordre_ids[:k], start=1):
        if int(jugements.get(identifiant, 0)) > 0:
            return 1.0 / rang
    return 0.0
