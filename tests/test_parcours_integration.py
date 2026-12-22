"""Parcours fictif de bout en bout. Le protocole MCP n'est pas utilisé."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from tickets_simulation import (  # noqa: E402
    BANNIERE,
    AutorisationRefusee,
    JetonInvalide,
    ServeurSimulation,
    construire_graphe,
)
from transport_http_demonstration import creer_application_demonstration  # noqa: E402


TITRE = "Fuite fictive du parcours"
DESCRIPTION = "Contenu exact à approuver."
EQUIPEMENT = "EQ-DEMO-POMPE"
UTILISATEUR = "demo-technicien"


def parcours_langgraph() -> None:
    serveur = ServeurSimulation()
    graphe = construire_graphe(serveur)
    base = {"equipment_id": EQUIPEMENT, "user_id": UTILISATEUR}
    historique = graphe.invoke({**base, "action": "historique"})
    assert historique["resultat"]["historique"][0]["banniere"] == BANNIERE
    ouverts = graphe.invoke({**base, "action": "tickets"})
    assert ouverts["resultat"]["tickets"] == []
    brouillon = graphe.invoke(
        {**base, "action": "brouillon", "title": TITRE, "description": DESCRIPTION}
    )["resultat"]["brouillon"]
    assert brouillon["title"] == TITRE
    assert brouillon["description"] == DESCRIPTION
    assert serveur.tickets == []
    approbation = graphe.invoke(
        {**base, "action": "approuver", "brouillon_id": brouillon["id"]}
    )["resultat"]["approbation"]
    assert serveur.tickets == []
    ticket = graphe.invoke(
        {
            **base,
            "action": "creer",
            "title": TITRE,
            "description": DESCRIPTION,
            "approval_token": approbation["approval_token"],
        }
    )["resultat"]["ticket"]
    rejeu = graphe.invoke(
        {
            **base,
            "action": "creer",
            "title": TITRE,
            "description": DESCRIPTION,
            "approval_token": approbation["approval_token"],
        }
    )["resultat"]["ticket"]
    assert rejeu["numero"] == ticket["numero"]
    assert len(serveur.tickets) == 1
    try:
        graphe.invoke(
            {
                **base,
                "action": "creer",
                "title": TITRE,
                "description": "Contenu modifié.",
                "approval_token": approbation["approval_token"],
            }
        )
    except Exception as erreur:
        assert isinstance(erreur, JetonInvalide) or "contenu" in str(erreur).lower() or "jeton" in str(erreur).lower()
    else:
        raise AssertionError("contenu modifié accepté par LangGraph")
    annule = graphe.invoke({**base, "action": "annuler", "title": TITRE})["resultat"]["ticket"]
    assert annule["statut"] == "annule"
    try:
        graphe.invoke(
            {
                "equipment_id": "POMPE-REELLE",
                "user_id": "demo-lecteur",
                "action": "historique",
            }
        )
    except Exception as erreur:
        assert isinstance(erreur, AutorisationRefusee) or "EQ-DEMO" in str(erreur)
    else:
        raise AssertionError("équipement réel accepté par LangGraph")
    assert all(element["equipment_id"].startswith("EQ-DEMO-") for element in serveur.tickets)
    print("PARCOURS_LANGGRAPH_OK")


def parcours_http() -> None:
    serveur = ServeurSimulation()
    client = TestClient(creer_application_demonstration(serveur))
    entete = {"X-Utilisateur-Demo": UTILISATEUR}
    historique = client.get("/demonstration/historique", params={"equipment_id": EQUIPEMENT}, headers=entete)
    assert historique.status_code == 200
    tickets = client.get("/demonstration/tickets", params={"equipment_id": EQUIPEMENT}, headers=entete)
    assert tickets.json()["tickets"] == []
    brouillon = client.post(
        "/demonstration/brouillons",
        headers=entete,
        json={"equipment_id": EQUIPEMENT, "title": TITRE, "description": DESCRIPTION},
    )
    assert brouillon.status_code == 200
    assert brouillon.json()["title"] == TITRE
    assert serveur.tickets == []
    approbation = client.post(
        "/demonstration/approbations",
        headers=entete,
        json={"brouillon_id": brouillon.json()["id"]},
    )
    assert approbation.status_code == 200
    corps = {
        "equipment_id": EQUIPEMENT,
        "title": TITRE,
        "description": DESCRIPTION,
        "approval_token": approbation.json()["approval_token"],
    }
    creation = client.post("/demonstration/tickets", headers=entete, json=corps)
    rejeu = client.post("/demonstration/tickets", headers=entete, json=corps)
    assert creation.json()["numero"] == rejeu.json()["numero"]
    assert len(serveur.tickets) == 1
    modifie = dict(corps)
    modifie["description"] = "Contenu modifié."
    assert client.post("/demonstration/tickets", headers=entete, json=modifie).status_code == 403
    annulation = client.post(
        "/demonstration/annulations",
        headers=entete,
        json={"equipment_id": EQUIPEMENT, "title": TITRE},
    )
    assert annulation.json()["statut"] == "annule"
    assert client.get(
        "/demonstration/historique",
        params={"equipment_id": "POMPE-REELLE"},
        headers={"X-Utilisateur-Demo": "demo-lecteur"},
    ).status_code == 403
    print("PARCOURS_HTTP_OK")


def test() -> None:
    parcours_langgraph()
    parcours_http()
    print("MCP_PROTOCOLE_NON_EXECUTE")


if __name__ == "__main__":
    test()
