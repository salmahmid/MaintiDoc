"""Validation du registre, sans document réel et sans indexation."""

import hashlib
import sys
import tempfile
from pathlib import Path

from pydantic import ValidationError

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from registre_corpus import FicheCorpus, decider_indexation, empreinte_fichier  # noqa: E402


def fiche(**remplacements) -> FicheCorpus:
    empreinte = "ab" * 32
    base = {
        "identifiant": empreinte,
        "famille": "pompes_centrifuges",
        "fabricant": "Fabricant démo",
        "modele": "Modele démo",
        "version": "1",
        "source": "dépôt local autorisé",
        "licence": "licence fournie par le détenteur",
        "date_document": "2024-01-15",
        "langue": "fr",
        "pages": 12,
        "niveau_acces": "indexation",
        "autorisation_utilisation": "autorise_indexation",
        "empreinte_sha256": empreinte,
    }
    base.update(remplacements)
    return FicheCorpus(**base)


def test() -> None:
    decision = decider_indexation(fiche(), fiche().empreinte_sha256)
    assert decision["indexer"] is True
    assert decision["collection"] == "corpus_maintenance"

    attente = decider_indexation(fiche(autorisation_utilisation="en_attente"))
    assert attente["indexer"] is False
    assert "autorisation" in attente["motifs"][0]

    diverge = decider_indexation(fiche(), "cd" * 32)
    assert diverge["indexer"] is False

    try:
        fiche(famille="compresseurs")
    except ValidationError:
        pass
    else:
        raise AssertionError("famille inconnue acceptée")

    try:
        fiche(licence="  ")
    except ValidationError:
        pass
    else:
        raise AssertionError("licence vide acceptée")

    with tempfile.TemporaryDirectory() as tmp:
        chemin = Path(tmp) / "synthetique.pdf"
        contenu = b"%PDF-1.4 synthetique non autorise"
        chemin.write_bytes(contenu)
        empreinte = empreinte_fichier(chemin)
        assert empreinte == hashlib.sha256(contenu).hexdigest()
        reel = fiche(identifiant=empreinte, empreinte_sha256=empreinte)
        assert decider_indexation(reel, empreinte_fichier(chemin))["indexer"] is True
    print("REGISTRE_CORPUS_OK")


if __name__ == "__main__":
    test()
