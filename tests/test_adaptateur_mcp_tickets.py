"""Contrats de l'adaptateur. Aucun client MCP n'est lancé."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from adaptateur_mcp_tickets import (  # noqa: E402
    OUTILS_PROFESSEUR,
    TRANSPORT_PREVU,
    AutorisationRefusee,
    OutilRefuse,
    executer_outil,
    schemas_outils,
    serveur_mcp_operationnel,
)
from tickets_simulation import JetonInvalide, ServeurSimulation  # noqa: E402


def test() -> None:
    assert serveur_mcp_operationnel() is False
    assert TRANSPORT_PREVU == "stdio"
    noms = [schema["name"] for schema in schemas_outils()]
    assert set(OUTILS_PROFESSEUR) <= set(noms)
    assert all(schema["additionalProperties"] is False for schema in (item["inputSchema"] for item in schemas_outils()))
    source = (RACINE / "src" / "adaptateur_mcp_tickets.py").read_text(encoding="utf-8")
    assert "import mcp" not in source
    assert "import socket" not in source
    assert "psycopg" not in source

    serveur = ServeurSimulation()
    historique = executer_outil(
        "get_equipment_history", {"equipment_id": "EQ-DEMO-POMPE"}, "demo-lecteur", serveur
    )
    assert historique["historique"][0]["evenement"] == "contrôle fictif"
    assert executer_outil(
        "get_open_tickets", {"equipment_id": "EQ-DEMO-POMPE"}, "demo-lecteur", serveur
    )["tickets"] == []
    brouillon = executer_outil(
        "preparer_brouillon",
        {"equipment_id": "EQ-DEMO-POMPE", "title": "Titre adaptateur", "description": "Texte exact."},
        "demo-technicien",
        serveur,
    )
    assert brouillon["title"] == "Titre adaptateur"
    assert serveur.tickets == []
    approbation = executer_outil(
        "approuver_brouillon", {"brouillon_id": brouillon["id"]}, "demo-technicien", serveur
    )
    arguments = {
        "equipment_id": "EQ-DEMO-POMPE",
        "title": "Titre adaptateur",
        "description": "Texte exact.",
        "approval_token": approbation["approval_token"],
    }
    ticket = executer_outil("create_ticket", arguments, "demo-technicien", serveur)
    rejeu = executer_outil("create_ticket", arguments, "demo-technicien", serveur)
    assert rejeu["numero"] == ticket["numero"]
    assert len(serveur.tickets) == 1
    try:
        executer_outil(
            "create_ticket",
            {**arguments, "description": "Texte modifié."},
            "demo-technicien",
            serveur,
        )
    except JetonInvalide:
        pass
    else:
        raise AssertionError("contenu modifié accepté")
    try:
        executer_outil("create_ticket", {**arguments, "approved": True}, "demo-technicien", serveur)
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("approved accepté")
    try:
        executer_outil("pilotage_machine", {}, "demo-technicien", serveur)
    except OutilRefuse:
        pass
    else:
        raise AssertionError("pilotage accepté")
    annule = executer_outil(
        "annuler_ticket",
        {"equipment_id": "EQ-DEMO-POMPE", "title": "Titre adaptateur"},
        "demo-technicien",
        serveur,
    )
    assert annule["statut"] == "annule"
    print("ADAPTATEUR_MCP_OK")


if __name__ == "__main__":
    test()
