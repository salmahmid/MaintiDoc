"""Contrôle des reformulations de relations, sans modèle et sans indexation."""

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from agent_langchain import juger  # noqa: E402
from consultation_documents import etat_index  # noqa: E402
from controle_reponse import MESSAGE_BLOQUE, controler  # noqa: E402
from filtrer_tables_non_validees import question_vise_table_non_validee  # noqa: E402
from lire_tableaux import chercher_cellules  # noqa: E402
from outils_agent import lookup_figure_relations, lookup_table_value  # noqa: E402
from rag_multimodal import repondre  # noqa: E402
from reponse_structuree import repondre_si_preuve  # noqa: E402
from verifier_relations import identifiant_relation  # noqa: E402
from relations_figures import relations_validees  # noqa: E402

ATTENDU = {
    "data_chunks": 25,
    "data_maintidoc_table_embeddings": 24,
    "data_maintidoc_image_embeddings": 3,
    "data_maintidoc_figure_text_embeddings": 3,
    "data_maintidoc_figure_description_embeddings": 7,
}
QUESTION_V = "In Figure 2 left, how does V connect to the upper MatMul block?"
REPONSE_V = (
    "In Figure 2 left, V connects to the upper MatMul block by branching vertically "
    "to the right of the main column and entering directly into the MatMul block."
)


def appel_relations(question: str) -> list[dict]:
    charge = json.loads(lookup_figure_relations.invoke({"question": question}))
    return [
        {
            "outil": "lookup_figure_relations",
            "arguments": {"question": question},
            "resultat": charge,
            "erreur": None,
        }
    ]


def exiger(nom: str, decision: dict, statut: str) -> None:
    assert decision["status"] == statut, (nom, decision["status"], decision["warnings"])


def test_reformulations() -> None:
    question_fr = "Dans la Figure 2 left, comment V rejoint-il le MatMul supérieur ?"
    francais = controler(
        question_fr,
        "V rejoint le MatMul supérieur par une branche séparée.",
        appel_relations(question_fr),
    )
    exiger("fr", francais, "VERIFIEE")
    assert francais["citations_verified"][0]["nature"] == "reformulation_verifiee"
    extrait = controler(
        question_fr,
        "Branche V : V monte par une ligne verticale distincte, à droite de la colonne principale, "
        "et entre directement dans le MatMul supérieur.",
        appel_relations(question_fr),
    )
    exiger("extrait", extrait, "VERIFIEE")
    assert extrait["citations_verified"][0]["nature"] == "preuve_validee"

    anglais = controler(QUESTION_V, REPONSE_V, appel_relations(QUESTION_V))
    exiger("en", anglais, "VERIFIEE")
    citation = anglais["citations_verified"][0]
    reference = citation["reference"]
    assert citation["nature"] == "reformulation_verifiee"
    assert reference["figure_id"] == "figure_2_left_page_4"
    assert reference["page"] == "4"
    assert reference["document"] == "attention.pdf"
    assert reference["relation_id"] == citation["identifiant"]
    assert "MatMul supérieur" in reference["extrait"]
    assert reference["source"] == "V"
    assert "supérieur" in reference["destination"]
    autre = controler(
        QUESTION_V,
        "V enters the upper MatMul through a separate branch.",
        appel_relations(QUESTION_V),
    )
    exiger("enters", autre, "VERIFIEE")
    jugements = juger(QUESTION_V, REPONSE_V, appel_relations(QUESTION_V))
    assert any(element["statut"] == "verifiee" for element in jugements)


def test_contradictions() -> None:
    appels = appel_relations(QUESTION_V)
    inverse = controler(QUESTION_V, "The upper MatMul connects to V.", appels)
    exiger("inverse", inverse, "BLOQUEE")
    assert inverse["answer"] == MESSAGE_BLOQUE
    assert "connects to V" not in inverse["answer"]
    mauvaise = controler(QUESTION_V, "V connects to SoftMax.", appels)
    exiger("destination", mauvaise, "BLOQUEE")
    assert mauvaise["citations_verified"] == []
    double = controler(
        QUESTION_V,
        "V connects to the upper MatMul and to SoftMax.",
        appels,
    )
    exiger("et_softmax", double, "BLOQUEE")
    autre_vraie = controler(QUESTION_V, "Scale connects to Mask (opt.).", appels)
    exiger("autre_vraie", autre_vraie, "PARTIELLE")
    assert any("relation non reprise" in texte for texte in autre_vraie["warnings"])


def test_invention_outil_et_ambiguite() -> None:
    invention = controler(
        QUESTION_V,
        "V connects to the upper MatMul block. The oil pump sensor is red.",
        appel_relations(QUESTION_V),
    )
    exiger("invention", invention, "PARTIELLE")
    assert any("oil pump" in texte for texte in invention["warnings"])
    assert invention["citations_verified"][0]["statut"] == "verifiee"
    mesure = controler(
        QUESTION_V,
        "V connects to the upper MatMul and the pressure is 123 bar.",
        appel_relations(QUESTION_V),
    )
    exiger("mesure", mesure, "BLOQUEE")
    exiger("sans_outil", controler(QUESTION_V, REPONSE_V, []), "ERREUR")
    question = "How does V connect?"
    ambigu = controler(question, "V connects to the upper MatMul.", appel_relations(question))
    exiger("ambigu", ambigu, "AMBIGUITE")


def test_autres_figures() -> None:
    question = "In Figure 1, how are the residual connections drawn?"
    appels = appel_relations(question)
    une = controler(
        question,
        "A curved arrow bypasses Feed Forward and joins the upper Add & Norm.",
        appels,
    )
    exiger("une_residuelle", une, "PARTIELLE")
    assert sum("relation non reprise" in texte for texte in une["warnings"]) >= 4
    complet = (
        "A curved arrow bypasses Multi-Head Attention and joins the Add & Norm just above. "
        "A curved arrow bypasses Feed Forward and joins the upper Add & Norm. "
        "A curved arrow bypasses Masked Multi-Head Attention and joins Add & Norm. "
        "A curved arrow bypasses Multi-Head Attention and joins Add & Norm. "
        "A curved arrow bypasses Feed Forward and joins Add & Norm."
    )
    toutes = controler(question, complet, appels)
    exiger("residuelles", toutes, "VERIFIEE")
    assert len(toutes["citations_verified"]) == 5
    inverse = controler(
        question,
        "The upper Add & Norm connects to Feed Forward.",
        appels,
    )
    exiger("residuelle_inverse", inverse, "BLOQUEE")

    accolade = "In Figure 2 right, where is the bracket h placed?"
    placee = controler(
        accolade,
        "The bracket h is placed beside the Scaled Dot-Product Attention stack, not on the output arrow.",
        appel_relations(accolade),
    )
    exiger("h", placee, "VERIFIEE")
    assert placee["citations_verified"][0]["reference"]["type"] == "annotation"
    sortie = controler(
        accolade,
        "The bracket h is placed on the output arrow.",
        appel_relations(accolade),
    )
    exiger("h_sortie", sortie, "BLOQUEE")


def test_preuves_historiques() -> None:
    question = "What is the per-layer complexity of self-attention?"
    lecture = chercher_cellules(question)
    assert lecture["statut"] == "unique"
    valeur = str(lecture["lecture"]["valeur"])
    decision = controler(
        question,
        f"The per-layer complexity of self-attention is {valeur}.",
        [
            {
                "outil": "lookup_table_value",
                "arguments": {"question": question},
                "resultat": json.loads(lookup_table_value.invoke({"question": question})),
                "erreur": None,
            }
        ],
    )
    exiger("complexite", decision, "VERIFIEE")
    assert decision["citations_verified"][0]["statut"] == "verifiee"
    assert valeur in decision["answer"]
    assert valeur in decision["citations_verified"][0]["detail"]

    composite = repondre(
        "Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ?",
        None,
        set(),
        0,
    )
    assert composite["statut_composite"] == "VERIFIEE"
    assert [element["status"] for element in composite["sous_demandes"]] == ["VERIFIEE", "VERIFIEE"]
    bleu = repondre_si_preuve("Quel est le BLEU du modèle base ?")
    figure = repondre_si_preuve("comment V rejoint-il le MatMul supérieur ?")
    assert bleu["mode"] == "tableau"
    assert figure["mode"] == "relations"
    assert bleu["verifications"][0]["statut"] == "verifiee"
    assert figure["verifications"][0]["statut"] == "verifiee"
    assert "MatMul supérieur" in figure["texte"]

    absent = controler(
        "What is the oil temperature of the pump?",
        "The documents do not contain the oil temperature.",
        [
            {
                "outil": "search_document_text",
                "arguments": {},
                "resultat": {"statut": "aucune", "fait_valide": False, "contenu": []},
                "erreur": None,
            }
        ],
    )
    exiger("absent", absent, "INSUFFICIENT_EVIDENCE")
    table = question_vise_table_non_validee(
        "What BLEU score does Table 2 report for Transformer (big)?"
    )
    refuse = controler(
        "What BLEU score does Table 2 report for Transformer (big)?",
        "The BLEU score is 28.4.",
        [{"outil": "lookup_table_value", "arguments": {}, "resultat": {"statut": "aucune"}, "erreur": None}],
    )
    exiger("table2", refuse, "INSUFFICIENT_EVIDENCE")
    assert table["id"] == "table_2_page_8"
    assert "28.4" not in refuse["answer"]


def test_identifiants_et_index(avant: dict) -> None:
    identifiants = [identifiant_relation(relation) for relation in relations_validees()]
    assert len(identifiants) == len(set(identifiants))
    apres = etat_index()
    assert apres["disponible"] is True
    assert apres["comptes"] == ATTENDU == avant["comptes"]


if __name__ == "__main__":
    comptes = etat_index()
    assert comptes["disponible"] is True and comptes["comptes"] == ATTENDU
    test_reformulations()
    test_contradictions()
    test_invention_outil_et_ambiguite()
    test_autres_figures()
    test_preuves_historiques()
    test_identifiants_et_index(comptes)
    print("VERIFICATION_RELATIONS_OK")
