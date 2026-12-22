"""Sélection des figures par leurs légendes, puis lecture des descriptions validées."""

import json
import re

from llama_index.core.vector_stores import (
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
    VectorStoreQuery,
)

from reglages import RACINE, creer_magasin_descriptions, creer_magasin_legendes

MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
FICHIER_TEXTES = RACINE / "data" / "extracted" / "figures" / "figure_texts.json"

NOMBRE_LEGENDES = 3
NOMBRE_FIGURES = 1


def interroger(magasin, vecteur, nombre: int):
    """Recherche les passages les plus proches dans un index E5."""
    return magasin.query(
        VectorStoreQuery(query_embedding=vecteur, similarity_top_k=nombre)
    )


def candidats_par_legende(resultat) -> list[dict]:
    """Garde une seule légende par figure, la plus proche de la question."""
    meilleurs = {}
    couples = sorted(
        zip(resultat.similarities, resultat.nodes, resultat.ids),
        key=lambda couple: couple[0],
        reverse=True,
    )
    for score, noeud, identifiant in couples:
        metadonnees = noeud.metadata
        figure_id = metadonnees.get("figure_id")
        if not figure_id or figure_id in meilleurs:
            continue
        meilleurs[figure_id] = {
            "figure_id": figure_id,
            "figure_name": metadonnees.get("figure_name", figure_id),
            "document": metadonnees.get("file_name", "inconnu"),
            "page": str(metadonnees.get("page_label", "inconnue")),
            "image_path": metadonnees.get("image_path", ""),
            "identifiant_legende": identifiant,
            "score_legende": float(score),
            "texte_legende": noeud.text or "",
        }
    return sorted(meilleurs.values(), key=lambda figure: figure["score_legende"], reverse=True)


def ordre_description(noeud) -> tuple:
    """Place la partie observée avant les explications du PDF, puis suit les passages."""
    partie = noeud.metadata.get("description_part", "")
    return (0 if partie == "visible" else 1, noeud.metadata.get("passage_id", ""))


def descriptions_validees(figure_id: str) -> list:
    """Lit toutes les descriptions indexées d'une figure, sans nouveau classement."""
    noeuds = creer_magasin_descriptions().get_nodes(
        filters=MetadataFilters(
            filters=[
                MetadataFilter(
                    key="figure_id",
                    value=figure_id,
                    operator=FilterOperator.EQ,
                ),
                MetadataFilter(
                    key="content_type",
                    value="figure_description",
                    operator=FilterOperator.EQ,
                ),
            ]
        )
    )
    vus = set()
    uniques = []
    for noeud in sorted(noeuds, key=ordre_description):
        passage_id = noeud.metadata.get("passage_id", noeud.node_id)
        if passage_id in vus:
            continue
        vus.add(passage_id)
        uniques.append(noeud)
    return uniques


def selectionner_figures(vecteur) -> list[dict]:
    """Choisit les figures par la légende E5 et y rattache leurs descriptions validées."""
    figures = []
    for figure in legendes_candidates(vecteur)[:NOMBRE_FIGURES]:
        figure["descriptions"] = descriptions_validees(figure["figure_id"])
        figures.append(figure)
    return figures


def legendes_candidates(vecteur) -> list[dict]:
    """Classe les légendes E5, une seule fois par figure."""
    resultat = interroger(creer_magasin_legendes(), vecteur, NOMBRE_LEGENDES)
    return candidats_par_legende(resultat)


def catalogue_figures() -> list[dict]:
    """Lit les figures validées du manifeste et les noms réellement enregistrés."""
    manifeste = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    textes = {
        figure["figure_id"]: figure
        for figure in json.loads(FICHIER_TEXTES.read_text(encoding="utf-8"))
    }
    catalogue = []
    for element in manifeste["elements"]:
        if element.get("type") != "figure" or element.get("description_status") != "VALIDATED":
            continue
        figure_id = element["id"]
        texte = textes.get(figure_id, {})
        caption = element.get("caption", "")
        figure_name = texte.get("figure_name", "")
        alias = []
        for nom in (figure_id, figure_name):
            if nom and nom not in alias:
                alias.append(nom)
        numero = re.match(r"Figure\s+\d+", caption, flags=re.IGNORECASE)
        if numero and numero.group(0) not in alias:
            alias.append(numero.group(0))
        catalogue.append(
            {
                "figure_id": figure_id,
                "figure_name": figure_name or figure_id,
                "document": element.get("source_file", "inconnu"),
                "page": str(element.get("page", "inconnue")),
                "image_path": element.get("path", ""),
                "alias": alias,
            }
        )
    return catalogue


def figures_mentionnees(question: str) -> list[str]:
    """Retrouve les identifiants écrits dans la question, du plus précis au plus court."""
    trouvailles = []
    for figure in catalogue_figures():
        for nom in figure["alias"]:
            motif = re.compile(
                rf"(?<!\w){re.escape(nom)}(?!\w)",
                flags=re.IGNORECASE,
            )
            for correspondance in motif.finditer(question):
                trouvailles.append(
                    (
                        correspondance.start(),
                        correspondance.end(),
                        figure["figure_id"],
                    )
                )
    retenues = []
    for debut, fin, figure_id in trouvailles:
        couverte = any(
            fin_longue - debut_long > fin - debut
            and debut_long <= debut
            and fin_longue >= fin
            for debut_long, fin_longue, _identifiant in trouvailles
        )
        if not couverte and figure_id not in retenues:
            retenues.append(figure_id)
    return retenues


def legende_exacte(figure_id: str) -> dict | None:
    """Lit la légende d'une figure par son identifiant, sans classement."""
    noeuds = creer_magasin_legendes().get_nodes(
        filters=MetadataFilters(
            filters=[
                MetadataFilter(key="figure_id", value=figure_id, operator=FilterOperator.EQ),
                MetadataFilter(
                    key="content_type",
                    value="figure_text",
                    operator=FilterOperator.EQ,
                ),
            ]
        )
    )
    if not noeuds:
        return None
    noeud = noeuds[0]
    metadonnees = noeud.metadata
    return {
        "figure_id": figure_id,
        "figure_name": metadonnees.get("figure_name", figure_id),
        "document": metadonnees.get("file_name", "inconnu"),
        "page": str(metadonnees.get("page_label", "inconnue")),
        "image_path": metadonnees.get("image_path", ""),
        "identifiant_legende": noeud.node_id,
        "score_legende": None,
        "texte_legende": noeud.text or "",
    }


def completer_figure(figure: dict) -> dict:
    """Ajoute les descriptions validées, dans leur ordre logique."""
    complete = dict(figure)
    complete["descriptions"] = descriptions_validees(figure["figure_id"])
    return complete
