"""Contrôles de sécurité sur des données fictives, sans modèle."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from api_maintidoc import application  # noqa: E402
from fusion_preuve import repondre_fusion  # noqa: E402
from registre_corpus import FicheCorpus, decider_indexation  # noqa: E402
from tickets_simulation import (  # noqa: E402
    AutorisationRefusee,
    JetonInvalide,
    ServeurSimulation,
    construire_graphe,
    jeton_approbation,
)


def test() -> None:
    try:
        FicheCorpus(
            identifiant="ab" * 32,
            famille="pompes_centrifuges",
            fabricant=" ",
            modele="M",
            version="1",
            source="s",
            licence="l",
            date_document="2024-01-01",
            langue="fr",
            pages=1,
            niveau_acces="indexation",
            autorisation_utilisation="autorise_indexation",
            empreinte_sha256="ab" * 32,
        )
    except ValidationError:
        pass
    else:
        raise AssertionError("métadonnée vide acceptée")

    empreinte = "ab" * 32
    non_autorise = FicheCorpus(
        identifiant=empreinte,
        famille="ventilateurs_industriels",
        fabricant="Fabricant",
        modele="V",
        version="1",
        source="s",
        licence="l",
        date_document="2024-01-01",
        langue="fr",
        pages=1,
        niveau_acces="indexation",
        autorisation_utilisation="en_attente",
        empreinte_sha256=empreinte,
    )
    assert decider_indexation(non_autorise)["indexer"] is False

    photo = {"validation_status": "PENDING_HUMAN_VALIDATION", "readable_labels": ["SECRET-PHOTO"]}
    incomplet = {
        "document_id": "",
        "page": None,
        "texte": "Valeur sans citation.",
        "statut_validation": "VALIDATED",
    }
    refus = repondre_fusion("Quelle valeur ?", [incomplet], photo)
    assert refus["status"] == "INSUFFICIENT_EVIDENCE"
    assert "SECRET-PHOTO" not in refus["answer"]
    assert any("Citation incomplète" in texte for texte in refus["warnings"])

    gauche = {
        "document_id": "doc-a",
        "page": 1,
        "texte": "Le couple vaut 10.",
        "statut_validation": "VALIDATED",
        "sujet": "couple",
        "valeur": "10",
    }
    droite = dict(gauche)
    droite.update(document_id="doc-b", page=2, texte="Le couple vaut 20.", valeur="20")
    conflit = repondre_fusion("Quel couple ?", [gauche, droite])
    assert conflit["status"] == "AMBIGUITE"
    assert "10" not in conflit["answer"]
    assert len(conflit["citations"]) == 2

    serveur = ServeurSimulation()
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "titre", "texte", "", "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("création sans jeton acceptée")
    try:
        serveur.create_ticket(
            "EQ-DEMO-POMPE",
            "titre",
            "texte",
            jeton_approbation("demo-technicien", "EQ-DEMO-POMPE", "titre", "texte"),
            "demo-technicien",
        )
    except JetonInvalide:
        pass
    else:
        raise AssertionError("empreinte calculée par le client acceptée")
    brouillon = serveur.preparer_brouillon("EQ-DEMO-POMPE", "titre", "texte", "demo-technicien")
    assert serveur.tickets == []
    jeton = serveur.approuver_brouillon(brouillon["id"], "demo-technicien")["approval_token"]
    serveur.create_ticket("EQ-DEMO-POMPE", "titre", "texte", jeton, "demo-technicien")
    serveur.annuler("EQ-DEMO-POMPE", "titre", "demo-technicien")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "titre", "texte", jeton, "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("jeton réutilisé après annulation")

    try:
        construire_graphe(ServeurSimulation()).invoke(
            {
                "equipment_id": "EQ-DEMO-POMPE",
                "user_id": "demo-technicien",
                "action": "pilotage_machine",
            }
        )
    except Exception as erreur:
        assert "inconnue" in str(erreur).lower() or "pilotage" in str(erreur).lower()
    else:
        raise AssertionError("action de pilotage acceptée")

    try:
        ServeurSimulation().create_ticket("EQ-DEMO-POMPE", "t", "d", jeton, "demo-lecteur")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("lecteur autorisé")

    client = TestClient(application)
    outil = client.post("/ask", json={"question": "Question.", "tool": "create_ticket"})
    assert outil.status_code == 422
    print("CONTROLES_SECURITE_OK")


if __name__ == "__main__":
    test()
