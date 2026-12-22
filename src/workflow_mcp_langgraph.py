"""Workflow LangGraph branché sur le serveur MCP stdio déjà testé.

Le graphe ne recalcule aucune règle de ticket. L'identité est celle du
processus serveur. Aucun port n'est ouvert et aucun équipement réel
n'est contacté.
"""

import asyncio
import importlib.util
import json
import threading
from pathlib import Path

from tickets_simulation import AutorisationRefusee, EtatWorkflow

RACINE = Path(__file__).resolve().parent.parent
PYTHON = RACINE / ".venv" / "bin" / "python"
_OUTILS = {
    "historique": ("get_equipment_history", ("equipment_id",)),
    "tickets": ("get_open_tickets", ("equipment_id",)),
    "brouillon": ("preparer_brouillon", ("equipment_id", "title", "description")),
    "approuver": ("approuver_brouillon", ("brouillon_id",)),
    "creer": ("create_ticket", ("equipment_id", "title", "description", "approval_token")),
    "annuler": ("annuler_ticket", ("equipment_id", "title")),
}


class OutilMcpRefuse(ValueError):
    """Le serveur MCP a refusé l'appel."""


def decrire_integration(session: "SessionWorkflow | None" = None) -> dict:
    """Sépare le paquet, la session en cours et le branchement du graphe."""
    return {
        "sdk_installe": importlib.util.find_spec("mcp") is not None,
        "protocole": None if session is None else session.protocole,
        "serveur_actif": bool(session and session.actif),
        "workflow_via_mcp": True,
        "transport": "stdio",
    }


class SessionWorkflow:
    """Un processus stdio. Les appels suivants restent dans la même session."""

    def __init__(self, utilisateur: str = "demo-technicien") -> None:
        self.utilisateur_serveur = utilisateur
        self.actif = False
        self.protocole: str | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._pret = threading.Event()
        self._erreur: BaseException | None = None
        self._client = None
        self._fermee: asyncio.Event | None = None

    def ouvrir(self) -> None:
        if self.actif:
            return
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._tourner, name="mcp-workflow", daemon=True)
        self._thread.start()
        if not self._pret.wait(timeout=900):
            self.fermer()
            raise TimeoutError("Le serveur MCP stdio n'a pas négocié à temps.")
        if self._erreur is not None:
            raise self._erreur

    def _tourner(self) -> None:
        assert self._loop is not None
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._tenir())
        except BaseException as exc:
            self._erreur = exc
            self._pret.set()
        finally:
            self.actif = False

    async def _tenir(self) -> None:
        import os

        os.environ.setdefault("PYDANTIC_DISABLE_PLUGINS", "1")
        from mcp import Client, Implementation, StdioServerParameters

        parametres = StdioServerParameters(
            command=str(PYTHON),
            args=["-m", "serveur_mcp_tickets"],
            cwd=str(RACINE / "src"),
            env={
                "PYTHONUNBUFFERED": "1",
                "PYDANTIC_DISABLE_PLUGINS": "1",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "OTEL_SDK_DISABLED": "true",
                "MAINTIDOC_DEMO_USER": self.utilisateur_serveur,
            },
        )
        async with Client(
            parametres,
            mode="legacy",
            read_timeout_seconds=None,
            client_info=Implementation(name="maintidoc-langgraph", version="1"),
        ) as client:
            self._client = client
            self.protocole = client.protocol_version
            self.actif = True
            self._fermee = asyncio.Event()
            self._pret.set()
            await self._fermee.wait()

    def appeler(self, nom: str, arguments: dict) -> dict:
        if not self.actif or self._loop is None or self._client is None:
            raise OutilMcpRefuse("Aucune session MCP active.")
        if not isinstance(arguments, dict) or "user_id" in arguments or "approved" in arguments:
            raise AutorisationRefusee("L'identité et l'approbation ne viennent pas des arguments.")
        futur = asyncio.run_coroutine_threadsafe(self._client.call_tool(nom, arguments), self._loop)
        try:
            resultat = futur.result(timeout=180)
        except Exception as exc:
            message = getattr(exc, "message", None) or str(exc)
            raise OutilMcpRefuse(message) from exc
        texte = "\n".join(
            getattr(bloc, "text", "") for bloc in (resultat.content or []) if getattr(bloc, "text", "")
        )
        if getattr(resultat, "is_error", False):
            raise OutilMcpRefuse(texte)
        return json.loads(texte)

    def fermer(self) -> None:
        if self._loop is not None and self._fermee is not None:
            self._loop.call_soon_threadsafe(self._fermee.set)
        if self._thread is not None:
            self._thread.join(timeout=30)
        self.actif = False
        self._client = None


def construire_graphe_mcp(session: SessionWorkflow):
    """Graphe dont l'unique effet est un appel d'outil MCP."""
    from langgraph.graph import END, StateGraph

    def etape(etat: EtatWorkflow) -> EtatWorkflow:
        action = etat.get("action", "historique")
        if action not in _OUTILS:
            raise ValueError("Action de démonstration inconnue.")
        declare = etat.get("user_id")
        if declare is not None and declare != session.utilisateur_serveur:
            raise AutorisationRefusee("L'identité déclarée par le graphe est refusée.")
        nom, champs = _OUTILS[action]
        arguments = {cle: etat.get(cle, "") for cle in champs}
        return {**etat, "resultat": session.appeler(nom, arguments)}

    graphe = StateGraph(EtatWorkflow)
    graphe.add_node("executer", etape)
    graphe.set_entry_point("executer")
    graphe.add_edge("executer", END)
    return graphe.compile()
