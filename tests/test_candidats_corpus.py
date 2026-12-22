"""Le catalogue réel refuse l'ingestion tant que le droit ou le fichier manque."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from candidats_corpus import charger_candidats, peut_ingerer, resume  # noqa: E402


def test() -> None:
    candidats = charger_candidats(RACINE / "data" / "corpus" / "candidats.json")
    assert all(candidat["ingere"] is False and candidat["fichier_depose"] is False for candidat in candidats)
    familles = {candidat["famille"] for candidat in candidats}
    assert "pompes_centrifuges" in familles
    assert "ventilateurs_industriels" in familles
    for candidat in candidats:
        if candidat["statut"] == "AUTORISATION_A_CONFIRMER":
            assert candidat["licence_constatee"] is None
            assert peut_ingerer(candidat, 20)["motif"] == "AUTORISATION_A_CONFIRMER"
        else:
            assert candidat["identifiant"] == "tm-5-2044"
            assert peut_ingerer(candidat, 2.1)["motif"] == "espace disque insuffisant"
            assert peut_ingerer(candidat, 9)["motif"] == "fichier absent du dépôt"
        assert peut_ingerer(candidat, 2.1)["ingerer"] is False
        assert peut_ingerer(candidat, 2.1)["collection"] is None
    bilan = resume(candidats, 2.1)
    assert bilan["ingeres"] == 0
    assert bilan["ingerables"] == 0
    assert bilan["a_confirmer"] == bilan["effectif"] - 1
    print("CANDIDATS_CORPUS_OK")


if __name__ == "__main__":
    test()
