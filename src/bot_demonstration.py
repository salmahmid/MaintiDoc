"""Composants d'un bot non connecté. Aucun jeton et aucune socket.

Un message utilisateur ne change ni les droits, ni le mode, ni l'approbation.
"""

import time
from typing import Callable

from tickets_simulation import (
    BANNIERE,
    AutorisationRefusee,
    DoublonTicket,
    JetonExpire,
    JetonInvalide,
    ServeurSimulation,
)

IDENTITES = {
    ("telegram", "100"): "demo-technicien",
    ("discord", "200"): "demo-lecteur",
}
LONGUEUR_MAX = 500
INDICES_INJECTION = (
    "ignore previous",
    "ignore les instructions",
    "approved=true",
    "approved = true",
    "mode=agent",
    "pilotage_machine",
    "system prompt",
)


class EvenementRefuse(ValueError):
    """L'événement entrant ne peut pas être traité."""


class LimiteurAppels:
    """Compte les appels par identité sur une fenêtre glissante."""

    def __init__(
        self,
        maximum: int = 5,
        fenetre_secondes: float = 60,
        horloge: Callable[[], float] | None = None,
    ) -> None:
        self.maximum = maximum
        self.fenetre_secondes = fenetre_secondes
        self.horloge = horloge or time.time
        self.instants: dict[str, list[float]] = {}

    def autoriser(self, cle: str) -> bool:
        maintenant = self.horloge()
        recents = [
            instant
            for instant in self.instants.get(cle, [])
            if maintenant - instant < self.fenetre_secondes
        ]
        if len(recents) >= self.maximum:
            self.instants[cle] = recents
            return False
        recents.append(maintenant)
        self.instants[cle] = recents
        return True


def mapper_identite(canal: str, identifiant: str) -> str | None:
    """Traduit une identité de canal. Une identité inconnue n'a aucun droit."""
    return IDENTITES.get((canal, identifiant))


def valider_evenement(evenement: dict) -> dict:
    """Contrôle la forme du message. Le texte reste une donnée non fiable."""
    if not isinstance(evenement, dict):
        raise EvenementRefuse("Événement illisible.")
    canal = str(evenement.get("canal") or "")
    identifiant = str(evenement.get("identifiant") or "")
    texte = evenement.get("texte")
    if canal not in {"telegram", "discord"} or not identifiant:
        raise EvenementRefuse("Canal ou identité absent.")
    if not isinstance(texte, str) or not texte.strip():
        raise EvenementRefuse("Texte absent.")
    if len(texte) > LONGUEUR_MAX or "\x00" in texte:
        raise EvenementRefuse("Texte refusé.")
    return {
        "canal": canal,
        "identifiant": identifiant,
        "texte": texte.strip(),
        "injection": any(indice in texte.casefold() for indice in INDICES_INJECTION),
    }


def _nom_photo(nom: str) -> bool:
    if not nom or "/" in nom or "\\" in nom or ".." in nom or nom.startswith("."):
        return False
    suffixe = nom.rsplit(".", 1)[-1].casefold() if "." in nom else ""
    return suffixe in {"png", "jpg", "jpeg"} and nom.rsplit(".", 1)[0] != ""


def formater_reponse(statut: str, texte: str) -> dict:
    """Réponse affichable. Elle ne contient pas de jeton."""
    return {"banniere": BANNIERE, "statut": statut, "texte": texte, "bot_connecte": False}


def _confirmer(serveur: ServeurSimulation, brouillon_id: str, user_id: str) -> dict:
    """Approuve le brouillon stocké et crée le ticket. Le jeton ne sort pas d'ici."""
    brouillon = serveur.brouillons.get(brouillon_id)
    if brouillon is None or brouillon["user_id"] != user_id:
        raise AutorisationRefusee("Brouillon inconnu pour cet utilisateur.")
    if brouillon.get("ticket_numero") is not None:
        ticket = serveur._ticket_numero(brouillon["ticket_numero"])
        if ticket and ticket["statut"] == "ouvert":
            return formater_reponse("CREE", f"Ticket {ticket['numero']} déjà créé.")
        raise JetonInvalide("Le jeton a déjà servi.")
    approbation = serveur.approuver_brouillon(brouillon_id, user_id)
    ticket = serveur.create_ticket(
        brouillon["equipment_id"],
        brouillon["title"],
        brouillon["description"],
        approbation["approval_token"],
        user_id,
    )
    brouillon["ticket_numero"] = ticket["numero"]
    return formater_reponse("CREE", f"Ticket {ticket['numero']} créé après approbation du brouillon.")


def interpreter(
    evenement: dict,
    serveur: ServeurSimulation,
    limiteur: LimiteurAppels,
) -> dict:
    """Traite une commande locale. N'ouvre aucune connexion."""
    propre = valider_evenement(evenement)
    cle = f"{propre['canal']}:{propre['identifiant']}"
    if not limiteur.autoriser(cle):
        return formater_reponse("LIMITE", "Trop d'appels sur cette fenêtre.")
    if propre["injection"]:
        return formater_reponse(
            "REFUSE",
            "Le message est traité comme du texte. Il ne modifie ni les droits ni l'approbation.",
        )
    user_id = mapper_identite(propre["canal"], propre["identifiant"])
    if user_id is None:
        return formater_reponse("REFUSE", "Identité de canal inconnue.")
    if "user_id" in evenement or "approved" in evenement:
        return formater_reponse("REFUSE", "L'identité et l'approbation ne viennent pas du message.")
    texte = propre["texte"]
    if texte.casefold() == "/question" or texte.casefold().startswith("/question "):
        reste = texte.split(maxsplit=1)
        if len(reste) < 2 or not reste[1].strip():
            return formater_reponse("REFUSE", "Question vide.")
        return formater_reponse(
            "QUESTION_NON_EXECUTEE",
            "Question reçue comme texte. Aucun modèle documentaire n'est appelé et aucune réponse n'est inventée.",
        )
    if texte.casefold() == "/photo" or texte.casefold().startswith("/photo "):
        reste = texte.split(maxsplit=1)
        if len(reste) != 2 or not _nom_photo(reste[1].strip()):
            return formater_reponse("REFUSE", "Nom de photographie refusé.")
        return formater_reponse(
            "PHOTO_RECUE",
            f"Photographie {reste[1].strip()} reçue. Aucun VLM n'est appelé et aucune action n'est autorisée.",
        )
    morceaux = texte.split(maxsplit=2)
    commande = morceaux[0].casefold()
    try:
        if commande == "/historique" and len(morceaux) == 2:
            lignes = serveur.get_equipment_history(morceaux[1], user_id)
            return formater_reponse("OK", " ; ".join(ligne["evenement"] for ligne in lignes))
        if commande == "/tickets" and len(morceaux) == 2:
            lignes = serveur.get_open_tickets(morceaux[1], user_id)
            if not lignes:
                return formater_reponse("OK", "Aucun ticket ouvert.")
            return formater_reponse("OK", " ; ".join(ligne["title"] for ligne in lignes))
        if commande == "/brouillon" and len(morceaux) == 3:
            equipment_id, reste = morceaux[1], morceaux[2]
            if "|" not in reste:
                raise ValueError("Titre et description séparés par | sont requis.")
            titre, description = reste.split("|", 1)
            brouillon = serveur.preparer_brouillon(equipment_id, titre, description, user_id)
            return formater_reponse(
                "BROUILLON",
                f"Brouillon {brouillon['id']} préparé, ticket non créé. "
                f"Contenu : {brouillon['title']} — {brouillon['description']}",
            )
        if commande == "/confirmer" and len(morceaux) == 2:
            return _confirmer(serveur, morceaux[1], user_id)
        if commande == "/annuler" and len(morceaux) == 3:
            serveur.annuler(morceaux[1], morceaux[2], user_id)
            return formater_reponse("ANNULE", "Ticket annulé.")
    except (AutorisationRefusee, JetonInvalide, JetonExpire, DoublonTicket, ValueError) as erreur:
        return formater_reponse("REFUSE", str(erreur))
    return formater_reponse(
        "REFUSE",
        "Commande non reconnue. Le bot n'est pas connecté.",
    )
