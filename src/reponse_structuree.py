"""Réponse directe quand un tableau validé ou une relation validée identifie le fait."""

import re
import time

from lire_tableaux import chercher_cellules, plier
from relations_figures import relations_pour_question, relations_validees
from retrieve_figures import figures_mentionnees

MOTS_COMMUNS = {
    "attention", "scaled", "figure", "model", "modele", "document", "explain",
    "explique", "connection", "connections", "connexion", "connexions",
}


def en_francais(question: str) -> bool:
    """Détecte une question française à partir de ses mots et de ses accents."""
    if any(caractere in question for caractere in "éèêëàâùûüôîïç"):
        return True
    mots = set(re.findall(r"[a-z]+", plier(question)))
    return bool(mots & {"quel", "quelle", "explique", "dans", "pour", "quoi", "les", "des", "connexions"})


def reference_cellule(lecture: dict) -> str:
    """Référence documentaire d'une cellule, sans ajouter de page absente."""
    reference = lecture["reference"]
    return (
        f"Document : {reference['document']}. Page : {reference['page']}. "
        f"Tableau : {reference['table_number']}. Ligne : {reference['row_label']} "
        f"({reference['table_id']}_row_{reference['row_index']:02d}). "
        f"Colonne : {reference['column_label']}."
    )


def formuler_cellule(question: str, lecture: dict) -> str:
    """Énonce la valeur lue, ou le fait qu'elle est héritée, ou qu'elle est vide."""
    reference = lecture["reference"]
    if en_francais(question):
        lieu = (
            f"Tableau {reference['table_number']}, page {reference['page']}, "
            f"ligne {reference['row_label']} (rang {reference['row_index']})"
            f"{' — ' + reference['span_text'] if reference.get('span_text') else ''}, "
            f"colonne {reference['column_label']}"
        )
        if lecture["imprimee"]:
            return f"{lieu} : {lecture['valeur']}. Cette valeur est imprimée dans la cellule."
        if lecture["heritee"]:
            return (
                f"{lieu} : la cellule est vide. Elle ne vaut pas zéro. "
                f"La règle du tableau dit : {lecture['regle']} "
                f"La ligne base imprime {lecture['valeur']}. "
                "Cette valeur est héritée, elle n'est pas imprimée sur cette ligne."
            )
        return f"{lieu} : la cellule est vide. Elle ne vaut pas zéro."
    lieu = (
        f"Table {reference['table_number']}, page {reference['page']}, "
        f"row {reference['row_label']} (rank {reference['row_index']})"
        f"{' — ' + reference['span_text'] if reference.get('span_text') else ''}, "
        f"column {reference['column_label']}"
    )
    if lecture["imprimee"]:
        return f"{lieu}: {lecture['valeur']}. This value is printed in the cell."
    if lecture["heritee"]:
        return (
            f"{lieu}: the cell is empty. It is not zero. "
            f"The table rule says: {lecture['regle']} "
            f"The base row prints {lecture['valeur']}. "
            "This value is inherited. It is not printed on this row."
        )
    return f"{lieu}: the cell is empty. It is not zero."


def formuler_ambiguite(question: str, lectures: list[dict]) -> str:
    """Signale plusieurs cellules sans en choisir une."""
    if en_francais(question):
        lignes = ["Plusieurs cellules correspondent. La question ne désigne pas une seule ligne et une seule colonne."]
    else:
        lignes = ["Several cells match. The question does not identify one row and one column."]
    for lecture in lectures:
        lignes.append("- " + formuler_cellule(question, lecture))
    return "\n".join(lignes)


def reference_relation(relation: dict) -> str:
    """Référence d'une relation validée."""
    return (
        f"Document : {relation['document']}. Page : {relation['page']}. "
        f"Figure : {relation['figure_id']}. Provenance : {relation['provenance']}. "
        f"Statut : {relation['statut']}."
    )


def filtrer_figures(question: str, relations: list[dict]) -> tuple[list[dict], bool]:
    """Réduit à une figure quand son attribution partage une expression avec la question."""
    figures = []
    for relation in relations:
        if relation["figure_id"] not in figures:
            figures.append(relation["figure_id"])
    if len(figures) <= 1:
        return relations, False
    question_plitee = plier(question)
    retenues = []
    for figure_id in figures:
        for relation in relations_validees():
            if relation["figure_id"] != figure_id or "attribue" not in plier(relation["extrait"]):
                continue
            mots = re.findall(r"[a-z0-9-]+", plier(relation["extrait"]))
            for taille in (4, 3):
                for debut in range(0, len(mots) - taille + 1):
                    gram = " ".join(mots[debut:debut + taille])
                    if len(gram) >= 12 and gram in question_plitee:
                        retenues.append(figure_id)
    retenues = list(dict.fromkeys(retenues))
    if len(retenues) == 1:
        return [relation for relation in relations if relation["figure_id"] == retenues[0]], False
    jetons = [
        jeton for jeton in re.findall(r"[a-z]{6,}", question_plitee)
        if jeton not in MOTS_COMMUNS
    ]
    uniques = []
    corpus = {}
    for figure_id in figures:
        corpus[figure_id] = plier(" ".join(
            relation["extrait"]
            for relation in relations_validees()
            if relation["figure_id"] == figure_id
        ))
    for jeton in jetons:
        presents = [figure_id for figure_id in figures if jeton in corpus[figure_id]]
        if len(presents) == 1:
            uniques.append(presents[0])
    uniques = list(dict.fromkeys(uniques))
    if len(uniques) == 1:
        return [relation for relation in relations if relation["figure_id"] == uniques[0]], False
    return relations, True


def formuler_relations(question: str, relations: list[dict], plusieurs_figures: bool) -> str:
    """Recopie les relations validées, sans les reformuler."""
    if en_francais(question):
        lignes = ["Relations lues dans les descriptions validées."]
        if plusieurs_figures:
            lignes.append("La question correspond à plusieurs figures. Aucune n'est choisie à la place d'une autre.")
    else:
        lignes = ["Relations read from the validated descriptions."]
        if plusieurs_figures:
            lignes.append("The question matches several figures. None is selected in place of another.")
    figure_courante = ""
    for relation in relations:
        if relation["figure_id"] != figure_courante:
            figure_courante = relation["figure_id"]
            lignes.append(f"Figure {figure_courante}, page {relation['page']}.")
        if relation["type"] == "explication":
            lignes.append(f"- Explication du PDF : {relation['extrait']}")
            continue
        if relation["type"] == "masquage" or not relation["destination_determinee"]:
            lignes.append(f"- {relation['type']} : {relation['extrait']}")
            continue
        lignes.append(
            f"- {relation['source']} → {relation['destination']} "
            f"({relation['type']}). {relation['extrait']}"
        )
    return "\n".join(lignes)


def preuves_cellule(lecture: dict, affirmation: str) -> dict:
    """Citation exacte d'une cellule validée."""
    return {
        "identifiant": f"{lecture['reference']['table_id']}_row_{lecture['reference']['row_index']:02d}",
        "affirmation": affirmation,
        "statut": "verifiee",
        "reference": reference_cellule(lecture),
        "detail": "valeur lue dans le JSON validé, cellule vide non convertie en zéro",
    }


def bloc_faits(question: str) -> str:
    """Recopie les relations de la figure nommée, pour une question qui demande une synthèse."""
    figures = figures_mentionnees(question)
    if not figures:
        return ""
    lignes = [
        "Faits structurés déjà lus dans les descriptions validées. "
        "Recopie chaque flèche de son origine vers sa destination. "
        "Ne change aucun nombre et n'inverse aucune flèche."
    ]
    for relation in relations_validees():
        if relation["figure_id"] not in figures or relation["type"] == "explication":
            continue
        if relation["type"] == "masquage" or not relation["destination_determinee"]:
            lignes.append(f"- {relation['figure_id']} | {relation['type']} | {relation['extrait']}")
            continue
        lignes.append(
            f"- {relation['figure_id']} | {relation['source']} → {relation['destination']} "
            f"| {relation['extrait']}"
        )
    if len(lignes) == 1:
        return ""
    return "\n".join(lignes)


def question_de_schema(question: str) -> bool:
    """Repère une demande d'explication du schéma, pas une valeur de tableau."""
    texte = plier(question)
    return any(
        mot in texte
        for mot in (
            "explain", "explique", "connexion", "connection", "connect",
            "architecture", "relie", "diagram", "schema",
        )
    )


def repondre_si_preuve(question: str) -> dict | None:
    """Répond sans modèle quand la ligne, la colonne ou la relation est déterminée."""
    debut = time.perf_counter()
    cellules = chercher_cellules(question)
    if cellules["statut"] == "unique":
        lecture = cellules["lecture"]
        texte = formuler_cellule(question, lecture)
        return {
            "mode": "tableau",
            "texte": texte,
            "verifications": [preuves_cellule(lecture, texte)],
            "duree": time.perf_counter() - debut,
        }
    if cellules["statut"] == "ambigu":
        texte = formuler_ambiguite(question, cellules["lectures"])
        return {
            "mode": "ambigu",
            "texte": texte,
            "verifications": [
                {
                    "identifiant": None,
                    "affirmation": formuler_cellule(question, lecture),
                    "statut": "ambiguite",
                    "reference": reference_cellule(lecture),
                    "detail": "plusieurs cellules correspondent, aucune n'est choisie",
                }
                for lecture in cellules["lectures"]
            ],
            "duree": time.perf_counter() - debut,
        }
    figures = figures_mentionnees(question)
    relations = relations_pour_question(question, figures or None)
    if not relations and len(figures) == 1 and question_de_schema(question):
        relations = [
            relation for relation in relations_validees() if relation["figure_id"] == figures[0]
        ]
    if not relations:
        return None
    relations, plusieurs = filtrer_figures(question, relations)
    texte = formuler_relations(question, relations, plusieurs and not figures)
    verifications = []
    for relation in relations:
        verifications.append(
            {
                "identifiant": relation["figure_id"],
                "affirmation": relation["extrait"],
                "statut": "verifiee",
                "reference": reference_relation(relation),
                "detail": f"relation {relation['type']} recopiée depuis la description validée",
            }
        )
    return {
        "mode": "relations",
        "texte": texte,
        "verifications": verifications,
        "duree": time.perf_counter() - debut,
    }
