"""Outils LangChain branchés sur la recherche et les lectures déjà validées."""

import json
import os

from langchain.tools import tool

from filtrer_tables_non_validees import filtrer_texte
from lire_tableaux import chercher_cellules
from reglages import charger_environnement, creer_magasin, creer_magasin_tableaux, creer_modele
from relations_figures import relations_pour_question, relations_validees
from reponse_structuree import filtrer_figures, question_de_schema
from retrieve_figures import (
    descriptions_validees,
    figures_mentionnees,
    legende_exacte,
    legendes_candidates,
)
from retrieve_multimodal import (
    NOMBRE_TABLEAUX,
    NOMBRE_TEXTES,
    CANDIDATS_TABLEAUX,
    filtrer_tableaux,
    sources_classees,
    vecteur_question,
)

_MODELE = None
LIMITE_EXTRAIT = 400


def modele_e5():
    """Charge E5 une seule fois pour les recherches de l'agent."""
    global _MODELE
    if _MODELE is None:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        charger_environnement()
        _MODELE = creer_modele()
    return _MODELE


def emballer(statut: str, contenu, references: list, incertitudes: list[str], fait_valide: bool) -> str:
    """Sérialise un résultat d'outil. Un passage retrouvé n'est pas un fait validé."""
    return json.dumps(
        {
            "statut": statut,
            "fait_valide": fait_valide,
            "contenu": contenu,
            "references": references,
            "incertitudes": incertitudes,
        },
        ensure_ascii=False,
    )


def passage_court(source: dict) -> dict:
    """Garde l'identifiant, la page et un extrait borné."""
    return {
        "identifiant": source.get("identifiant"),
        "document": source.get("document"),
        "page": source.get("page"),
        "score": source.get("score"),
        "table_id": source.get("table_id"),
        "table_number": source.get("table_number"),
        "row_id": source.get("row_id"),
        "figure_id": source.get("figure_id"),
        "partie": source.get("partie"),
        "extrait": (source.get("texte") or "")[:LIMITE_EXTRAIT],
    }


def lecture_courte(lecture: dict) -> dict:
    """Recopie une cellule sans le tableau complet."""
    return {
        "valeur": lecture.get("valeur"),
        "imprimee": lecture.get("imprimee"),
        "heritee": lecture.get("heritee"),
        "regle": lecture.get("regle"),
        "reference": lecture.get("reference"),
    }


def relation_courte(relation: dict) -> dict:
    """Recopie une relation validée, sans reformuler ses bouts."""
    return {
        "source": relation.get("source"),
        "destination": relation.get("destination"),
        "type": relation.get("type"),
        "figure_id": relation.get("figure_id"),
        "page": relation.get("page"),
        "document": relation.get("document"),
        "provenance": relation.get("provenance"),
        "statut": relation.get("statut"),
        "destination_determinee": relation.get("destination_determinee"),
        "extrait": relation.get("extrait"),
    }


@tool
def search_document_text(question: str) -> str:
    """Search PDF prose only if both lookups found nothing. The score does not validate a fact."""
    vecteur = vecteur_question(modele_e5(), question)
    sources = sources_classees("texte", creer_magasin(), vecteur, NOMBRE_TEXTES)
    passages = []
    incertitudes = ["similarité E5 : le passage est une piste, pas un fait validé"]
    for source in sources:
        filtre, notes = filtrer_texte(source.get("texte") or "")
        incertitudes.extend(notes)
        if not filtre.strip():
            incertitudes.append(
                f"passage {source.get('identifiant')} retiré : il ne restait qu'une grille non validée"
            )
            continue
        source = dict(source)
        source["texte"] = filtre
        passages.append(passage_court(source))
    if not passages:
        return emballer("aucune", [], [], incertitudes, False)
    return emballer("retrouve", passages, passages, incertitudes, False)


@tool
def search_validated_tables(question: str) -> str:
    """Search validated table rows only if the cell lookup found nothing. Table 2 is excluded."""
    vecteur = vecteur_question(modele_e5(), question)
    bruts, refuses = filtrer_tableaux(
        sources_classees("tableau", creer_magasin_tableaux(), vecteur, CANDIDATS_TABLEAUX)
    )
    passages = []
    for source in bruts[:NOMBRE_TABLEAUX]:
        court = passage_court(source)
        court["extrait"] = (source.get("texte") or "")[:1200]
        passages.append(court)
    incertitudes = ["similarité E5 : la ligne retrouvée n'est pas une lecture de cellule"]
    if refuses:
        incertitudes.append(
            "tableaux non validés écartés : "
            + ", ".join(source.get("table_id") or source.get("identifiant") or "?" for source in refuses)
        )
    if not passages:
        return emballer("aucune", [], [], incertitudes, False)
    return emballer("retrouve", passages, passages, incertitudes, False)


@tool
def lookup_table_value(question: str) -> str:
    """Read one validated table cell for a value or a complexity."""
    lecture = chercher_cellules(question)
    if lecture["statut"] == "unique":
        cellule = lecture_courte(lecture["lecture"])
        incertitudes = []
        if cellule["heritee"]:
            incertitudes.append("valeur héritée de la ligne base, absente de la cellule imprimée")
        if cellule["valeur"] is None:
            incertitudes.append("cellule vide, elle ne vaut pas zéro")
        return emballer("unique", cellule, [cellule["reference"]], incertitudes, cellule["valeur"] is not None)
    if lecture["statut"] == "ambigu":
        cellules = [lecture_courte(item) for item in lecture["lectures"]]
        return emballer(
            "ambigu",
            cellules,
            [item["reference"] for item in cellules],
            ["plusieurs cellules correspondent, aucune n'est choisie"],
            False,
        )
    return emballer(
        "aucune",
        [],
        [],
        ["ligne ou colonne non identifiée dans les tableaux validés"],
        False,
    )


@tool
def search_technical_figures(question: str) -> str:
    """Search figure captions only if the relation lookup found nothing."""
    nommees = figures_mentionnees(question)
    if nommees:
        contenu = []
        for figure_id in nommees:
            legende = legende_exacte(figure_id)
            if legende is None:
                continue
            descriptions = []
            for noeud in descriptions_validees(figure_id):
                descriptions.append(
                    {
                        "identifiant": noeud.node_id,
                        "passage_id": noeud.metadata.get("passage_id"),
                        "partie": noeud.metadata.get("description_part"),
                        "page": str(noeud.metadata.get("page_label", legende["page"])),
                        "extrait": (noeud.text or "")[:LIMITE_EXTRAIT],
                    }
                )
            contenu.append(
                {
                    "figure_id": figure_id,
                    "document": legende["document"],
                    "page": legende["page"],
                    "identifiant_legende": legende["identifiant_legende"],
                    "legende": (legende["texte_legende"] or "")[:LIMITE_EXTRAIT],
                    "descriptions": descriptions,
                }
            )
        if not contenu:
            return emballer("aucune", [], [], ["figure nommée absente des descriptions validées"], False)
        return emballer(
            "figure_nommee",
            contenu,
            contenu,
            ["les connexions se lisent avec lookup_figure_relations, pas dans ce résumé"],
            False,
        )
    vecteur = vecteur_question(modele_e5(), question)
    candidats = legendes_candidates(vecteur)[:1]
    if not candidats:
        return emballer("aucune", [], [], ["aucune légende"], False)
    candidat = candidats[0]
    return emballer(
        "candidat",
        [
            {
                "figure_id": candidat["figure_id"],
                "page": candidat["page"],
                "score": candidat.get("score_legende"),
                "legende": (candidat.get("texte_legende") or "")[:LIMITE_EXTRAIT],
            }
        ],
        [candidat["figure_id"]],
        ["figure non nommée : légende la plus proche, sélection non validée"],
        False,
    )


@tool
def lookup_figure_relations(question: str) -> str:
    """Read validated figure connections and arrows."""
    figures = figures_mentionnees(question)
    relations = relations_pour_question(question, figures or None)
    incertitudes = []
    if not relations and len(figures) == 1 and question_de_schema(question):
        relations = [
            relation for relation in relations_validees() if relation["figure_id"] == figures[0]
        ]
        incertitudes.append("toutes les relations validées de la figure nommée")
    if not relations:
        return emballer(
            "aucune",
            [],
            [],
            ["aucune relation validée ne correspond à la question"],
            False,
        )
    relations, plusieurs = filtrer_figures(question, relations)
    if plusieurs and not figures:
        incertitudes.append("plusieurs figures correspondent, aucune n'est choisie")
    copies = [relation_courte(relation) for relation in relations]
    return emballer(
        "ambigu" if plusieurs and not figures else "relations",
        copies,
        [
            {
                "figure_id": copie["figure_id"],
                "page": copie["page"],
                "document": copie["document"],
                "provenance": copie["provenance"],
                "statut": copie["statut"],
            }
            for copie in copies
        ],
        incertitudes,
        not (plusieurs and not figures),
    )


OUTILS = [
    lookup_table_value,
    lookup_figure_relations,
    search_validated_tables,
    search_technical_figures,
    search_document_text,
]
