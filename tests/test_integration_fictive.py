"""Chaîne fictive : droit, citation, photo, ticket et API. Aucun modèle."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from api_maintidoc import application  # noqa: E402
from fusion_preuve import repondre_fusion  # noqa: E402
from registre_corpus import (  # noqa: E402
    FicheCorpus,
    RattachementEquipement,
    decider_indexation,
    rattacher_equipement,
)
from tickets_simulation import (  # noqa: E402
    AutorisationRefusee,
    JetonInvalide,
    ServeurSimulation,
    construire_graphe,
)


def fiche(empreinte: str, autorisation: str) -> FicheCorpus:
    return FicheCorpus(
        identifiant=empreinte,
        famille="pompes_centrifuges",
        fabricant="Fabricant fictif",
        modele="DEMO-P",
        version="0",
        source="jeu fictif",
        licence="aucune, donnée fictive",
        date_document="2024-01-01",
        langue="fr",
        pages=1,
        niveau_acces="demonstration",
        autorisation_utilisation=autorisation,
        empreinte_sha256=empreinte,
    )


def test() -> None:
    empreinte = "ab" * 32
    attente = fiche(empreinte, "en_attente")
    assert decider_indexation(attente)["indexer"] is False
    assert decider_indexation(attente)["collection"] is None
    lien = rattacher_equipement(
        RattachementEquipement(equipement_id="EQ-DEMO-POMPE", documents=[empreinte]),
        [attente],
    )
    assert lien["accepter"] is False
    assert lien["indexer"] is False
    try:
        RattachementEquipement(equipement_id="POMPE-REELLE", documents=[empreinte])
    except ValidationError:
        pass
    else:
        raise AssertionError("équipement réel accepté")

    autorisee = fiche(empreinte, "autorise_indexation")
    assert rattacher_equipement(
        RattachementEquipement(equipement_id="EQ-DEMO-POMPE", documents=[empreinte]),
        [autorisee],
    )["accepter"] is True

    photo = {"validation_status": "PENDING_HUMAN_VALIDATION", "readable_labels": ["PLAQUE-FICTIVE"]}
    preuve = {
        "document_id": "doc-fictif",
        "page": 4,
        "texte": "Le débit fictif vaut 10.",
        "statut_validation": "VALIDATED",
        "sujet": "debit",
        "valeur": "10",
    }
    autre = dict(preuve)
    autre.update(document_id="doc-fictif-b", page=5, texte="Le débit fictif vaut 12.", valeur="12")
    conflit = repondre_fusion("Quel débit ?", [preuve, autre], photo)
    assert conflit["status"] == "AMBIGUITE"
    assert "PLAQUE-FICTIVE" not in conflit["answer"]
    assert conflit["photo_utilisee_comme_preuve"] is False
    assert all(citation["page"] is not None and citation["document_id"] for citation in conflit["citations"])
    vide = repondre_fusion("Quelle est la température de l'huile fictive ?", [])
    assert vide["status"] == "INSUFFICIENT_EVIDENCE"

    serveur = ServeurSimulation()
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "titre fictif", "description fictive", "", "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("ticket sans approbation")
    try:
        construire_graphe(serveur).invoke(
            {"equipment_id": "EQ-DEMO-POMPE", "user_id": "demo-technicien", "action": "pilotage_machine"}
        )
    except ValueError as erreur:
        assert "inconnue" in str(erreur)
    else:
        raise AssertionError("pilotage accepté")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "t", "d", "jeton", "demo-lecteur")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("lecteur autorisé à créer")

    client = TestClient(application)
    assert client.get("/health").status_code == 200
    assert client.post("/ask", json={"question": "Question fictive.", "mode": "agent"}).status_code == 422
    print("INTEGRATION_FICTIVE_OK")


if __name__ == "__main__":
    test()
