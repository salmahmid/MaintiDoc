"""Indexation textuelle isolée et questions sur un PDF synthétique."""

import hashlib
import os
import sys
from pathlib import Path

import pymupdf

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from consultation_documents import etat_index  # noqa: E402
from ingestion_texte import (  # noqa: E402
    DOCUMENT_REFERENCE,
    TABLE_COLLECTION,
    RejetDocument,
    _connexion,
    compter_vecteurs,
    indexer_texte,
    inscrire_depot,
    repondre_document,
    supprimer_vecteurs,
)
from reglages import creer_modele  # noqa: E402


def retirer_essais() -> None:
    """Retire seulement les vecteurs de test de la collection isolée."""
    connexion = _connexion()
    try:
        with connexion.cursor() as curseur:
            curseur.execute("SELECT to_regclass(%s)", (TABLE_COLLECTION,))
            if curseur.fetchone()[0] is None:
                return
            curseur.execute(
                f"""
                DELETE FROM {TABLE_COLLECTION}
                WHERE metadata_->>'maintidoc_id' IS NULL
                   OR metadata_->>'file_name' IN ('notice-pompe.pdf', 'notice-ventilateur.pdf', 'faux.pdf', 'vide.pdf')
                """
            )
        connexion.commit()
    finally:
        connexion.close()


def ecrire_pdf(chemin: Path, pages: list[str]) -> None:
    document = pymupdf.open()
    for texte in pages:
        page = document.new_page()
        page.insert_text((72, 72), texte, fontsize=12)
    document.save(chemin)
    document.close()


def test() -> None:
    dossier = RACINE / "data" / "tests-ingestion"
    dossier.mkdir(parents=True, exist_ok=True)
    for chemin in dossier.glob("*"):
        if chemin.is_file():
            chemin.unlink()
    os.environ["MAINTIDOC_REGISTRE"] = str(dossier / "registre.json")
    os.environ["MAINTIDOC_DOCUMENTS"] = str(dossier / "documents")
    retirer_essais()
    avant = etat_index()
    pdf_avant = hashlib.sha256((RACINE / "data" / "attention.pdf").read_bytes()).hexdigest()
    manifeste_avant = hashlib.sha256(
        (RACINE / "data" / "extracted" / "manifest.json").read_bytes()
    ).hexdigest()
    print("INDEX_AVANT", avant["comptes"])

    try:
        inscrire_depot("note.txt", b"%PDF-1.4\nbonjour le test")
        raise AssertionError("un fichier texte a été accepté")
    except RejetDocument:
        print("REJET_TYPE_OK")

    faux = dossier / "faux.pdf"
    faux.write_bytes(b"%PDF-1.4\nceci n'est pas un vrai document PDF exploitable\n")
    fiche_faux = inscrire_depot("faux.pdf", faux.read_bytes())
    vide = dossier / "vide.pdf"
    document_vide = pymupdf.open()
    document_vide.new_page()
    document_vide.save(vide)
    document_vide.close()
    fiche_vide = inscrire_depot("vide.pdf", vide.read_bytes())

    pompe = dossier / "pompe.pdf"
    ecrire_pdf(
        pompe,
        [
            "Le code de la pompe P-17 est AX-440.",
            "Le voyant de la pompe P-17 clignote trois fois avant l'arrêt.",
            "Cette notice de test décrit uniquement la pompe du banc de maintenance.",
        ],
    )
    ventilateur = dossier / "ventilateur.pdf"
    ecrire_pdf(
        ventilateur,
        ["Le code du ventilateur V-8 est BR-220. Ce ventilateur appartient au banc voisin."],
    )
    fiche_pompe = inscrire_depot("notice-pompe.pdf", pompe.read_bytes())
    fiche_ventilateur = inscrire_depot("notice-ventilateur.pdf", ventilateur.read_bytes())
    assert fiche_pompe["etat"] == "EN_ATTENTE"
    assert fiche_pompe["interrogeable"] is False
    assert fiche_pompe["deja_present"] is False
    encore = inscrire_depot("notice-pompe.pdf", pompe.read_bytes())
    assert encore["deja_present"] is True
    assert encore["document_id"] == fiche_pompe["document_id"]

    modele = creer_modele()
    rejete_faux = indexer_texte(fiche_faux["document_id"], modele)
    rejete_vide = indexer_texte(fiche_vide["document_id"], modele)
    print("FAUX", rejete_faux["etat"], rejete_faux["erreur"])
    print("VIDE", rejete_vide["etat"], rejete_vide["erreur"])
    assert rejete_faux["etat"] == "REJETE"
    assert rejete_faux["interrogeable"] is False
    assert rejete_vide["etat"] == "REJETE"
    assert "texte" in rejete_vide["erreur"].lower()

    def interrompre(rang: int) -> None:
        if rang == 0:
            raise RuntimeError("interruption contrôlée")

    echec = indexer_texte(fiche_pompe["document_id"], modele, apres_chunk=interrompre)
    compte_echec = compter_vecteurs(fiche_pompe["document_id"])
    print("ECHEC", echec["etat"], echec["interrogeable"], compte_echec)
    assert echec["etat"] == "ECHEC"
    assert echec["interrogeable"] is False
    assert compte_echec["document"] == 0

    indexe = indexer_texte(fiche_pompe["document_id"], modele)
    compte = compter_vecteurs(fiche_pompe["document_id"])
    print("INDEXE", indexe["etat"], indexe["chunks"], compte)
    assert indexe["etat"] == "TEXTE_INDEXE"
    assert indexe["interrogeable"] is True
    assert indexe["capacites"] == {"texte": True, "tableaux": False, "figures": False}
    assert compte["document"] == indexe["chunks"]
    assert compte["distincts"] == indexe["chunks"]
    assert compte["dimension"] == 384

    deja = indexer_texte(fiche_pompe["document_id"], modele)
    assert deja.get("deja_indexe") is True
    assert compter_vecteurs(fiche_pompe["document_id"])["document"] == compte["document"]
    print("DEJA_INDEXE_OK")

    force = indexer_texte(fiche_pompe["document_id"], modele, forcer=True)
    compte_force = compter_vecteurs(fiche_pompe["document_id"])
    print("REINDEX", force["chunks"], compte_force)
    assert force["etat"] == "TEXTE_INDEXE"
    assert compte_force["document"] == force["chunks"]
    assert compte_force["distincts"] == force["chunks"]

    index_ventilateur = indexer_texte(fiche_ventilateur["document_id"], modele)
    assert index_ventilateur["etat"] == "TEXTE_INDEXE"

    code = repondre_document(
        "Quel est le code de la pompe P-17 ?",
        modele,
        fiche_pompe["document_id"],
    )
    print("CODE", code["reponse"][:220].replace("\n", " "))
    assert "AX-440" in code["reponse"]
    assert "BR-220" not in code["reponse"]
    assert code["analyse"]["verifications"][0]["statut"] == "verifiee"
    assert "Page : 1" in code["analyse"]["verifications"][0]["reference"]
    assert code["analyse"]["verifications"][0]["document_id"] == fiche_pompe["document_id"]
    assert "notice-pompe.pdf" in code["analyse"]["verifications"][0]["reference"]

    autre = repondre_document(
        "Quel est le code de la pompe P-17 ?",
        modele,
        fiche_ventilateur["document_id"],
    )
    print("ISOLEMENT", autre["reponse"][:180].replace("\n", " "))
    assert "AX-440" not in autre["reponse"]
    assert "absente" in autre["reponse"].lower()

    hors = repondre_document(
        "Quelle est la température de l'huile du réducteur R-99 ?",
        modele,
        fiche_pompe["document_id"],
    )
    print("HORS", hors["reponse"][:180].replace("\n", " "))
    assert "absente" in hors["reponse"].lower()
    assert "25.8" not in hors["reponse"]

    bleu = repondre_document(
        "Quel est le BLEU du modèle base ?",
        modele,
        fiche_pompe["document_id"],
    )
    print("BLEU_NON_APPLIQUE", bleu["reponse"][:180].replace("\n", " "))
    assert "25.8" not in bleu["reponse"]
    assert "MatMul" not in bleu["reponse"]

    complet = repondre_document(
        "Quel est le code de la pompe P-17 et combien de fois le voyant clignote-t-il ?",
        modele,
        fiche_pompe["document_id"],
    )
    print("COMPOSITE_COMPLET", complet["statut_composite"], [e["status"] for e in complet["sous_demandes"]])
    assert complet["statut_composite"] == "VERIFIEE"
    assert [element["status"] for element in complet["sous_demandes"]] == ["VERIFIEE", "VERIFIEE"]
    assert "AX-440" in complet["reponse"]
    assert "trois" in complet["reponse"]
    assert "Page : 1" in complet["reponse"] or any(
        "Page : 1" in str(preuve.get("reference"))
        for preuve in complet["analyse"]["verifications"]
    )
    assert any("Page : 2" in str(preuve.get("reference")) for preuve in complet["analyse"]["verifications"])

    partiel = repondre_document(
        "Quel est le code de la pompe P-17 et quelle est la température de l'huile du réducteur R-99 ?",
        modele,
        fiche_pompe["document_id"],
    )
    print("COMPOSITE_PARTIEL", partiel["statut_composite"], [e["status"] for e in partiel["sous_demandes"]])
    assert partiel["statut_composite"] == "PARTIELLE"
    assert partiel["sous_demandes"][0]["status"] == "VERIFIEE"
    assert partiel["sous_demandes"][1]["status"] == "INSUFFICIENT_EVIDENCE"
    assert "AX-440" in partiel["reponse"]
    assert "absente" in partiel["sous_demandes"][1]["answer"].lower()
    assert "AX-440" not in partiel["sous_demandes"][1]["answer"]

    apres = etat_index()
    print("INDEX_APRES", apres["comptes"])
    assert avant["comptes"] == apres["comptes"]
    assert hashlib.sha256((RACINE / "data" / "attention.pdf").read_bytes()).hexdigest() == pdf_avant
    assert hashlib.sha256((RACINE / "data" / "extracted" / "manifest.json").read_bytes()).hexdigest() == manifeste_avant
    assert DOCUMENT_REFERENCE == "attention.pdf"
    print("INGESTION_OK")
    return fiche_pompe["document_id"], fiche_ventilateur["document_id"], fiche_faux["document_id"], fiche_vide["document_id"]


if __name__ == "__main__":
    import json

    try:
        test()
    finally:
        registre = Path(os.environ.get("MAINTIDOC_REGISTRE", ""))
        if registre.is_file():
            for fiche in json.loads(registre.read_text(encoding="utf-8")).get("documents", []):
                try:
                    supprimer_vecteurs(fiche["document_id"])
                except Exception as exc:
                    print("NETTOYAGE", type(exc).__name__)
        try:
            retirer_essais()
        except Exception as exc:
            print("NETTOYAGE_ESSAIS", type(exc).__name__)
        try:
            print("VECTEURS_COLLECTION", compter_vecteurs()["total"])
        except Exception as exc:
            print("COMPTE_FINAL", type(exc).__name__)
