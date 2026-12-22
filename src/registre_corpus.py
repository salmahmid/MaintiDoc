"""Registre du corpus de maintenance. Aucune fiche n'est inventée ici.

Un document n'est indexable que si l'autorisation, la licence, la source,
le niveau d'accès et l'empreinte sont présents et cohérents.
"""

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Autorisation = Literal["en_attente", "autorise_indexation", "refuse", "expire"]
Famille = Literal["pompes_centrifuges", "ventilateurs_industriels"]


class FicheCorpus(BaseModel):
    """Métadonnées exigées avant toute indexation de maintenance."""

    model_config = ConfigDict(extra="forbid")

    identifiant: str = Field(pattern=r"^[0-9a-f]{64}$")
    famille: Famille
    fabricant: str = Field(min_length=1)
    modele: str = Field(min_length=1)
    version: str = Field(min_length=1)
    source: str = Field(min_length=1)
    licence: str = Field(min_length=1)
    date_document: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    langue: str = Field(min_length=2, max_length=12)
    pages: int = Field(ge=1)
    niveau_acces: str = Field(min_length=1)
    autorisation_utilisation: Autorisation
    empreinte_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator(
        "fabricant",
        "modele",
        "version",
        "source",
        "licence",
        "langue",
        "niveau_acces",
    )
    @classmethod
    def texte_utile(cls, valeur: str) -> str:
        texte = valeur.strip()
        if not texte:
            raise ValueError("Champ obligatoire vide.")
        return texte


def empreinte_fichier(chemin: Path) -> str:
    """SHA-256 des octets, sans interpréter le document."""
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


class RattachementPhoto(BaseModel):
    """Lien entre une photo et des documents. La description n'est pas indexée."""

    model_config = ConfigDict(extra="forbid")

    empreinte_photo: str = Field(pattern=r"^[0-9a-f]{64}$")
    equipement_id: str = Field(min_length=1)
    documents: list[str] = Field(min_length=1)
    autorisation_photo: Literal["en_attente", "autorisee", "refusee"]
    validation_analyse: Literal["PENDING_HUMAN_VALIDATION"] = "PENDING_HUMAN_VALIDATION"

    @field_validator("equipement_id")
    @classmethod
    def equipement_utile(cls, valeur: str) -> str:
        texte = valeur.strip()
        if not texte:
            raise ValueError("Champ obligatoire vide.")
        return texte

    @field_validator("documents")
    @classmethod
    def empreintes_documents(cls, valeur: list[str]) -> list[str]:
        for empreinte in valeur:
            if len(empreinte) != 64 or any(caractere not in "0123456789abcdef" for caractere in empreinte):
                raise ValueError("Empreinte de document invalide.")
        return valeur

    @field_validator("validation_analyse", mode="before")
    @classmethod
    def forcer_validation(cls, valeur: str) -> str:
        return "PENDING_HUMAN_VALIDATION"


def decider_indexation(fiche: FicheCorpus, empreinte_observee: str | None = None) -> dict:
    """Refuse l'indexation tant qu'une condition de droit ou d'intégrité manque."""
    motifs: list[str] = []
    if fiche.autorisation_utilisation != "autorise_indexation":
        motifs.append("autorisation absente ou retirée")
    if fiche.identifiant != fiche.empreinte_sha256:
        motifs.append("l'identifiant diffère de l'empreinte déclarée")
    if empreinte_observee is not None and empreinte_observee != fiche.empreinte_sha256:
        motifs.append("l'empreinte du fichier diffère de la fiche")
    return {
        "indexer": not motifs,
        "motifs": motifs,
        "collection": "corpus_maintenance" if not motifs else None,
    }


def controler_lot(fiches: list[FicheCorpus]) -> dict:
    """Repère les doublons d'empreinte et les versions répétées. N'indexe rien."""
    vues: dict[str, FicheCorpus] = {}
    doublons: list[str] = []
    for fiche in fiches:
        if fiche.empreinte_sha256 in vues:
            doublons.append(fiche.empreinte_sha256)
        else:
            vues[fiche.empreinte_sha256] = fiche
    versions: dict[tuple, str] = {}
    conflits: list[str] = []
    for fiche in vues.values():
        cle = (
            fiche.famille,
            fiche.fabricant.casefold(),
            fiche.modele.casefold(),
            fiche.langue.casefold(),
            fiche.version.casefold(),
        )
        if cle in versions:
            conflits.append(fiche.empreinte_sha256)
        else:
            versions[cle] = fiche.empreinte_sha256
    indexables = [fiche for fiche in vues.values() if decider_indexation(fiche)["indexer"]]
    familles = {fiche.famille for fiche in indexables}
    return {
        "effectif": len(fiches),
        "indexables": len(indexables),
        "doublons_empreinte": doublons,
        "conflits_version": conflits,
        "langues": sorted({fiche.langue for fiche in fiches}),
        "pret_corpus": (
            30 <= len(indexables) <= 50
            and not doublons
            and not conflits
            and familles == {"pompes_centrifuges", "ventilateurs_industriels"}
        ),
    }


def rattacher_photo(photo: RattachementPhoto, fiches: list[FicheCorpus]) -> dict:
    """Accepte le lien seulement si la photo et les documents sont autorisés."""
    motifs: list[str] = []
    if photo.autorisation_photo != "autorisee":
        motifs.append("photo non autorisée")
    autorises = {
        fiche.empreinte_sha256
        for fiche in fiches
        if decider_indexation(fiche)["indexer"]
    }
    manquants = [empreinte for empreinte in photo.documents if empreinte not in autorises]
    if manquants:
        motifs.append("document lié non autorisé")
    return {
        "accepter": not motifs,
        "indexer_description": False,
        "validation_analyse": photo.validation_analyse,
        "motifs": motifs,
    }


class RattachementEquipement(BaseModel):
    """Lien fictif entre un équipement de démonstration et des empreintes."""

    model_config = ConfigDict(extra="forbid")

    equipement_id: str = Field(min_length=1)
    documents: list[str] = Field(min_length=1)

    @field_validator("equipement_id")
    @classmethod
    def identifiant_demonstration(cls, valeur: str) -> str:
        texte = valeur.strip()
        if not texte.startswith("EQ-DEMO-"):
            raise ValueError("Seuls les identifiants EQ-DEMO- sont acceptés.")
        return texte

    @field_validator("documents")
    @classmethod
    def empreintes_documents(cls, valeur: list[str]) -> list[str]:
        for empreinte in valeur:
            if len(empreinte) != 64 or any(caractere not in "0123456789abcdef" for caractere in empreinte):
                raise ValueError("Empreinte de document invalide.")
        return valeur


def rattacher_equipement(lien: RattachementEquipement, fiches: list[FicheCorpus]) -> dict:
    """Accepte le lien documentaire. Cette fonction n'écrit aucun vecteur."""
    autorises = {
        fiche.empreinte_sha256
        for fiche in fiches
        if decider_indexation(fiche)["indexer"]
    }
    manquants = [empreinte for empreinte in lien.documents if empreinte not in autorises]
    return {
        "accepter": not manquants,
        "indexer": False,
        "equipement_id": lien.equipement_id,
        "documents_acceptes": [empreinte for empreinte in lien.documents if empreinte in autorises],
        "motifs": ["document lié non autorisé"] if manquants else [],
    }
