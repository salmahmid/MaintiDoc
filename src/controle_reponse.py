"""Contrôle une réponse d'agent contre les cellules et les relations validées."""

import re

from filtrer_tables_non_validees import question_vise_table_non_validee
from lire_tableaux import chercher_cellules
from relations_figures import relations_pour_question, relations_validees
from retrieve_figures import figures_mentionnees
from reponse_structuree import filtrer_figures, question_de_schema
from verifier_relations import evaluer_reponse, identifiant_relation

MESSAGE_OUTIL = "Échec de l'agent : aucun outil n'a été appelé. Aucun fait n'est établi."
MESSAGE_VIDE = "Échec de l'agent : génération vide. Aucun fait n'est établi."
MESSAGE_LIMITE = "Échec de l'agent : limite d'appels atteinte. Aucun fait n'est établi."
MESSAGE_INSUFFISANT = (
    "Preuve insuffisante : la réponse de l'agent n'est pas confirmée "
    "par une cellule ou une relation validée."
)
MESSAGE_BLOQUE = "Réponse bloquée : elle contredit une preuve validée ou retient une valeur non établie."
MESSAGE_TABLE = (
    "Ce tableau n'est pas validé. Ses valeurs ne sont pas des faits vérifiés."
)


def meme_formule(valeur: str, reponse: str) -> bool:
    """Reconnaît une formule recopiée malgré les espaces et le LaTeX."""
    def norm(texte: str) -> str:
        return (
            texte.replace("\\cdot", "·")
            .replace("\\", "")
            .replace("$", "")
            .replace(" ", "")
            .replace("{", "")
            .replace("}", "")
        )
    return bool(valeur) and norm(str(valeur)) in norm(reponse)


def nombres(texte: str) -> list[str]:
    """Nombres d'un texte."""
    return re.findall(r"\d+(?:[.,]\d+)?", texte or "")


def valeur_presente(valeur, reponse: str) -> bool:
    """Vérifie qu'une valeur validée est recopiée."""
    if valeur is None:
        return False
    return str(valeur) in reponse or meme_formule(str(valeur), reponse)


def mesure_etrangere(nombre: str) -> bool:
    """Repère un nombre qui ressemble à une mesure, pas à un numéro de liste."""
    return "." in nombre or "," in nombre or len(nombre) >= 3


def relations_de_question(question: str) -> tuple[list[dict], bool]:
    """Relit les relations validées qui correspondent à la question."""
    figures = figures_mentionnees(question)
    relations = relations_pour_question(question, figures or None)
    plusieurs = False
    if not relations and len(figures) == 1 and question_de_schema(question):
        relations = [
            relation for relation in relations_validees() if relation["figure_id"] == figures[0]
        ]
    elif relations:
        relations, plusieurs = filtrer_figures(question, relations)
    return relations, plusieurs and not figures


def references_cellule(lecture: dict) -> dict:
    """Référence d'une cellule, sans le tableau entier."""
    return lecture.get("reference") or {}


def nombres_autorises(question: str, lectures: list[dict], relations: list[dict]) -> set[str]:
    """Nombres présents dans la question ou dans une preuve validée."""
    autorises = set(nombres(question))
    for lecture in lectures:
        autorises.update(nombres(str(lecture.get("valeur") or "")))
        reference = references_cellule(lecture)
        autorises.add(str(reference.get("page") or ""))
        autorises.add(str(reference.get("table_number") or ""))
        autorises.add(str(reference.get("row_index") or ""))
    for relation in relations:
        autorises.update(nombres(relation.get("extrait") or ""))
        autorises.add(str(relation.get("page") or ""))
    autorises.discard("")
    return autorises


def citation_cellule(lecture: dict, statut: str) -> dict:
    """Citation d'une cellule contrôlée."""
    return {
        "statut": statut,
        "detail": f"valeur {lecture.get('valeur')}",
        "reference": references_cellule(lecture),
    }


def citation_relation(relation: dict, statut: str, nature: str) -> dict:
    """Citation d'une relation contrôlée, avec son identifiant stable."""
    identifiant = identifiant_relation(relation)
    if nature == "preuve_validee":
        detail = f"preuve validée : {relation.get('extrait')}"
    elif nature == "reformulation_verifiee":
        detail = (
            "reformulation vérifiée : "
            f"{relation.get('source')} → {relation.get('destination')} ({relation.get('type')})"
        )
    elif nature == "contradiction_detectee":
        detail = (
            "contradiction détectée : "
            f"{relation.get('source')} → {relation.get('destination')}"
        )
    else:
        detail = relation.get("extrait") or f"{relation.get('source')} → {relation.get('destination')}"
    return {
        "statut": statut,
        "nature": nature,
        "identifiant": identifiant,
        "detail": detail,
        "reference": {
            "figure_id": relation.get("figure_id"),
            "page": relation.get("page"),
            "document": relation.get("document"),
            "relation_id": identifiant,
            "extrait": relation.get("extrait"),
            "provenance": relation.get("provenance"),
            "statut_validation": relation.get("statut"),
            "type": relation.get("type"),
            "source": relation.get("source"),
            "destination": relation.get("destination"),
        },
    }


def resultat(status: str, answer: str, reponse_brute: str, warnings: list[str], citations: list, sources: list) -> dict:
    """Assemble la décision du contrôleur."""
    return {
        "status": status,
        "answer": answer,
        "reponse_brute": reponse_brute,
        "warnings": warnings,
        "citations_verified": citations,
        "sources": sources,
    }


def controler(question: str, reponse_brute: str, appels: list[dict], erreur: str | None = None) -> dict:
    """N'accepte comme vérifié que ce qui correspond à une preuve validée."""
    brute = (reponse_brute or "").strip()
    if erreur:
        return resultat("ERREUR", f"Erreur de l'agent : {erreur}", brute, ["ERREUR_EXECUTION"], [], [])
    if "Model call limits exceeded" in brute:
        return resultat("ERREUR", MESSAGE_LIMITE, brute, ["ECHEC_LIMITE"], [], [])
    if not brute:
        return resultat("ERREUR", MESSAGE_VIDE, brute, ["ECHEC_GENERATION"], [], [])
    if not appels:
        return resultat("ERREUR", MESSAGE_OUTIL, brute, ["ECHEC_OUTIL"], [], [])
    table = question_vise_table_non_validee(question)
    if table:
        return resultat(
            "INSUFFICIENT_EVIDENCE",
            f"{table['id']} est {table['statut']}. {MESSAGE_TABLE}",
            brute,
            [f"TABLE_NON_VALIDEE:{table['id']}"],
            [],
            [{"table_id": table["id"], "statut_validation": table["statut"]}],
        )
    cellules = chercher_cellules(question)
    relations, plusieurs_figures = relations_de_question(question)
    lectures = []
    if cellules["statut"] == "unique":
        lectures = [cellules["lecture"]]
    elif cellules["statut"] == "ambigu":
        lectures = cellules["lectures"]
    autorises = nombres_autorises(question, lectures, relations)
    etrangers = [nombre for nombre in nombres(brute) if nombre not in autorises and mesure_etrangere(nombre)]
    if cellules["statut"] == "unique" and etrangers and not valeur_presente(lectures[0].get("valeur"), brute):
        return resultat(
            "BLOQUEE",
            MESSAGE_BLOQUE,
            brute,
            [f"nombre non établi : {', '.join(etrangers)}"],
            [],
            [references_cellule(lectures[0])],
        )
    if cellules["statut"] == "ambigu":
        presentes = [lecture for lecture in lectures if valeur_presente(lecture.get("valeur"), brute)]
        if etrangers or (len(presentes) == 1 and len(lectures) > 1):
            return resultat(
                "BLOQUEE",
                MESSAGE_BLOQUE,
                brute,
                ["une valeur a été retenue alors que plusieurs cellules correspondent"],
                [],
                [references_cellule(lecture) for lecture in lectures],
            )
        if len(presentes) > 1:
            return resultat(
                "AMBIGUITE",
                brute,
                brute,
                ["plusieurs cellules correspondent, aucune n'est un fait unique"],
                [citation_cellule(lecture, "ambiguite") for lecture in presentes],
                [references_cellule(lecture) for lecture in lectures],
            )
        return resultat(
            "AMBIGUITE",
            "Plusieurs cellules validées correspondent. Aucune n'est choisie.",
            brute,
            ["ambiguïté non tranchée"],
            [],
            [references_cellule(lecture) for lecture in lectures],
        )
    if plusieurs_figures:
        return resultat(
            "AMBIGUITE",
            "Plusieurs figures validées correspondent. Aucune n'est choisie.",
            brute,
            ["ambiguïté de figure"],
            [],
            [{"figure_id": relation.get("figure_id"), "page": relation.get("page")} for relation in relations],
        )
    evaluation = evaluer_reponse(question, brute, relations, appels)
    cellule_ok = bool(lectures) and valeur_presente(lectures[0].get("valeur"), brute) and not etrangers
    if evaluation.contradictions:
        return resultat(
            "BLOQUEE",
            MESSAGE_BLOQUE,
            brute,
            evaluation.contradictions,
            [],
            [],
        )
    if etrangers and not cellule_ok:
        return resultat(
            "BLOQUEE",
            MESSAGE_BLOQUE,
            brute,
            [f"nombre non établi : {', '.join(etrangers)}"],
            [],
            [],
        )
    citations = []
    if cellule_ok:
        citations.append(citation_cellule(lectures[0], "verifiee"))
    citations.extend(
        citation_relation(element["relation"], "verifiee", element["nature"])
        for element in evaluation.couvertes
        if identifiant_relation(element["relation"]) in {
            identifiant_relation(relation) for relation in evaluation.attendues
        }
    )
    couvertes_attendues = {
        identifiant_relation(element["relation"])
        for element in evaluation.couvertes
        if identifiant_relation(element["relation"]) in {
            identifiant_relation(relation) for relation in evaluation.attendues
        }
    }
    relations_completes = bool(evaluation.attendues) and len(couvertes_attendues) == len(evaluation.attendues)
    reserve = evaluation.incertaines or evaluation.non_soutenues or evaluation.manquantes
    if (cellule_ok or relations_completes) and not reserve and not (lectures and not cellule_ok):
        sources = []
        if cellule_ok:
            sources.append(references_cellule(lectures[0]))
        sources.extend(citation["reference"] for citation in citations if citation.get("nature"))
        return resultat("VERIFIEE", brute, brute, [], citations, sources)
    if cellule_ok or evaluation.couvertes or evaluation.incertaines or evaluation.non_soutenues:
        avertissements = []
        for relation in evaluation.manquantes:
            avertissements.append(
                "relation non reprise : "
                f"{relation.get('source')} → {relation.get('destination')} ({relation.get('figure_id')})"
            )
        for phrase in evaluation.non_soutenues:
            avertissements.append(f"affirmation sans preuve : {phrase}")
        for phrase in evaluation.incertaines:
            avertissements.append(f"vérification sémantique incertaine : {phrase}")
        if lectures and not cellule_ok:
            avertissements.append("la cellule validée n'est pas recopiée")
        return resultat(
            "PARTIELLE",
            brute,
            brute,
            avertissements,
            citations,
            [references_cellule(lecture) for lecture in lectures] + [
                citation["reference"] for citation in citations if citation.get("nature")
            ],
        )
    return resultat("INSUFFICIENT_EVIDENCE", MESSAGE_INSUFFISANT, brute, ["PREUVE_INSUFFISANTE"], [], [])
