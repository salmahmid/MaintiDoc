"""Workflow fictif de tickets. Aucun équipement réel n'est contacté.

Les identifiants doivent commencer par EQ-DEMO- et appartenir au registre
de démonstration. Le jeton est émis par ce serveur, lié à l'utilisateur
et au texte exact, à usage unique. Le contrôle n'est pas délégué à un
indicateur envoyé par le client.
"""

import hashlib
import secrets
import time
from typing import Callable, TypedDict

BANNIERE = "FICTIF — aucun équipement réel, aucun ticket industriel."
DUREE_JETON_SECONDES = 900


class AutorisationRefusee(PermissionError):
    """L'utilisateur ou l'équipement n'est pas admis."""


class JetonInvalide(ValueError):
    """Le jeton ne correspond pas au contenu exact ou a déjà servi."""


class JetonExpire(ValueError):
    """Le jeton d'approbation a dépassé sa durée."""


class DoublonTicket(ValueError):
    """Un ticket ouvert porte déjà le même titre pour cet équipement."""


class EtatWorkflow(TypedDict, total=False):
    equipment_id: str
    user_id: str
    action: str
    title: str
    description: str
    approval_token: str
    brouillon_id: str
    resultat: dict


def jeton_approbation(user_id: str, equipment_id: str, title: str, description: str) -> str:
    """Empreinte du demandeur et du contenu. Elle ne suffit pas à créer un ticket."""
    contenu = "|".join([user_id, equipment_id, title, description])
    return hashlib.sha256(contenu.encode("utf-8")).hexdigest()


class ServeurSimulation:
    """Données de démonstration, visibles comme fictives."""

    def __init__(
        self,
        horloge: Callable[[], float] | None = None,
        duree_jeton: int | None = None,
    ) -> None:
        self.horloge = horloge or time.time
        self.duree_jeton = DUREE_JETON_SECONDES if duree_jeton is None else duree_jeton
        self.utilisateurs = {
            "demo-technicien": "creer",
            "demo-collegue": "creer",
            "demo-lecteur": "lire",
        }
        self.equipements = {
            "EQ-DEMO-POMPE": [
                {"banniere": BANNIERE, "evenement": "contrôle fictif", "date": "2024-01-01"}
            ],
            "EQ-DEMO-VENTILATEUR": [
                {"banniere": BANNIERE, "evenement": "contrôle fictif", "date": "2024-01-02"}
            ],
        }
        self.historique = self.equipements
        self.tickets: list[dict] = []
        self.brouillons: dict[str, dict] = {}
        self.jetons: dict[str, dict] = {}
        self.journal: list[dict] = []
        self.jetons_consommes: set[str] = set()

    def get_equipment_history(self, equipment_id: str, user_id: str) -> list[dict]:
        self._autoriser(user_id, "lire")
        self._equipement_fictif(equipment_id)
        evenements = list(self.historique.get(equipment_id, []))
        self._noter(user_id, "historique", equipment_id)
        return evenements

    def get_open_tickets(self, equipment_id: str, user_id: str) -> list[dict]:
        self._autoriser(user_id, "lire")
        self._equipement_fictif(equipment_id)
        ouverts = [
            dict(ticket)
            for ticket in self.tickets
            if ticket["equipment_id"] == equipment_id and ticket["statut"] == "ouvert"
        ]
        self._noter(user_id, "tickets_ouverts", equipment_id)
        return ouverts

    def preparer_brouillon(
        self,
        equipment_id: str,
        title: str,
        description: str,
        user_id: str,
    ) -> dict:
        """Enregistre un brouillon. Aucun ticket n'est ajouté."""
        self._autoriser(user_id, "creer")
        self._equipement_fictif(equipment_id)
        titre = title.strip()
        texte = description.strip()
        if not titre or not texte:
            raise ValueError("Le titre et la description sont obligatoires.")
        identifiant = secrets.token_hex(16)
        brouillon = {
            "banniere": BANNIERE,
            "id": identifiant,
            "equipment_id": equipment_id,
            "title": titre,
            "description": texte,
            "user_id": user_id,
            "statut": "brouillon",
        }
        self.brouillons[identifiant] = brouillon
        self._noter(user_id, "brouillon", equipment_id)
        return dict(brouillon)

    def approuver_brouillon(self, brouillon_id: str, user_id: str) -> dict:
        """Émet un jeton serveur lié au brouillon exact. Ne crée pas le ticket."""
        self._autoriser(user_id, "creer")
        brouillon = self.brouillons.get(brouillon_id)
        if brouillon is None or brouillon["user_id"] != user_id:
            raise AutorisationRefusee("Brouillon inconnu pour cet utilisateur.")
        if brouillon["statut"] != "brouillon":
            raise JetonInvalide("Ce brouillon n'est plus approuvable.")
        jeton = secrets.token_hex(32)
        self.jetons[jeton] = {
            "user_id": user_id,
            "equipment_id": brouillon["equipment_id"],
            "title": brouillon["title"],
            "description": brouillon["description"],
            "empreinte": jeton_approbation(
                user_id,
                brouillon["equipment_id"],
                brouillon["title"],
                brouillon["description"],
            ),
            "expire": self.horloge() + self.duree_jeton,
            "ticket_numero": None,
        }
        brouillon["statut"] = "approuve"
        self._noter(user_id, "approbation", brouillon["equipment_id"])
        return {
            "banniere": BANNIERE,
            "brouillon_id": brouillon_id,
            "approval_token": jeton,
            "expire": self.jetons[jeton]["expire"],
        }

    def create_ticket(
        self,
        equipment_id: str,
        title: str,
        description: str,
        approval_token: str,
        user_id: str,
    ) -> dict:
        self._autoriser(user_id, "creer")
        self._equipement_fictif(equipment_id)
        fiche = self.jetons.get(approval_token)
        if fiche is None:
            self._noter(user_id, "creation_refusee", equipment_id)
            raise JetonInvalide("Le jeton n'a pas été émis par le serveur.")
        if (
            fiche["user_id"] != user_id
            or fiche["equipment_id"] != equipment_id
            or fiche["title"] != title
            or fiche["description"] != description
        ):
            self._noter(user_id, "creation_refusee", equipment_id)
            raise JetonInvalide("Le jeton ne correspond pas à l'utilisateur et au contenu.")
        if fiche["ticket_numero"] is not None:
            ticket = self._ticket_numero(fiche["ticket_numero"])
            if ticket and ticket["statut"] == "ouvert":
                self._noter(user_id, "creation_idempotente", equipment_id)
                return dict(ticket)
            self._noter(user_id, "creation_refusee", equipment_id)
            raise JetonInvalide("Le jeton a déjà servi.")
        if self.horloge() > fiche["expire"]:
            self._noter(user_id, "creation_refusee", equipment_id)
            raise JetonExpire("Le jeton d'approbation a expiré.")
        if any(
            ticket["equipment_id"] == equipment_id
            and ticket["title"] == title
            and ticket["statut"] == "ouvert"
            for ticket in self.tickets
        ):
            self._noter(user_id, "doublon", equipment_id)
            raise DoublonTicket("Un ticket ouvert existe déjà avec ce titre.")
        ticket = {
            "banniere": BANNIERE,
            "equipment_id": equipment_id,
            "title": title,
            "description": description,
            "user_id": user_id,
            "statut": "ouvert",
            "numero": len(self.tickets) + 1,
        }
        self.tickets.append(ticket)
        fiche["ticket_numero"] = ticket["numero"]
        self.jetons_consommes.add(approval_token)
        self._noter(user_id, "creation", equipment_id)
        return dict(ticket)

    def annuler(self, equipment_id: str, title: str, user_id: str) -> dict:
        self._autoriser(user_id, "creer")
        self._equipement_fictif(equipment_id)
        for ticket in self.tickets:
            if (
                ticket["equipment_id"] == equipment_id
                and ticket["title"] == title
                and ticket["statut"] == "ouvert"
            ):
                ticket["statut"] = "annule"
                self._noter(user_id, "annulation", equipment_id)
                return dict(ticket)
        raise ValueError("Aucun ticket ouvert à annuler.")

    def _ticket_numero(self, numero: int) -> dict | None:
        for ticket in self.tickets:
            if ticket["numero"] == numero:
                return ticket
        return None

    def _autoriser(self, user_id: str, droit: str) -> None:
        role = self.utilisateurs.get(user_id)
        if role is None:
            raise AutorisationRefusee("Utilisateur inconnu dans la démonstration.")
        if droit == "creer" and role != "creer":
            raise AutorisationRefusee("Cet utilisateur ne peut pas créer de ticket.")
        if droit == "lire" and role not in {"lire", "creer"}:
            raise AutorisationRefusee("Cet utilisateur ne peut pas consulter.")

    def _equipement_fictif(self, equipment_id: str) -> None:
        if not equipment_id.startswith("EQ-DEMO-"):
            raise AutorisationRefusee("Seuls les identifiants EQ-DEMO- sont acceptés.")
        if equipment_id not in self.equipements:
            raise AutorisationRefusee("Équipement inconnu dans la démonstration.")

    def _noter(self, user_id: str, action: str, equipment_id: str) -> None:
        self.journal.append(
            {"user_id": user_id, "action": action, "equipment_id": equipment_id, "banniere": BANNIERE}
        )


def construire_graphe(serveur: ServeurSimulation):
    """Graphe local de test. Le branchement MCP est workflow_mcp_langgraph."""
    from langgraph.graph import END, StateGraph

    def etape(etat: EtatWorkflow) -> EtatWorkflow:
        action = etat.get("action", "historique")
        if action == "historique":
            resultat = {
                "historique": serveur.get_equipment_history(etat["equipment_id"], etat["user_id"])
            }
        elif action == "tickets":
            resultat = {"tickets": serveur.get_open_tickets(etat["equipment_id"], etat["user_id"])}
        elif action == "brouillon":
            resultat = {
                "brouillon": serveur.preparer_brouillon(
                    etat["equipment_id"],
                    etat.get("title", ""),
                    etat.get("description", ""),
                    etat["user_id"],
                )
            }
        elif action == "approuver":
            resultat = {
                "approbation": serveur.approuver_brouillon(etat.get("brouillon_id", ""), etat["user_id"])
            }
        elif action == "creer":
            resultat = {
                "ticket": serveur.create_ticket(
                    etat["equipment_id"],
                    etat.get("title", ""),
                    etat.get("description", ""),
                    etat.get("approval_token", ""),
                    etat["user_id"],
                )
            }
        elif action == "annuler":
            resultat = {
                "ticket": serveur.annuler(
                    etat["equipment_id"],
                    etat.get("title", ""),
                    etat["user_id"],
                )
            }
        else:
            raise ValueError("Action de démonstration inconnue.")
        return {**etat, "resultat": resultat}

    graphe = StateGraph(EtatWorkflow)
    graphe.add_node("executer", etape)
    graphe.set_entry_point("executer")
    graphe.add_edge("executer", END)
    return graphe.compile()
