"""Serveur MCP stdio pour les tickets fictifs.

L'identité vient de l'environnement du processus, jamais des arguments.
Aucun port n'est ouvert. Aucun équipement réel n'est contacté.
"""

import json
import os
from collections.abc import Mapping

os.environ.setdefault("PYDANTIC_DISABLE_PLUGINS", "1")

from mcp.server.context import ServerRequestContext
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.shared.exceptions import MCPError
from mcp_types import INVALID_PARAMS

from adaptateur_mcp_tickets import executer_outil, schemas_outils
from tickets_simulation import (
    AutorisationRefusee,
    ServeurSimulation,
)

UTILISATEUR = os.environ.get("MAINTIDOC_DEMO_USER", "demo-technicien")
_INTERDITS = {"pilotage_machine", "approved"}
_PROPRIETES = {schema["name"]: set(schema["inputSchema"]["properties"]) for schema in schemas_outils()}


def creer_simulation() -> ServeurSimulation:
    """Une mémoire de démonstration pour toute la vie du processus."""
    brut = os.environ.get("MAINTIDOC_DUREE_JETON")
    if brut is None or brut == "":
        return ServeurSimulation()
    return ServeurSimulation(duree_jeton=int(brut))


SIMULATION = creer_simulation()


def _arguments(params: Mapping[str, object] | None) -> dict:
    if not params:
        return {}
    brut = params.get("arguments") or {}
    if not isinstance(brut, dict):
        raise MCPError(INVALID_PARAMS, "OutilRefuse: Arguments illisibles.")
    return brut


async def refuser_identite_cliente(
    ctx: ServerRequestContext,
    call_next,
):
    """Refuse une identité ou une approbation glissée dans l'appel d'outil."""
    if ctx.method == "tools/call":
        params = ctx.params if isinstance(ctx.params, Mapping) else {}
        nom = str(params.get("name", ""))
        if nom in _INTERDITS:
            raise MCPError(INVALID_PARAMS, "OutilRefuse: Action de pilotage refusée.")
        arguments = _arguments(params)
        if "user_id" in arguments or "approved" in arguments:
            raise MCPError(
                INVALID_PARAMS,
                "AutorisationRefusee: L'identité et l'approbation ne viennent pas des arguments.",
            )
        if nom in _PROPRIETES:
            inconnus = set(arguments) - _PROPRIETES[nom]
            if inconnus:
                raise MCPError(
                    INVALID_PARAMS,
                    "OutilRefuse: Arguments non admis: " + ", ".join(sorted(inconnus)),
                )
    return await call_next(ctx)


def _appeler(nom: str, arguments: dict) -> str:
    try:
        resultat = executer_outil(nom, arguments, UTILISATEUR, SIMULATION)
    except (AutorisationRefusee, ValueError) as exc:
        raise ToolError(f"{type(exc).__name__}: {exc}") from exc
    return json.dumps(resultat, ensure_ascii=False)


def construire_serveur() -> MCPServer:
    """Outils du professeur et cycle d'approbation, sur stdio seulement."""
    serveur = MCPServer(
        name="maintidoc-tickets-fictifs",
        instructions="FICTIF — aucun équipement réel, aucun ticket industriel.",
        version="1",
        log_level="ERROR",
    )
    serveur.middleware.append(refuser_identite_cliente)

    @serveur.tool(structured_output=False)
    def get_equipment_history(equipment_id: str) -> str:
        """Historique fictif d'un équipement de démonstration."""
        return _appeler("get_equipment_history", {"equipment_id": equipment_id})

    @serveur.tool(structured_output=False)
    def get_open_tickets(equipment_id: str) -> str:
        """Tickets fictifs encore ouverts pour un équipement de démonstration."""
        return _appeler("get_open_tickets", {"equipment_id": equipment_id})

    @serveur.tool(structured_output=False)
    def preparer_brouillon(equipment_id: str, title: str, description: str) -> str:
        """Enregistre un brouillon. Ne crée pas de ticket."""
        return _appeler(
            "preparer_brouillon",
            {"equipment_id": equipment_id, "title": title, "description": description},
        )

    @serveur.tool(structured_output=False)
    def approuver_brouillon(brouillon_id: str) -> str:
        """Émet le jeton serveur lié au brouillon exact."""
        return _appeler("approuver_brouillon", {"brouillon_id": brouillon_id})

    @serveur.tool(structured_output=False)
    def create_ticket(equipment_id: str, title: str, description: str, approval_token: str) -> str:
        """Crée un ticket fictif si le jeton serveur correspond au texte exact."""
        return _appeler(
            "create_ticket",
            {
                "equipment_id": equipment_id,
                "title": title,
                "description": description,
                "approval_token": approval_token,
            },
        )

    @serveur.tool(structured_output=False)
    def annuler_ticket(equipment_id: str, title: str) -> str:
        """Annule le ticket fictif ouvert portant ce titre."""
        return _appeler("annuler_ticket", {"equipment_id": equipment_id, "title": title})

    return serveur


def main() -> None:
    construire_serveur().run(transport="stdio")


if __name__ == "__main__":
    main()
