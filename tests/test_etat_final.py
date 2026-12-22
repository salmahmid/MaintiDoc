"""Contrôle final en lecture des index historiques et des preuves structurées."""

import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from consultation_documents import etat_index  # noqa: E402
from ingestion_texte import TABLE_COLLECTION, compter_vecteurs  # noqa: E402
from lire_tableaux import chercher_cellules  # noqa: E402
from questions_composites import decomposition  # noqa: E402
from rag_multimodal import repondre  # noqa: E402
from reglages import charger_environnement, message_sans_secret  # noqa: E402
from service_maintidoc import Service  # noqa: E402

ATTENDU = {
    "data_chunks": 25,
    "data_maintidoc_table_embeddings": 24,
    "data_maintidoc_image_embeddings": 3,
    "data_maintidoc_figure_text_embeddings": 3,
    "data_maintidoc_figure_description_embeddings": 7,
}


def compte_table_2() -> int:
    import psycopg2

    charger_environnement()
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            curseur.execute(
                """
                SELECT COUNT(*)
                FROM data_maintidoc_table_embeddings
                WHERE metadata_->>'table_id' LIKE 'table_2%'
                """
            )
            return int(curseur.fetchone()[0])
    finally:
        connexion.close()


def secret_present() -> bool:
    charger_environnement()
    secret = os.environ.get("POSTGRES_PASSWORD", "")
    if not secret:
        raise AssertionError("mot de passe absent")
    ignores = {".venv", ".git"}
    suffixes = {".py", ".md", ".json", ".jsonl", ".yml", ".yaml", ".toml", ".sql", ".txt", ".example"}
    for chemin in RACINE.rglob("*"):
        if not chemin.is_file() or chemin.suffix not in suffixes:
            continue
        if ignores.intersection(chemin.parts) or chemin.name == ".env":
            continue
        if secret in chemin.read_text(encoding="utf-8", errors="ignore"):
            print("SECRET_TROUVE", chemin.relative_to(RACINE))
            return True
    return False


def test() -> None:
    avant = etat_index()
    print("INDEX", avant["disponible"], avant["comptes"])
    assert avant["comptes"] == ATTENDU
    table_2 = compte_table_2()
    print("TABLE2_VECTEURS", table_2)
    assert table_2 == 0
    multi = compter_vecteurs()
    print("COLLECTION_TEXTE", multi["total"], "TABLE", TABLE_COLLECTION)

    cellule = chercher_cellules("What is the per-layer complexity of self-attention?")
    assert cellule["statut"] == "unique"
    assert "n^{2}" in cellule["lecture"]["valeur"] or "n^2" in cellule["lecture"]["valeur"]
    bleu = chercher_cellules("Quel est le BLEU du modèle base ?")
    assert bleu["statut"] == "unique"
    assert bleu["lecture"]["valeur"] == "25.8"
    print("CELLULES_OK", cellule["lecture"]["valeur"], bleu["lecture"]["valeur"])

    question = "Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ?"
    assert len(decomposition(question)["demandes"]) == 2
    resultat = repondre(question, None, set(), 0)
    print("COMPOSITE", resultat["statut_composite"], [element["status"] for element in resultat["sous_demandes"]])
    assert resultat["statut_composite"] == "VERIFIEE"
    assert "25.8" in resultat["reponse"]
    assert "MatMul supérieur" in resultat["reponse"]

    service = Service()
    table = service.executer("What BLEU score does Table 2 report for Transformer (big)?")
    print("TABLE2_STATUT", table["status"], "SCORE", "28.4" in table["answer"])
    assert table["status"] == "INSUFFICIENT_EVIDENCE"
    assert "28.4" not in table["answer"]
    assert "REVIEW_REQUIRED" in table["answer"]

    try:
        import psycopg2

        psycopg2.connect(host="127.0.0.1", port=1, dbname="maintidoc", user="maintidoc", password="x", connect_timeout=2)
        raise AssertionError("le port fermé a répondu")
    except Exception as exc:
        message = message_sans_secret(exc)
        assert os.environ["POSTGRES_PASSWORD"] not in message
        print("POSTGRES_FERME", type(exc).__name__)

    apres = etat_index()["comptes"]
    print("INDEX_APRES", apres)
    assert apres == ATTENDU
    assert secret_present() is False
    print("ETAT_FINAL_OK")


if __name__ == "__main__":
    test()
