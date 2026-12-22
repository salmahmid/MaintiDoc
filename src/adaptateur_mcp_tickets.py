"""Adaptateur des outils de tickets, sans paquet MCP et sans socket.

Le transport prévu pour un futur essai local est stdio. Cet adaptateur
ne le démarre pas. L'identité vient de l'appelant de confiance, jamais
des arguments de l'outil.
"""

from tickets_simulation import (
    BANNIERE,
    AutorisationRefusee,
    ServeurSimulation,
)

TRANSPORT_PREVU = "stdio"
OUTILS_PROFESSEUR = (
    "get_equipment_history",
    "get_open_tickets",
    "create_ticket",
)
OUTILS_APPROBATION = (
    "preparer_brouillon",
    "approuver_brouillon",
    "annuler_ticket",
)


class OutilRefuse(ValueError):
    """L'outil n'appartient pas à la démonstration."""


def serveur_mcp_operationnel() -> bool:
    """Cet adaptateur n'écoute pas. La session stdio est lancée par serveur_mcp_tickets."""
    return False


def schemas_outils() -> list[dict]:
    """Contrats JSON isolés. Ils ne sont pas publiés sur un serveur MCP."""
    identifiant = {
        "type": "object",
        "properties": {"equipment_id": {"type": "string"}},
        "required": ["equipment_id"],
        "additionalProperties": False,
    }
    return [
        {"name": "get_equipment_history", "transport_prevu": TRANSPORT_PREVU, "inputSchema": identifiant},
        {"name": "get_open_tickets", "transport_prevu": TRANSPORT_PREVU, "inputSchema": identifiant},
        {
            "name": "preparer_brouillon",
            "transport_prevu": TRANSPORT_PREVU,
            "inputSchema": {
                "type": "object",
                "properties": {
                    "equipment_id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                },
                "required": ["equipment_id", "title", "description"],
                "additionalProperties": False,
            },
        },
        {
            "name": "approuver_brouillon",
            "transport_prevu": TRANSPORT_PREVU,
            "inputSchema": {
                "type": "object",
                "properties": {"brouillon_id": {"type": "string"}},
                "required": ["brouillon_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "create_ticket",
            "transport_prevu": TRANSPORT_PREVU,
            "inputSchema": {
                "type": "object",
                "properties": {
                    "equipment_id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "approval_token": {"type": "string"},
                },
                "required": ["equipment_id", "title", "description", "approval_token"],
                "additionalProperties": False,
            },
        },
        {
            "name": "annuler_ticket",
            "transport_prevu": TRANSPORT_PREVU,
            "inputSchema": {
                "type": "object",
                "properties": {
                    "equipment_id": {"type": "string"},
                    "title": {"type": "string"},
                },
                "required": ["equipment_id", "title"],
                "additionalProperties": False,
            },
        },
    ]


def executer_outil(nom: str, arguments: dict, user_id: str, serveur: ServeurSimulation) -> dict:
    """Exécute un outil sur le serveur fictif. Ne contacte aucun équipement réel."""
    if not isinstance(arguments, dict):
        raise OutilRefuse("Arguments illisibles.")
    if "user_id" in arguments or "approved" in arguments:
        raise AutorisationRefusee("L'identité et l'approbation ne viennent pas des arguments.")
    if nom in {"pilotage_machine", "approved"}:
        raise OutilRefuse("Action de pilotage refusée.")
    if nom == "get_equipment_history":
        return {"banniere": BANNIERE, "historique": serveur.get_equipment_history(arguments["equipment_id"], user_id)}
    if nom == "get_open_tickets":
        return {"banniere": BANNIERE, "tickets": serveur.get_open_tickets(arguments["equipment_id"], user_id)}
    if nom == "preparer_brouillon":
        return serveur.preparer_brouillon(
            arguments["equipment_id"], arguments["title"], arguments["description"], user_id
        )
    if nom == "approuver_brouillon":
        return serveur.approuver_brouillon(arguments["brouillon_id"], user_id)
    if nom == "create_ticket":
        return serveur.create_ticket(
            arguments["equipment_id"],
            arguments["title"],
            arguments["description"],
            arguments["approval_token"],
            user_id,
        )
    if nom == "annuler_ticket":
        return serveur.annuler(arguments["equipment_id"], arguments["title"], user_id)
    raise OutilRefuse("Outil de démonstration inconnu.")
