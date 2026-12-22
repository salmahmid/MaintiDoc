"""Préparation du corpus : cibles de recherche, pas des manuels possédés."""

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from preparation_corpus import (  # noqa: E402
    CIBLES_RECHERCHE,
    document_eligible,
    inventaire_vide,
)
from registre_corpus import FicheCorpus, RattachementPhoto, controler_lot, rattacher_photo  # noqa: E402


def fiche(empreinte: str, **remplacements) -> FicheCorpus:
    base = {
        "identifiant": empreinte,
        "famille": "pompes_centrifuges",
        "fabricant": "Fabricant démo",
        "modele": "P-1",
        "version": "1",
        "source": "source démo",
        "licence": "droit démo",
        "date_document": "2024-02-02",
        "langue": "fr",
        "pages": 4,
        "niveau_acces": "indexation",
        "autorisation_utilisation": "autorise_indexation",
        "empreinte_sha256": empreinte,
    }
    base.update(remplacements)
    return FicheCorpus(**base)


def test() -> None:
    assert all(cible["statut"] == "a_rechercher" for cible in CIBLES_RECHERCHE)
    assert {cible["famille"] for cible in CIBLES_RECHERCHE} == {
        "pompes_centrifuges",
        "ventilateurs_industriels",
    }
    assert document_eligible("attention.pdf") is False
    assert document_eligible("notice-pompe.pdf") is False
    inventaire = inventaire_vide()
    assert inventaire["effectif_reel"] == 0
    assert inventaire["documents_reels"] == []
    depose = json.loads((RACINE / "data" / "corpus" / "inventaire.json").read_text(encoding="utf-8"))
    assert depose["documents_reels"] == []
    assert depose["effectif_reel"] == 0

    premiere = "ab" * 32
    seconde = "cd" * 32
    lot = controler_lot(
        [
            fiche(premiere),
            fiche(seconde, version="2"),
            fiche(premiere),
        ]
    )
    assert lot["doublons_empreinte"] == [premiere]
    assert lot["pret_corpus"] is False
    conflit = controler_lot([fiche(premiere), fiche(seconde)])
    assert seconde in conflit["conflits_version"]

    photo = RattachementPhoto(
        empreinte_photo="ef" * 32,
        equipement_id="EQ-DEMO-POMPE",
        documents=[premiere],
        autorisation_photo="autorisee",
        validation_analyse="VALIDATED",
    )
    assert photo.validation_analyse == "PENDING_HUMAN_VALIDATION"
    lien = rattacher_photo(photo, [fiche(premiere)])
    assert lien["accepter"] is True
    assert lien["indexer_description"] is False
    refusee = rattacher_photo(
        RattachementPhoto(
            empreinte_photo="ef" * 32,
            equipement_id="EQ-DEMO-POMPE",
            documents=[premiere],
            autorisation_photo="en_attente",
        ),
        [fiche(premiere)],
    )
    assert refusee["accepter"] is False
    print("PREPARATION_CORPUS_OK")


if __name__ == "__main__":
    test()
