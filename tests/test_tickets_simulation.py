"""Workflow fictif : droits, jeton, doublon et annulation."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from tickets_simulation import (  # noqa: E402
    BANNIERE,
    AutorisationRefusee,
    DoublonTicket,
    JetonInvalide,
    ServeurSimulation,
    construire_graphe,
    jeton_approbation,
)


def test() -> None:
    serveur = ServeurSimulation()
    historique = serveur.get_equipment_history("EQ-DEMO-POMPE", "demo-lecteur")
    assert historique[0]["banniere"] == BANNIERE
    try:
        serveur.get_equipment_history("POMPE-REELLE", "demo-lecteur")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("équipement hors démonstration accepté")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "titre", "texte", "jeton", "demo-lecteur")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("lecteur autorisé à créer")

    titre = "Fuite fictive"
    description = "Description fictive exacte."
    try:
        serveur.create_ticket(
            "EQ-DEMO-POMPE",
            titre,
            description,
            jeton_approbation("demo-technicien", "EQ-DEMO-POMPE", titre, description),
            "demo-technicien",
        )
    except JetonInvalide:
        pass
    else:
        raise AssertionError("empreinte calculée par le client acceptée")
    brouillon = serveur.preparer_brouillon("EQ-DEMO-POMPE", titre, description, "demo-technicien")
    assert serveur.tickets == []
    jeton = serveur.approuver_brouillon(brouillon["id"], "demo-technicien")["approval_token"]
    ticket = serveur.create_ticket("EQ-DEMO-POMPE", titre, description, jeton, "demo-technicien")
    assert ticket["statut"] == "ouvert"
    assert ticket["banniere"] == BANNIERE
    rejeu = serveur.create_ticket("EQ-DEMO-POMPE", titre, description, jeton, "demo-technicien")
    assert rejeu["numero"] == ticket["numero"]
    assert len(serveur.get_open_tickets("EQ-DEMO-POMPE", "demo-lecteur")) == 1
    autre = "Autre description fictive."
    second = serveur.preparer_brouillon("EQ-DEMO-POMPE", titre, autre, "demo-technicien")
    jeton_autre = serveur.approuver_brouillon(second["id"], "demo-technicien")["approval_token"]
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", titre, autre, jeton_autre, "demo-technicien")
    except DoublonTicket:
        pass
    else:
        raise AssertionError("doublon accepté")
    annule = serveur.annuler("EQ-DEMO-POMPE", titre, "demo-technicien")
    assert annule["statut"] == "annule"
    assert serveur.get_open_tickets("EQ-DEMO-POMPE", "demo-lecteur") == []
    actions = [ligne["action"] for ligne in serveur.journal]
    assert "creation_refusee" in actions
    assert "creation" in actions
    assert "annulation" in actions

    graphe = construire_graphe(ServeurSimulation())
    resultat = graphe.invoke(
        {"equipment_id": "EQ-DEMO-POMPE", "user_id": "demo-lecteur", "action": "historique"}
    )
    assert resultat["resultat"]["historique"][0]["banniere"] == BANNIERE
    print("TICKETS_SIMULATION_OK")


if __name__ == "__main__":
    test()
