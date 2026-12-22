"""Transport HTTP isolé. L'API publique ne reçoit aucune route de mutation."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from api_maintidoc import application as application_publique  # noqa: E402
from tickets_simulation import ServeurSimulation  # noqa: E402
from transport_http_demonstration import creer_application_demonstration  # noqa: E402


def test() -> None:
    public = TestClient(application_publique)
    assert public.get("/health").status_code == 200
    chemins = public.get("/openapi.json").json()["paths"]
    assert set(chemins) == {"/health", "/ask"}
    assert public.post("/demonstration/tickets", json={}).status_code == 404

    serveur = ServeurSimulation()
    client = TestClient(creer_application_demonstration(serveur))
    entete = {"X-Utilisateur-Demo": "demo-technicien"}
    historique = client.get("/demonstration/historique", params={"equipment_id": "EQ-DEMO-POMPE"}, headers=entete)
    assert historique.status_code == 200
    assert historique.json()["historique"][0]["evenement"] == "contrôle fictif"

    refuse = client.post(
        "/demonstration/brouillons",
        headers={"X-Utilisateur-Demo": "demo-lecteur"},
        json={"equipment_id": "EQ-DEMO-POMPE", "title": "Titre", "description": "Texte"},
    )
    assert refuse.status_code == 403
    assert serveur.tickets == []

    indicateur = client.post(
        "/demonstration/tickets",
        headers=entete,
        json={
            "equipment_id": "EQ-DEMO-POMPE",
            "title": "Titre",
            "description": "Texte",
            "approval_token": "jeton",
            "approved": True,
        },
    )
    assert indicateur.status_code == 422
    assert serveur.tickets == []

    brouillon = client.post(
        "/demonstration/brouillons",
        headers=entete,
        json={"equipment_id": "EQ-DEMO-POMPE", "title": "Titre HTTP", "description": "Texte HTTP"},
    )
    assert brouillon.status_code == 200
    assert serveur.tickets == []
    approbation = client.post(
        "/demonstration/approbations",
        headers=entete,
        json={"brouillon_id": brouillon.json()["id"]},
    )
    assert approbation.status_code == 200
    assert serveur.tickets == []
    creation = client.post(
        "/demonstration/tickets",
        headers=entete,
        json={
            "equipment_id": "EQ-DEMO-POMPE",
            "title": "Titre HTTP",
            "description": "Texte HTTP",
            "approval_token": approbation.json()["approval_token"],
        },
    )
    assert creation.status_code == 200
    assert creation.json()["statut"] == "ouvert"
    autre = client.post(
        "/demonstration/tickets",
        headers={"X-Utilisateur-Demo": "demo-collegue"},
        json={
            "equipment_id": "EQ-DEMO-POMPE",
            "title": "Titre HTTP",
            "description": "Texte HTTP",
            "approval_token": approbation.json()["approval_token"],
        },
    )
    assert autre.status_code == 403
    assert len(serveur.tickets) == 1
    inconnu = client.get(
        "/demonstration/historique",
        params={"equipment_id": "EQ-DEMO-INCONNU"},
        headers=entete,
    )
    assert inconnu.status_code == 403
    assert client.post("/demonstration/pilotage", headers=entete, json={}).status_code == 404
    print("TRANSPORT_HTTP_DEMONSTRATION_OK")


if __name__ == "__main__":
    test()
