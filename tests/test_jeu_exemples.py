"""Contrôles du format d'exemples. Le jeu reste trop petit pour entraîner."""

import sys
from pathlib import Path

from pydantic import ValidationError

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from jeu_exemples import ExempleVerifie, controler_jeu  # noqa: E402


def exemple(**remplacements) -> ExempleVerifie:
    base = {
        "question": "Question synthétique ?",
        "passage_id": "p1",
        "passage": "Passage synthétique.",
        "pertinence": 2,
        "provenance": "document démo, page 1",
        "document_id": "doc-a",
        "jeu": "train",
        "verifie_par": "relecteur démo",
    }
    base.update(remplacements)
    return ExempleVerifie(**base)


def test() -> None:
    petit = controler_jeu([exemple(), exemple(passage_id="p2", jeu="validation", document_id="doc-b")])
    assert petit["effectif"] == 2
    assert petit["pret_entrainement"] is False
    assert petit["fuites_documents"] == []

    fuite = controler_jeu(
        [
            exemple(),
            exemple(passage_id="p2", jeu="test"),
        ]
    )
    assert fuite["fuites_documents"] == ["doc-a"]
    assert fuite["pret_entrainement"] is False

    try:
        exemple(verifie_par=" ")
    except ValidationError:
        pass
    else:
        raise AssertionError("exemple sans vérificateur accepté")

    try:
        exemple(jeu="production")
    except ValidationError:
        pass
    else:
        raise AssertionError("jeu inconnu accepté")
    print("JEU_EXEMPLES_OK")


if __name__ == "__main__":
    test()
