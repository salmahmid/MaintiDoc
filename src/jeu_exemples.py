"""Format des exemples vérifiés pour un futur entraînement.

Aucun exemple n'est fabriqué ici. Le jeu n'est pas prêt tant qu'il n'atteint
pas 800 exemples vérifiés, séparés par document.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EFFECTIF_MINIMUM = 800
Jeux = Literal["train", "validation", "test"]


class ExempleVerifie(BaseModel):
    """Un exemple n'est accepté que s'il nomme son vérificateur."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    passage_id: str = Field(min_length=1)
    passage: str = Field(min_length=1)
    pertinence: int = Field(ge=0, le=2)
    provenance: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    jeu: Jeux
    verifie_par: str = Field(min_length=1)

    @field_validator("question", "passage_id", "passage", "provenance", "document_id", "verifie_par")
    @classmethod
    def texte_utile(cls, valeur: str) -> str:
        texte = valeur.strip()
        if not texte:
            raise ValueError("Champ obligatoire vide.")
        return texte


def controler_jeu(exemples: list[ExempleVerifie]) -> dict:
    """Signale les fuites entre jeux et refuse un effectif insuffisant."""
    jeux_par_document: dict[str, set[str]] = {}
    for exemple in exemples:
        jeux_par_document.setdefault(exemple.document_id, set()).add(exemple.jeu)
    fuites = sorted(
        document
        for document, jeux in jeux_par_document.items()
        if len(jeux) > 1
    )
    return {
        "effectif": len(exemples),
        "effectif_minimum": EFFECTIF_MINIMUM,
        "fuites_documents": fuites,
        "pret_entrainement": len(exemples) >= EFFECTIF_MINIMUM and not fuites,
    }
