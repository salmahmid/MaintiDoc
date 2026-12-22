"""API locale V1 du RAG contrôlé.

L'agent expérimental n'a pas de route. Le service existant est appelé
uniquement avec mode="rag" et sans repli.
"""

from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

MODE_RAG = "rag"
QUESTION_MAX = 4000


class DemandeQuestion(BaseModel):
    """Question adressée au RAG contrôlé."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=1,
        max_length=QUESTION_MAX,
        description="Question adressée uniquement au RAG contrôlé.",
    )
    document_id: str | None = Field(
        default=None,
        max_length=80,
        description="attention.pdf ou empreinte SHA-256. Absent : le document de référence.",
    )

    @field_validator("question")
    @classmethod
    def question_utile(cls, valeur: str) -> str:
        texte = valeur.strip()
        if not texte:
            raise ValueError("La question est vide.")
        return texte

    @field_validator("document_id")
    @classmethod
    def document_connu(cls, valeur: str | None) -> str | None:
        if valeur is None:
            return None
        if valeur == "attention.pdf":
            return valeur
        if len(valeur) == 64 and all(caractere in "0123456789abcdef" for caractere in valeur):
            return valeur
        raise ValueError("Identifiant de document refusé.")


class ReponseQuestion(BaseModel):
    """Réponse du RAG contrôlé, sans trace d'agent."""

    model_config = ConfigDict(extra="forbid")

    question: str
    mode_executed: Literal["rag"]
    answer: str
    status: str
    sources: list[Any]
    citations_verified: list[Any]
    warnings: list[str]
    elapsed_seconds: float = Field(ge=0)
    document_id: str | None = None


class EtatSante(BaseModel):
    """Disponibilité du processus d'API."""

    status: Literal["ok"]
    service: Literal["maintidoc"]
    api: Literal["v1"]
    mode: Literal["rag"]


_service = None


def fournir_service():
    """Construit le service existant au premier appel."""
    global _service
    if _service is None:
        from service_maintidoc import Service

        _service = Service()
    return _service


def creer_application() -> FastAPI:
    """Application locale. Elle n'ouvre aucune route d'agent."""
    application = FastAPI(title="MaintiDoc", version="1")

    @application.get("/health", response_model=EtatSante)
    def sante() -> EtatSante:
        return EtatSante(status="ok", service="maintidoc", api="v1", mode="rag")

    @application.post("/ask", response_model=ReponseQuestion)
    def demander(demande: DemandeQuestion, service=Depends(fournir_service)) -> ReponseQuestion:
        try:
            resultat = service.executer(
                demande.question,
                mode=MODE_RAG,
                autoriser_repli=False,
                document_id=demande.document_id,
            )
        except Exception as erreur:
            raise HTTPException(
                status_code=500,
                detail="Le RAG contrôlé n'a pas pu répondre.",
            ) from erreur
        if not isinstance(resultat, dict) or resultat.get("mode_executed") != MODE_RAG:
            raise HTTPException(
                status_code=500,
                detail="La réponse reçue n'est pas celle du RAG contrôlé.",
            )
        try:
            return ReponseQuestion(
                question=str(resultat.get("question") or demande.question),
                mode_executed="rag",
                answer=str(resultat.get("answer") or ""),
                status=str(resultat.get("status") or "ERREUR"),
                sources=list(resultat.get("sources") or []),
                citations_verified=list(resultat.get("citations_verified") or []),
                warnings=[str(element) for element in (resultat.get("warnings") or [])],
                elapsed_seconds=float(resultat.get("elapsed_seconds") or 0),
                document_id=resultat.get("document_id") or demande.document_id,
            )
        except (TypeError, ValueError) as erreur:
            raise HTTPException(
                status_code=500,
                detail="La réponse du RAG contrôlé est incomplète.",
            ) from erreur

    return application


application = creer_application()
