"""Mesures de reranking sur un ordre synthétique. Aucun modèle."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from reranking import (  # noqa: E402
    RerankerAdapte,
    RerankerIndisponible,
    RerankerInitial,
    SansReranker,
    evaluer,
    mesurer,
)


def test() -> None:
    passages = [
        {"passage_id": "c", "texte": "hors sujet"},
        {"passage_id": "a", "texte": "passage pertinent"},
        {"passage_id": "b", "texte": "passage partiel"},
    ]
    sans = mesurer(SansReranker(), "question demo", passages)
    assert sans["ordre"] == ["c", "a", "b"]
    assert sans["ndcg_at_5"] is None
    assert sans["mesure"] is False

    initial = RerankerInitial(lambda question, passage: {"a": 3, "b": 1, "c": 0}[passage["passage_id"]])
    ordre = initial.ordonner("question demo", passages)
    assert [passage["passage_id"] for passage in ordre] == ["a", "b", "c"]

    try:
        RerankerAdapte(None)
    except RerankerIndisponible:
        pass
    else:
        raise AssertionError("reranker adapté accepté sans scoreur")

    parfait = evaluer(["a", "b", "c"], {"a": 3, "b": 2, "c": 0})
    assert parfait["mesure"] is True
    assert parfait["ndcg_at_5"] == 1.0
    assert parfait["mrr_at_10"] == 1.0
    inverse = evaluer(["c", "b", "a"], {"a": 3, "b": 2, "c": 0})
    assert inverse["ndcg_at_5"] < 1.0
    assert evaluer(["c", "a"], {"a": 1})["mrr_at_10"] == 0.5
    vide = evaluer(["a"], {})
    assert vide["ndcg_at_5"] is None
    assert vide["mrr_at_10"] is None
    print("RERANKING_OK")


if __name__ == "__main__":
    test()
