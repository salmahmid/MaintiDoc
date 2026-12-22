"""Transport HTTP isolé des tickets fictifs.

Cette application n'est pas montée sur l'API publique MaintiDoc.
L'en-tête d'identité sélectionne un utilisateur de démonstration déjà
connu du serveur. Ce n'est pas une authentification publiable.
"""

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from tickets_simulation import (
    BANNIERE,
    AutorisationRefusee,
    DoublonTicket,
    JetonExpire,
    JetonInvalide,
    ServeurSimulation,
)


class DemandeBrouillon(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)


class DemandeApprobation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brouillon_id: str = Field(min_length=1, max_length=80)


class DemandeCreation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    approval_token: str = Field(min_length=1, max_length=200)


class DemandeAnnulation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)


def creer_application_demonstration(serveur: ServeurSimulation) -> FastAPI:
    """Routes de démonstration. Aucune route de pilotage."""
    application = FastAPI(title="MaintiDoc démonstration isolée", version="0")

    def utilisateur(x_utilisateur_demo: str = Header()) -> str:
        if x_utilisateur_demo not in serveur.utilisateurs:
            raise HTTPException(status_code=401, detail="Utilisateur de démonstration inconnu.")
        return x_utilisateur_demo

    def traduire(erreur: Exception) -> HTTPException:
        if isinstance(erreur, (JetonInvalide, JetonExpire, AutorisationRefusee)):
            return HTTPException(status_code=403, detail=str(erreur))
        if isinstance(erreur, DoublonTicket):
            return HTTPException(status_code=409, detail=str(erreur))
        return HTTPException(status_code=400, detail=str(erreur))

    @application.get("/demonstration/historique")
    def historique(equipment_id: str, user_id: str = Depends(utilisateur)) -> dict:
        try:
            return {
                "banniere": BANNIERE,
                "historique": serveur.get_equipment_history(equipment_id, user_id),
            }
        except (AutorisationRefusee, ValueError) as erreur:
            raise traduire(erreur) from erreur

    @application.get("/demonstration/tickets")
    def tickets(equipment_id: str, user_id: str = Depends(utilisateur)) -> dict:
        try:
            return {
                "banniere": BANNIERE,
                "tickets": serveur.get_open_tickets(equipment_id, user_id),
            }
        except (AutorisationRefusee, ValueError) as erreur:
            raise traduire(erreur) from erreur

    @application.post("/demonstration/brouillons")
    def brouillon(demande: DemandeBrouillon, user_id: str = Depends(utilisateur)) -> dict:
        try:
            return serveur.preparer_brouillon(
                demande.equipment_id, demande.title, demande.description, user_id
            )
        except (AutorisationRefusee, ValueError) as erreur:
            raise traduire(erreur) from erreur

    @application.post("/demonstration/approbations")
    def approuver(demande: DemandeApprobation, user_id: str = Depends(utilisateur)) -> dict:
        try:
            return serveur.approuver_brouillon(demande.brouillon_id, user_id)
        except (AutorisationRefusee, JetonInvalide, ValueError) as erreur:
            raise traduire(erreur) from erreur

    @application.post("/demonstration/tickets")
    def creer(demande: DemandeCreation, user_id: str = Depends(utilisateur)) -> dict:
        try:
            return serveur.create_ticket(
                demande.equipment_id,
                demande.title,
                demande.description,
                demande.approval_token,
                user_id,
            )
        except (AutorisationRefusee, JetonInvalide, JetonExpire, DoublonTicket, ValueError) as erreur:
            raise traduire(erreur) from erreur

    @application.post("/demonstration/annulations")
    def annuler(demande: DemandeAnnulation, user_id: str = Depends(utilisateur)) -> dict:
        try:
            return serveur.annuler(demande.equipment_id, demande.title, user_id)
        except (AutorisationRefusee, ValueError) as erreur:
            raise traduire(erreur) from erreur

    return application
