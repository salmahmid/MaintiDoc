"""Contrôles de l'interface, sans écriture dans les index."""

import hashlib
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from consultation_documents import (  # noqa: E402
    DOCUMENT_INDEXE,
    RejetDepot,
    catalogue_documents,
    controler_pdf,
    enregistrer_pdf,
    etat_ollama,
    fiche_citation,
    pdfs_en_attente,
    traiter_question,
)
from questions_composites import assembler, decomposition, statut_global  # noqa: E402
from reglages import charger_environnement, message_sans_secret  # noqa: E402

PDF_MIN = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def test_catalogue():
    catalogue = catalogue_documents()
    assert catalogue["document"] == DOCUMENT_INDEXE
    assert catalogue["pages"] and catalogue["pages"] > 0
    assert catalogue["interrogeable"] is True
    assert len(catalogue["figures"]) == 3
    assert {figure["id"] for figure in catalogue["figures"]} == {
        "figure_1_page_3",
        "figure_2_left_page_4",
        "figure_2_right_page_4",
    }
    for figure in catalogue["figures"]:
        assert Path(figure["chemin"]).is_file()
        assert figure["legende"]
        assert figure["statut_description"] == "VALIDATED"
    valides = {tableau["id"] for tableau in catalogue["tableaux_valides"]}
    attente = {tableau["id"]: tableau["statut"] for tableau in catalogue["tableaux_en_attente"]}
    assert valides == {"table_1_page_6", "table_3_page_9"}
    assert attente == {"table_2_page_8": "REVIEW_REQUIRED"}
    assert Path(catalogue["tableaux_en_attente"][0]["apercu"]).is_file()
    return catalogue["pages"]


def test_depot(dossier: Path):
    dossier.mkdir(parents=True)
    assert controler_pdf("note.txt", PDF_MIN)
    assert controler_pdf("vide.pdf", b"%PDF")
    assert controler_pdf("gros.pdf", b"%PDF" + b"a" * (20 * 1024 * 1024))
    try:
        enregistrer_pdf("note.txt", PDF_MIN, dossier)
    except RejetDepot:
        pass
    else:
        raise AssertionError("un fichier texte a été accepté")

    (dossier / "rapport.pdf").write_bytes(b"%PDF-ancien\n")
    fiche = enregistrer_pdf("rapport.pdf", PDF_MIN, dossier)
    assert fiche["statut"] == "EN_ATTENTE_INDEXATION"
    assert fiche["indexe"] is False
    assert fiche["interrogeable"] is False
    assert fiche["nom"] != "rapport.pdf"
    assert (dossier / "rapport.pdf").read_bytes() == b"%PDF-ancien\n"
    assert (dossier / fiche["nom"]).is_file()

    avant = (RACINE / "data" / "attention.pdf").read_bytes()
    traverse = enregistrer_pdf("../../data/attention.pdf", PDF_MIN, dossier)
    assert (dossier / traverse["nom"]).is_file()
    assert (RACINE / "data" / "attention.pdf").read_bytes() == avant
    assert traverse["nom"] == "attention.pdf"
    listed = {element["nom"] for element in pdfs_en_attente(dossier)}
    assert fiche["nom"] in listed and traverse["nom"] in listed
    assert all(element["interrogeable"] is False for element in pdfs_en_attente(dossier))


def test_questions_composites():
    simple = decomposition("What is the per-layer complexity of self-attention?")
    assert simple["incertaine"] is False
    assert len(simple["demandes"]) == 1
    claire = decomposition(
        "Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ?"
    )
    assert claire["incertaine"] is False
    assert len(claire["demandes"]) == 2
    incertaine = decomposition(
        "Quelle est la complexité de l'auto-attention et des couches récurrentes du modèle ?"
    )
    assert incertaine["incertaine"] is True
    assert "DECOMPOSITION_INCERTAINE" in incertaine["avertissement"]
    verifiee = {"mode": "tableau", "reponse": "valeur", "analyse": {"verifications": [{"statut": "verifiee"}]}}
    absente = {"mode": "texte", "reponse": "L'information est absente des documents.", "analyse": {"verifications": []}}
    complet = assembler("question", ["a", "b"], [verifiee, verifiee], 0)
    assert complet["statut_composite"] == "VERIFIEE"
    partiel = assembler("question", ["a", "b"], [verifiee, absente], 0)
    assert partiel["statut_composite"] == "PARTIELLE"
    assert statut_global(["INSUFFICIENT_EVIDENCE", "INSUFFICIENT_EVIDENCE"]) == "INSUFFICIENT_EVIDENCE"
    mots = assembler(
        "question",
        ["a", "b"],
        [
            {"mode": "texte", "reponse": "BLEU et MatMul sont écrits ici sans preuve.", "analyse": {"verifications": []}},
            {"mode": "texte", "reponse": "V rejoint le MatMul dans cette phrase.", "analyse": {"verifications": []}},
        ],
        0,
    )
    assert mots["statut_composite"] == "INSUFFICIENT_EVIDENCE"


def test_citation():
    fiche = fiche_citation(
        {
            "statut": "verifiee",
            "detail": "valeur 512",
            "identifiant": "T3",
            "reference": {
                "document": "attention.pdf",
                "page": "9",
                "table_id": "table_3_page_9",
                "column_id": "d_model",
                "row_label": "base",
            },
        }
    )
    assert fiche["document"] == "attention.pdf"
    assert fiche["page"] == "9"
    assert fiche["table_id"] == "table_3_page_9"
    assert fiche["identifiant"] == "T3"
    assert fiche["statut_citation"] == "verifiee"
    brute = fiche_citation(
        {
            "document": "attention.pdf",
            "page": "4",
            "figure_id": "figure_2_left_page_4",
        }
    )
    assert brute["figure_id"] == "figure_2_left_page_4"
    texte = fiche_citation("Type : texte. Document : attention.pdf. Page : 8. Passage : 01c8ba65.")
    assert texte["document"] == "attention.pdf"
    assert texte["page"] == "8"
    assert texte["identifiant"] == "01c8ba65"


def test_service_factice():
    class FauxService:
        def executer(self, question, mode="rag", autoriser_repli=False, document_id=None):
            assert mode == "rag"
            assert autoriser_repli is False
            assert document_id == "attention.pdf"
            return {
                "question": question,
                "mode_requested": mode,
                "mode_executed": mode,
                "answer": "Réponse contrôlée.",
                "status": "VERIFIEE",
                "sources": [],
                "citations_verified": [],
                "tools_called": [],
                "warnings": [],
                "elapsed_seconds": 0.1,
            }

    resultat = traiter_question(FauxService(), "Quelle est la complexité ?", "RAG contrôlé")
    assert resultat["status"] == "VERIFIEE"
    assert resultat["mode_executed"] == "rag"

    class Agent:
        def executer(self, question, mode="rag", autoriser_repli=False, document_id=None):
            assert mode == "agent"
            assert autoriser_repli is False
            return {
                "question": question,
                "mode_requested": "agent",
                "mode_executed": "rag_controle_repli",
                "answer": "texte",
                "status": "INSUFFICIENT_EVIDENCE",
                "sources": [],
                "citations_verified": [],
                "tools_called": [],
                "warnings": ["RELI_RAG:ERREUR"],
                "elapsed_seconds": 1,
            }

    repli = traiter_question(Agent(), "Question ?", "Agent LangChain")
    assert repli["mode_executed"] == "rag_controle_repli"
    assert "RELI_RAG:ERREUR" in repli["warnings"]


def test_secret_et_ollama_absent():
    charger_environnement()
    secret = os_secret()
    message = message_sans_secret(Exception(f"echec connexion {secret}"))
    assert secret not in message
    assert "***" in message
    etat = etat_ollama("http://127.0.0.1:9/api/version")
    assert etat["disponible"] is False
    assert secret not in etat["detail"]


def os_secret() -> str:
    import os

    secret = os.environ.get("POSTGRES_PASSWORD", "")
    if not secret:
        raise AssertionError("mot de passe absent de l'environnement de test")
    return secret


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


if __name__ == "__main__":
    pages = test_catalogue()
    depot = RACINE / "data" / "staging" / "tests-interface"
    try:
        test_depot(depot)
        test_questions_composites()
        test_citation()
        test_service_factice()
        test_secret_et_ollama_absent()
    finally:
        if depot.exists():
            for chemin in depot.glob("*"):
                chemin.unlink()
            depot.rmdir()
    print(f"UNITAIRE_OK pages={pages}")
