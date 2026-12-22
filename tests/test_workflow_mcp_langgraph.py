"""Le graphe LangGraph appelle le serveur MCP stdio. Il ne refait pas la batterie de 18 minutes."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from tickets_simulation import AutorisationRefusee, BANNIERE  # noqa: E402
from workflow_mcp_langgraph import (  # noqa: E402
    OutilMcpRefuse,
    SessionWorkflow,
    construire_graphe_mcp,
    decrire_integration,
)

EQUIPEMENT = "EQ-DEMO-POMPE"
TITRE = "Fuite graphe mcp"
DESCRIPTION = "Texte exact du graphe."


def test() -> None:
    source = (RACINE / "src" / "workflow_mcp_langgraph.py").read_text(encoding="utf-8")
    assert "session.appeler" in source
    assert "get_equipment_history(" not in source
    assert "psycopg" not in source
    avant = decrire_integration(None)
    assert avant["sdk_installe"] is True
    assert avant["serveur_actif"] is False
    assert avant["protocole"] is None
    assert avant["workflow_via_mcp"] is True
    assert avant["transport"] == "stdio"

    session = SessionWorkflow("demo-technicien")
    try:
        session.ouvrir()
        pendant = decrire_integration(session)
        if not pendant["serveur_actif"] or pendant["protocole"] != "2025-11-25":
            raise AssertionError(pendant)
        graphe = construire_graphe_mcp(session)
        historique = graphe.invoke(
            {"equipment_id": EQUIPEMENT, "user_id": "demo-technicien", "action": "historique"}
        )["resultat"]
        if historique["banniere"] != BANNIERE or not historique["historique"]:
            raise AssertionError(historique)
        if graphe.invoke(
            {"equipment_id": EQUIPEMENT, "user_id": "demo-technicien", "action": "tickets"}
        )["resultat"]["tickets"]:
            raise AssertionError("tickets déjà ouverts")
        brouillon = graphe.invoke(
            {
                "equipment_id": EQUIPEMENT,
                "user_id": "demo-technicien",
                "action": "brouillon",
                "title": TITRE,
                "description": DESCRIPTION,
            }
        )["resultat"]
        if graphe.invoke(
            {"equipment_id": EQUIPEMENT, "user_id": "demo-technicien", "action": "tickets"}
        )["resultat"]["tickets"]:
            raise AssertionError("le brouillon a créé un ticket")
        try:
            graphe.invoke(
                {"equipment_id": EQUIPEMENT, "user_id": "demo-lecteur", "action": "historique"}
            )
        except AutorisationRefusee:
            pass
        else:
            raise AssertionError("identité déclarée acceptée")
        try:
            session.appeler("get_equipment_history", {"equipment_id": EQUIPEMENT, "user_id": "demo-collegue"})
        except AutorisationRefusee:
            pass
        else:
            raise AssertionError("user_id dans les arguments accepté")
        try:
            graphe.invoke({"equipment_id": EQUIPEMENT, "user_id": "demo-technicien", "action": "pilotage_machine"})
        except ValueError:
            pass
        else:
            raise AssertionError("pilotage accepté par le graphe")
        try:
            session.appeler("pilotage_machine", {})
        except OutilMcpRefuse as erreur:
            if "OutilRefuse" not in str(erreur):
                raise
        else:
            raise AssertionError("pilotage accepté par le serveur")

        approbation = graphe.invoke(
            {
                "user_id": "demo-technicien",
                "action": "approuver",
                "brouillon_id": brouillon["id"],
            }
        )["resultat"]
        arguments = {
            "equipment_id": EQUIPEMENT,
            "user_id": "demo-technicien",
            "action": "creer",
            "title": TITRE,
            "description": DESCRIPTION,
            "approval_token": approbation["approval_token"],
        }
        ticket = graphe.invoke(arguments)["resultat"]
        rejeu = graphe.invoke(arguments)["resultat"]
        if rejeu["numero"] != ticket["numero"] or not ticket["equipment_id"].startswith("EQ-DEMO-"):
            raise AssertionError("idempotence du graphe non respectée")
        try:
            graphe.invoke({**arguments, "description": "Texte modifié."})
        except OutilMcpRefuse as erreur:
            if "JetonInvalide" not in str(erreur):
                raise
        else:
            raise AssertionError("contenu modifié accepté via le graphe")
        print(f"WORKFLOW_MCP_OK {pendant['protocole']}")
    finally:
        session.fermer()
    assert decrire_integration(session)["serveur_actif"] is False


if __name__ == "__main__":
    test()
