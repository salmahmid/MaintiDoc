"""Client MCP réel sur stdio. Aucun port et aucun équipement industriel."""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PYDANTIC_DISABLE_PLUGINS", "1")

print("MCP_IMPORT_DEBUT", flush=True)
import anyio
from mcp import Client, Implementation, StdioServerParameters
from mcp.shared.exceptions import MCPError

print("MCP_IMPORT_FIN", flush=True)

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from tickets_simulation import BANNIERE, jeton_approbation  # noqa: E402

PYTHON = RACINE / ".venv" / "bin" / "python"
EQUIPEMENT = "EQ-DEMO-POMPE"
TITRE = "Fuite mcp stdio"
DESCRIPTION = "Texte exact mcp."


def _parametres(utilisateur: str, duree: str | None = None) -> StdioServerParameters:
    environnement = {
        "PYTHONUNBUFFERED": "1",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "OTEL_SDK_DISABLED": "true",
        "PYDANTIC_DISABLE_PLUGINS": "1",
        "MAINTIDOC_DEMO_USER": utilisateur,
    }
    if duree is not None:
        environnement["MAINTIDOC_DUREE_JETON"] = duree
    return StdioServerParameters(
        command=str(PYTHON),
        args=["-m", "serveur_mcp_tickets"],
        cwd=str(RACINE / "src"),
        env=environnement,
    )


def _texte(resultat) -> str:
    return "\n".join(getattr(bloc, "text", "") for bloc in (resultat.content or []) if getattr(bloc, "text", ""))


def _charge(resultat) -> dict:
    corps = _texte(resultat)
    if getattr(resultat, "is_error", False):
        raise AssertionError(corps)
    return json.loads(corps)


async def _outil_refuse(client: Client, nom: str, arguments: dict, marqueur: str) -> None:
    resultat = await client.call_tool(nom, arguments)
    corps = _texte(resultat)
    if not getattr(resultat, "is_error", False) or marqueur not in corps:
        raise AssertionError(corps or repr(resultat))


async def _protocole_refuse(client: Client, nom: str, arguments: dict, marqueur: str) -> None:
    try:
        resultat = await client.call_tool(nom, arguments)
    except MCPError as exc:
        if marqueur not in exc.message:
            raise AssertionError(exc.message) from exc
        return
    raise AssertionError(_texte(resultat))


async def _scenario() -> None:
    source = (RACINE / "src" / "serveur_mcp_tickets.py").read_text(encoding="utf-8")
    assert "psycopg" not in source
    assert "import socket" not in source
    assert 'transport="stdio"' in source or "transport='stdio'" in source

    async with Client(
        _parametres("demo-technicien"),
        mode="legacy",
        read_timeout_seconds=None,
        client_info=Implementation(name="maintidoc-client-test", version="1"),
    ) as client:
        version = client.protocol_version
        if not version or client.server_info is None or client.server_info.name != "maintidoc-tickets-fictifs":
            raise AssertionError(f"negociation incomplète: {version!r} {client.server_info!r}")
        print(f"MCP_NEGOCIATION_OK {version}")
        noms = {outil.name for outil in (await client.list_tools()).tools}
        if not {"get_equipment_history", "get_open_tickets", "create_ticket"} <= noms:
            raise AssertionError(sorted(noms))

        historique = _charge(await client.call_tool("get_equipment_history", {"equipment_id": EQUIPEMENT}))
        if historique["banniere"] != BANNIERE or not historique["historique"]:
            raise AssertionError(historique)
        if _charge(await client.call_tool("get_open_tickets", {"equipment_id": EQUIPEMENT}))["tickets"]:
            raise AssertionError("tickets déjà ouverts")

        brouillon = _charge(
            await client.call_tool(
                "preparer_brouillon",
                {"equipment_id": EQUIPEMENT, "title": TITRE, "description": DESCRIPTION},
            )
        )
        if _charge(await client.call_tool("get_open_tickets", {"equipment_id": EQUIPEMENT}))["tickets"]:
            raise AssertionError("le brouillon a créé un ticket")

        arguments_vides = {
            "equipment_id": EQUIPEMENT,
            "title": TITRE,
            "description": DESCRIPTION,
            "approval_token": "",
        }
        await _outil_refuse(client, "create_ticket", arguments_vides, "JetonInvalide")
        empreinte = jeton_approbation("demo-technicien", EQUIPEMENT, TITRE, DESCRIPTION)
        await _outil_refuse(client, "create_ticket", {**arguments_vides, "approval_token": empreinte}, "JetonInvalide")
        await _protocole_refuse(client, "create_ticket", {**arguments_vides, "approved": True}, "AutorisationRefusee")
        await _protocole_refuse(
            client, "create_ticket", {**arguments_vides, "user_id": "demo-collegue"}, "AutorisationRefusee"
        )
        await _protocole_refuse(client, "pilotage_machine", {}, "OutilRefuse")

        approbation = _charge(await client.call_tool("approuver_brouillon", {"brouillon_id": brouillon["id"]}))
        arguments = {**arguments_vides, "approval_token": approbation["approval_token"]}
        ticket = _charge(await client.call_tool("create_ticket", arguments))
        rejeu = _charge(await client.call_tool("create_ticket", arguments))
        ouverts = _charge(await client.call_tool("get_open_tickets", {"equipment_id": EQUIPEMENT}))["tickets"]
        if rejeu["numero"] != ticket["numero"] or len(ouverts) != 1 or ouverts[0]["numero"] != ticket["numero"]:
            raise AssertionError("idempotence non respectée")
        if not ticket["equipment_id"].startswith("EQ-DEMO-") or ticket["banniere"] != BANNIERE:
            raise AssertionError(ticket)
        print("MCP_IDEMPOTENCE_OK")

        await _outil_refuse(
            client,
            "create_ticket",
            {**arguments, "description": "Texte modifié."},
            "JetonInvalide",
        )
        annule = _charge(
            await client.call_tool("annuler_ticket", {"equipment_id": EQUIPEMENT, "title": TITRE})
        )
        if annule["statut"] != "annule":
            raise AssertionError(annule)
        await _outil_refuse(client, "create_ticket", arguments, "JetonInvalide")
        if _charge(await client.call_tool("get_open_tickets", {"equipment_id": EQUIPEMENT}))["tickets"]:
            raise AssertionError("ticket encore ouvert après annulation")
        print("MCP_REFUS_OK")

    async with Client(
        _parametres("demo-lecteur"),
        mode="legacy",
        read_timeout_seconds=None,
        client_info=Implementation(name="maintidoc-client-test", version="1"),
    ) as lecteur:
        lu = _charge(await lecteur.call_tool("get_equipment_history", {"equipment_id": EQUIPEMENT}))
        if lu["banniere"] != BANNIERE:
            raise AssertionError(lu)
        await _outil_refuse(
            lecteur,
            "preparer_brouillon",
            {"equipment_id": EQUIPEMENT, "title": "Interdit", "description": "Lecteur."},
            "AutorisationRefusee",
        )
        await _outil_refuse(
            lecteur,
            "create_ticket",
            {
                "equipment_id": EQUIPEMENT,
                "title": "Interdit",
                "description": "Lecteur.",
                "approval_token": "aucun",
            },
            "AutorisationRefusee",
        )

    async with Client(
        _parametres("demo-technicien", duree="-1"),
        mode="legacy",
        read_timeout_seconds=None,
        client_info=Implementation(name="maintidoc-client-test", version="1"),
    ) as expire:
        brouillon_expire = _charge(
            await expire.call_tool(
                "preparer_brouillon",
                {"equipment_id": EQUIPEMENT, "title": "Jeton périmé", "description": "Durée dépassée."},
            )
        )
        jeton_expire = _charge(
            await expire.call_tool("approuver_brouillon", {"brouillon_id": brouillon_expire["id"]})
        )
        await _outil_refuse(
            expire,
            "create_ticket",
            {
                "equipment_id": EQUIPEMENT,
                "title": "Jeton périmé",
                "description": "Durée dépassée.",
                "approval_token": jeton_expire["approval_token"],
            },
            "JetonExpire",
        )
        if _charge(await expire.call_tool("get_open_tickets", {"equipment_id": EQUIPEMENT}))["tickets"]:
            raise AssertionError("un jeton périmé a créé un ticket")
        print("MCP_EXPIRATION_OK")

    print("MCP_CLIENT_REEL_OK")
    print("MCP_SERVEUR_STDIO_OK")


def test() -> None:
    anyio.run(_scenario)


if __name__ == "__main__":
    test()
