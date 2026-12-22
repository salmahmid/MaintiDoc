"""La fusion ne transforme pas une photo non validée en preuve."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from fusion_preuve import repondre_fusion  # noqa: E402

PASSAGE = {
    "document_id": "doc-demo",
    "page": 2,
    "texte": "Le couple de serrage fictif est indiqué page 2.",
    "statut_validation": "VALIDATED",
}
PHOTO = {
    "validation_status": "PENDING_HUMAN_VALIDATION",
    "technical_description": "Interprétation possible : pompe rouge.",
    "readable_labels": ["NE-DOIT-PAS-SORTIR"],
}


def test() -> None:
    refus = repondre_fusion("Quel couple ?", [], PHOTO)
    assert refus["status"] == "INSUFFICIENT_EVIDENCE"
    assert refus["citations"] == []
    assert refus["photo_utilisee_comme_preuve"] is False
    assert "NE-DOIT-PAS-SORTIR" not in refus["answer"]
    assert "pompe rouge" not in refus["answer"]

    sourcee = repondre_fusion("Quel couple ?", [PASSAGE], PHOTO)
    assert sourcee["status"] == "SOURCEE"
    assert sourcee["citations"][0]["page"] == 2
    assert sourcee["citations"][0]["extrait"] in sourcee["answer"]
    assert "NE-DOIT-PAS-SORTIR" not in sourcee["answer"]
    assert any("non validée" in texte for texte in sourcee["warnings"])

    brouillon = dict(PASSAGE)
    brouillon["statut_validation"] = "REVIEW_REQUIRED"
    assert repondre_fusion("Quel couple ?", [brouillon])["status"] == "INSUFFICIENT_EVIDENCE"
    print("FUSION_PREUVE_OK")


if __name__ == "__main__":
    test()
