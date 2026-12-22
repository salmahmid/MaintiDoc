"""Formulations françaises et anglaises des cellules validées."""

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from filtrer_tables_non_validees import question_vise_table_non_validee  # noqa: E402
from lire_tableaux import chercher_cellules  # noqa: E402
from questions_composites import decomposition  # noqa: E402
from rag_multimodal import repondre  # noqa: E402
from reponse_structuree import repondre_si_preuve  # noqa: E402


def cellule_json(table_id: str, row_label: str, column_id: str) -> str:
    """Lit la valeur dans le JSON validé, sans la recopier dans le test."""
    manifeste = json.loads((RACINE / "data" / "extracted" / "manifest.json").read_text(encoding="utf-8"))
    element = next(item for item in manifeste["elements"] if item.get("id") == table_id)
    tableau = json.loads((RACINE / element["validated_path"]).read_text(encoding="utf-8"))
    cle_ligne = "layer_type" if "layer_type" in tableau["rows"][0] else "group"
    ligne = next(element for element in tableau["rows"] if element[cle_ligne] == row_label)
    return str(ligne[column_id])


def attendre_cellule(question: str, table_id: str, row_label: str, column_id: str) -> None:
    """Vérifie qu'une formulation retrouve exactement la cellule validée."""
    resultat = chercher_cellules(question)
    assert resultat["statut"] == "unique", question
    lecture = resultat["lecture"]
    assert lecture["valeur"] == cellule_json(table_id, row_label, column_id)
    assert lecture["reference"]["table_id"] == table_id
    assert lecture["reference"]["row_label"] == row_label
    assert lecture["reference"]["column_id"] == column_id
    assert lecture["imprimee"] is True
    preuve = repondre_si_preuve(question)
    assert preuve["mode"] == "tableau"
    assert lecture["valeur"] in preuve["texte"]
    assert preuve["verifications"][0]["statut"] == "verifiee"
    assert table_id in preuve["verifications"][0]["reference"]


def test() -> None:
    formulations = [
        "Quelle est la complexité par couche du mécanisme de self-attention dans le Transformer ?",
        "Complexité par couche de l'auto-attention",
        "What is the computational complexity of self-attention?",
        "What is the per-layer complexity of self-attention?",
        "Pour le mécanisme d'auto-attention, quelle complexité par couche est imprimée ?",
        "What layer-wise complexity does self-attention have?",
        "Indique la complexité calculatoire par couche du self-attention.",
        "Dans le Transformer, quelle est la complexité d'une couche de self-attention ?",
    ]
    for question in formulations:
        attendre_cellule(question, "table_1_page_6", "Self-Attention", "complexity_per_layer")
        assert len(decomposition(question)["demandes"]) == 1

    attendre_cellule(
        "Quelle est la complexité par couche de l'auto-attention restreinte ?",
        "table_1_page_6",
        "Self-Attention (restricted)",
        "complexity_per_layer",
    )
    attendre_cellule(
        "What is the per-layer complexity of restricted self-attention?",
        "table_1_page_6",
        "Self-Attention (restricted)",
        "complexity_per_layer",
    )
    attendre_cellule(
        "Quelle est la complexité par couche d'une couche récurrente ?",
        "table_1_page_6",
        "Recurrent",
        "complexity_per_layer",
    )
    attendre_cellule(
        "Quelle est la complexité par couche d'une couche convolutionnelle ?",
        "table_1_page_6",
        "Convolutional",
        "complexity_per_layer",
    )
    attendre_cellule(
        "Quelle est la longueur maximale de chemin de l'auto-attention ?",
        "table_1_page_6",
        "Self-Attention",
        "maximum_path_length",
    )
    attendre_cellule(
        "Quel est le nombre d'opérations séquentielles de l'auto-attention ?",
        "table_1_page_6",
        "Self-Attention",
        "sequential_operations",
    )
    attendre_cellule("Quel est le BLEU du modèle base ?", "table_3_page_9", "base", "bleu_dev")
    attendre_cellule("What is d_model for the base model?", "table_3_page_9", "base", "d_model")

    vague = chercher_cellules("Quelle est la complexité par couche ?")
    assert vague["statut"] == "ambigu"
    assert len(vague["lectures"]) > 1
    assert chercher_cellules("Combien de couches comporte l'encodeur ?")["statut"] == "aucune"
    assert chercher_cellules("How many layers does the base model have?")["statut"] == "aucune"

    figure = repondre_si_preuve("Comment V rejoint-il le MatMul supérieur ?")
    assert figure["mode"] == "relations"
    assert "MatMul supérieur" in figure["texte"]

    composite = repondre(
        "Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ?",
        None,
        set(),
        0,
    )
    assert composite["statut_composite"] == "VERIFIEE"
    assert [element["status"] for element in composite["sous_demandes"]] == ["VERIFIEE", "VERIFIEE"]

    table_2 = question_vise_table_non_validee(
        "What BLEU score does Table 2 report for Transformer (big)?"
    )
    assert table_2["id"] == "table_2_page_8"
    assert table_2["statut"] == "REVIEW_REQUIRED"
    print("FORMULATIONS_OK", len(formulations))


if __name__ == "__main__":
    test()
