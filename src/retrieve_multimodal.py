"""Recherche E5 dans le texte, les tableaux validés et les figures utiles."""

import json

from filtrer_tables_non_validees import filtrer_texte
from reglages import RACINE, creer_magasin, creer_magasin_tableaux
from retrieve_figures import (
    catalogue_figures,
    completer_figure,
    figures_mentionnees,
    legende_exacte,
    legendes_candidates,
    interroger,
)

NOMBRE_TEXTES = 2
NOMBRE_TABLEAUX = 2
CANDIDATS_TABLEAUX = 6
MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"


def source_depuis_noeud(type_source: str, noeud, identifiant: str, score) -> dict:
    """Construit une source citable à partir des métadonnées stockées."""
    metadonnees = noeud.metadata
    return {
        "type_source": type_source,
        "document": metadonnees.get("file_name", "inconnu"),
        "page": str(metadonnees.get("page_label", "inconnue")),
        "identifiant": identifiant or noeud.node_id,
        "score": None if score is None else float(score),
        "figure_id": metadonnees.get("figure_id"),
        "figure_name": metadonnees.get("figure_name"),
        "image_path": metadonnees.get("image_path"),
        "table_id": metadonnees.get("table_id"),
        "table_number": metadonnees.get("table_number"),
        "row_id": metadonnees.get("row_id"),
        "passage_id": metadonnees.get("passage_id"),
        "partie": metadonnees.get("description_part"),
        "texte": noeud.text or "",
        "selection": "similarite",
    }


def sources_classees(type_source: str, magasin, vecteur, nombre: int) -> list[dict]:
    """Récupère des passages d'un seul index E5, triés par similarité."""
    resultat = interroger(magasin, vecteur, nombre)
    couples = sorted(
        zip(resultat.similarities, resultat.nodes, resultat.ids),
        key=lambda couple: couple[0],
        reverse=True,
    )
    return [
        source_depuis_noeud(type_source, noeud, identifiant, score)
        for score, noeud, identifiant in couples
    ]


def tableaux_non_valides() -> set[str]:
    """Identifiants de tableaux que le manifeste n'a pas validés."""
    manifeste = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    return {
        element["id"]
        for element in manifeste["elements"]
        if element.get("type") == "tableau" and element.get("status") != "VALIDATED"
    }


def filtrer_tableaux(sources: list[dict]) -> tuple[list[dict], list[dict]]:
    """Écarte Table 2 et tout tableau dont le statut n'est pas VALIDATED."""
    exclus = tableaux_non_valides()
    gardes = []
    refuses = []
    for source in sources:
        numero = str(source.get("table_number") or "")
        identifiant = source.get("table_id") or ""
        if identifiant in exclus or numero == "2" or identifiant.startswith("table_2"):
            source["motif"] = "tableau non validé"
            refuses.append(source)
            continue
        gardes.append(source)
    return gardes, refuses


def sources_figures(figures: list[dict], selection: str) -> list[dict]:
    """Ajoute la légende, puis les descriptions validées dans leur ordre."""
    sources = []
    for figure in figures:
        sources.append(
            {
                "type_source": "legende",
                "document": figure["document"],
                "page": figure["page"],
                "identifiant": figure["identifiant_legende"],
                "score": figure["score_legende"],
                "figure_id": figure["figure_id"],
                "figure_name": figure["figure_name"],
                "image_path": figure["image_path"],
                "table_id": None,
                "table_number": None,
                "row_id": None,
                "passage_id": None,
                "partie": "legende",
                "texte": figure["texte_legende"],
                "selection": selection,
                "score_selection": figure["score_legende"],
            }
        )
        for noeud in figure["descriptions"]:
            source = source_depuis_noeud("description", noeud, noeud.node_id, None)
            source["selection"] = selection
            source["score_selection"] = figure["score_legende"]
            sources.append(source)
    return sources


def meilleur_score(sources: list[dict]) -> float | None:
    """Plus forte similarité E5 d'une famille de sources."""
    scores = [source["score"] for source in sources if source.get("score") is not None]
    if not scores:
        return None
    return max(scores)


def ecart_interne(sources: list[dict]) -> float:
    """Écart entre les deux meilleurs passages d'une même famille."""
    scores = sorted(
        (source["score"] for source in sources if source.get("score") is not None),
        reverse=True,
    )
    if len(scores) < 2:
        return 0.0
    return scores[0] - scores[1]


def figure_par_legende(legendes: list[dict], textes: list[dict], tableaux: list[dict]):
    """Retient une figure seulement si sa légende est nettement la plus proche.

    Les trois index partagent le même vecteur E5. L'avantage de la légende est
    comparé à l'écart déjà observé entre les deux meilleurs passages de la
    famille concurrente. Aucun seuil fixe n'est appliqué.
    """
    if not legendes or legendes[0].get("score_legende") is None:
        return None, {
            "avantage_legende": None,
            "ecart_concurrent": None,
            "famille_concurrente": None,
        }
    concurrents = []
    if meilleur_score(textes) is not None:
        concurrents.append(("texte", meilleur_score(textes), ecart_interne(textes)))
    if meilleur_score(tableaux) is not None:
        concurrents.append(("tableau", meilleur_score(tableaux), ecart_interne(tableaux)))
    score_legende = legendes[0]["score_legende"]
    if not concurrents:
        return legendes[0], {
            "avantage_legende": None,
            "ecart_concurrent": 0.0,
            "famille_concurrente": None,
        }
    famille, score_concurrent, ecart = max(concurrents, key=lambda triplet: triplet[1])
    avantage = score_legende - score_concurrent
    detail = {
        "avantage_legende": avantage,
        "ecart_concurrent": ecart,
        "famille_concurrente": famille,
    }
    if avantage > ecart:
        return legendes[0], detail
    return None, detail


def niveau_conservation(source: dict) -> int:
    """Place le dessin retenu avant son explication, puis les autres passages."""
    if source["type_source"] in {"legende", "description"} and source.get("partie") != "documentary":
        return 3
    if source["type_source"] == "description":
        return 2
    return 1


def cle_conservation(source: dict, index: int = 0) -> tuple:
    """Clé de priorité : la plus grande est conservée en dernier recours."""
    score = source["score"] if source.get("score") is not None else source.get("score_selection") or 0.0
    return (niveau_conservation(source), float(score), -index)


def dedoublonner(sources: list[dict]) -> list[dict]:
    """Supprime les passages déjà présents, en conservant le premier."""
    vus = set()
    uniques = []
    for source in sources:
        cle = (source["type_source"], source["identifiant"])
        if cle in vus:
            continue
        vus.add(cle)
        uniques.append(source)
    return uniques


def besoin_documentaire(textes, tableaux, figures) -> str:
    """Nomme les familles réellement placées dans le contexte."""
    familles = []
    if textes:
        familles.append("texte")
    if tableaux:
        familles.append("tableau")
    if figures:
        familles.append("figure")
    return "+".join(familles) if familles else "aucune"


def vecteur_question(modele, question: str) -> list[float]:
    """Calcule l'embedding E5 de la question, préfixe de requête inclus."""
    return modele.get_query_embedding(question)


def filtrer_sources_texte(sources: list[dict]) -> tuple[list[dict], list[str]]:
    """Retire les grilles non validées des passages de texte, sans supprimer la page entière."""
    gardes = []
    notes = []
    for source in sources:
        if source.get("type_source") != "texte":
            gardes.append(source)
            continue
        filtre, avertissements = filtrer_texte(source.get("texte") or "")
        notes.extend(avertissements)
        if not filtre.strip():
            notes.append(
                f"passage {source.get('identifiant')} retiré : il ne restait qu'une grille non validée"
            )
            continue
        source = dict(source)
        source["texte"] = filtre
        if avertissements:
            source["filtre_table"] = avertissements
        gardes.append(source)
    return gardes, notes


def recuperer_sources(question: str, vecteur) -> dict:
    """Choisit le texte, les tableaux validés et, s'il y a lieu, les figures."""
    textes, notes_tables = filtrer_sources_texte(
        sources_classees("texte", creer_magasin(), vecteur, NOMBRE_TEXTES)
    )
    bruts, tableaux_refuses = filtrer_tableaux(
        sources_classees("tableau", creer_magasin_tableaux(), vecteur, CANDIDATS_TABLEAUX)
    )
    tableaux = bruts[:NOMBRE_TABLEAUX]
    legendes = [
        {
            **figure,
            "score_legende": figure["score_legende"],
        }
        for figure in legendes_candidates(vecteur)
    ]
    identifiants = figures_mentionnees(question)
    par_id = {figure["figure_id"]: figure for figure in legendes}
    catalogue = {figure["figure_id"]: figure for figure in catalogue_figures()}
    detail = {
        "meilleur_texte": meilleur_score(textes),
        "meilleur_tableau": meilleur_score(tableaux),
        "meilleure_legende": legendes[0]["score_legende"] if legendes else None,
        "figure_legende": legendes[0]["figure_id"] if legendes else None,
    }
    if identifiants:
        figures = []
        for figure_id in identifiants:
            if figure_id not in catalogue:
                continue
            base = par_id.get(figure_id) or legende_exacte(figure_id)
            if base is None:
                continue
            figures.append(completer_figure(base))
        raison = "identifiant présent dans le manifeste : " + ", ".join(identifiants)
        selection = "figure_nommee"
        detail["avantage_legende"] = None
        detail["ecart_concurrent"] = None
        detail["famille_concurrente"] = None
    else:
        retenue, comparaison = figure_par_legende(legendes, textes, tableaux)
        detail.update(comparaison)
        if retenue is None:
            figures = []
            raison = (
                "légende non retenue : son avantage ne dépasse pas "
                "l'écart interne de la famille la plus proche"
            )
            selection = "aucune_figure"
        else:
            figures = [completer_figure(retenue)]
            raison = (
                "légende E5 plus proche que le texte et les tableaux, "
                "au-delà de l'écart interne de la famille concurrente"
            )
            selection = "legende"
    sources = dedoublonner(textes + tableaux + sources_figures(figures, selection))
    return {
        "besoin": besoin_documentaire(textes, tableaux, figures),
        "raison_figure": raison,
        "detail": detail,
        "sources": sources,
        "tableaux_refuses": tableaux_refuses,
        "avertissements": notes_tables,
    }
