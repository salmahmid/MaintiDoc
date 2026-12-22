"""Consultation des documents vérifiés et dépôt PDF en attente d'indexation.

Ce module ne charge pas les modèles, n'écrit dans aucun index
et n'autorise pas une question sur un PDF qui n'est pas encore validé.
"""

import json
import re
import time
from pathlib import Path

from reglages import RACINE, message_sans_secret

DOCUMENT_INDEXE = "attention.pdf"
STATUT_ATTENTE = "EN_ATTENTE_INDEXATION"
TAILLE_MAX_OCTETS = 20 * 1024 * 1024
DOSSIER_STAGING = RACINE / "data" / "staging" / "pdfs"
CHEMIN_MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
CHEMIN_LEGENDES = RACINE / "data" / "extracted" / "figures" / "figure_texts.json"
TABLES_INDEX = (
    "data_chunks",
    "data_maintidoc_table_embeddings",
    "data_maintidoc_image_embeddings",
    "data_maintidoc_figure_text_embeddings",
    "data_maintidoc_figure_description_embeddings",
)
URL_OLLAMA = "http://127.0.0.1:11434/api/version"


class RejetDepot(ValueError):
    """Le PDF proposé ne peut pas être déposé."""


def nombre_pages(chemin: Path) -> int:
    """Compte les pages d'un PDF local, sans l'indexer."""
    import pymupdf

    document = pymupdf.open(chemin)
    try:
        return int(document.page_count)
    finally:
        document.close()


def _lire_json(chemin: Path):
    """Lit un JSON validé déjà présent sur le disque."""
    return json.loads(chemin.read_text(encoding="utf-8"))


def catalogue_documents() -> dict:
    """Décrit les documents indexés et le statut de leurs éléments."""
    manifeste = _lire_json(CHEMIN_MANIFESTE)
    legendes = {
        element["figure_id"]: element
        for element in _lire_json(CHEMIN_LEGENDES)
    }
    document = manifeste["source_file"]
    chemin_pdf = RACINE / "data" / document
    figures = []
    tableaux = []
    for element in manifeste["elements"]:
        fiche = {
            "id": element["id"],
            "type": element["type"],
            "document": element.get("source_file") or document,
            "page": element.get("page"),
            "legende": element.get("caption") or "",
            "statut": element.get("status") or "",
            "statut_description": element.get("description_status") or "",
            "chemin": str((RACINE / element["path"]).resolve()) if element.get("path") else "",
            "apercu": str((RACINE / element["preview_path"]).resolve()) if element.get("preview_path") else "",
        }
        legende = legendes.get(element["id"])
        if legende:
            fiche["nom"] = legende.get("figure_name") or element["id"]
            fiche["legende"] = legende.get("caption") or fiche["legende"]
        else:
            fiche["nom"] = element["id"]
        if element["type"] == "figure":
            figures.append(fiche)
        else:
            tableaux.append(fiche)
    return {
        "document": document,
        "chemin": str(chemin_pdf),
        "pages": nombre_pages(chemin_pdf) if chemin_pdf.is_file() else None,
        "indexe": True,
        "interrogeable": True,
        "figures": figures,
        "tableaux_valides": [tableau for tableau in tableaux if tableau["statut"] == "VALIDATED"],
        "tableaux_en_attente": [tableau for tableau in tableaux if tableau["statut"] != "VALIDATED"],
    }


def nom_securise(nom: str) -> str:
    """Réduit un nom de fichier à un PDF sans chemin ni caractère ambigu."""
    base = Path(str(nom).replace("\x00", "")).name
    radical = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(base).stem).strip("._-")
    radical = (radical or "document")[:60]
    return f"{radical}.pdf"


def controler_pdf(nom: str, contenu: bytes) -> str | None:
    """Vérifie le type et la taille. Retourne le motif de rejet, ou None."""
    if Path(str(nom).replace("\x00", "")).suffix.lower() != ".pdf":
        return "Seuls les fichiers PDF sont acceptés."
    if not contenu.startswith(b"%PDF"):
        return "Le contenu ne commence pas par un en-tête PDF."
    if len(contenu) > TAILLE_MAX_OCTETS:
        return "Le fichier dépasse 20 Mo."
    if len(contenu) < 8:
        return "Le fichier PDF est vide ou tronqué."
    return None


def _destination(dossier: Path, nom: str) -> Path:
    """Choisit un chemin dans le dépôt, sans écraser un fichier existant."""
    dossier.mkdir(parents=True, exist_ok=True)
    racine = dossier.resolve()
    cible = (dossier / nom_securise(nom)).resolve()
    if racine != cible.parent:
        raise RejetDepot("Le nom de fichier est refusé.")
    if not cible.exists():
        return cible
    horodatage = time.strftime("%Y%m%d%H%M%S")
    alternative = (dossier / f"{cible.stem}-{horodatage}.pdf").resolve()
    if racine != alternative.parent or alternative.exists():
        raise RejetDepot("Un fichier porte déjà ce nom. Choisissez un autre nom.")
    return alternative


def enregistrer_pdf(nom: str, contenu: bytes, dossier: Path | None = None) -> dict:
    """Enregistre un PDF en attente, sans l'ajouter aux index."""
    motif = controler_pdf(nom, contenu)
    if motif:
        raise RejetDepot(motif)
    destination = _destination(dossier or DOSSIER_STAGING, nom)
    destination.write_bytes(contenu)
    fiche = {
        "nom": destination.name,
        "nom_original": Path(str(nom).replace("\x00", "")).name,
        "taille_octets": len(contenu),
        "statut": STATUT_ATTENTE,
        "indexe": False,
        "interrogeable": False,
        "pipeline": "non_branche",
        "document_interrogeable": DOCUMENT_INDEXE,
        "depose_le": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    destination.with_suffix(".json").write_text(
        json.dumps(fiche, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return fiche


def pdfs_en_attente(dossier: Path | None = None) -> list[dict]:
    """Liste les PDF déposés qui ne sont ni indexés ni interrogeables."""
    racine = dossier or DOSSIER_STAGING
    if not racine.is_dir():
        return []
    fiches = []
    for chemin in sorted(racine.glob("*.json")):
        try:
            fiche = json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(fiche, dict):
            fiche["statut"] = STATUT_ATTENTE
            fiche["indexe"] = False
            fiche["interrogeable"] = False
            fiches.append(fiche)
    return fiches


def normaliser_reference(reference) -> dict:
    """Ramène une référence texte ou structurée à des champs affichables."""
    if isinstance(reference, dict):
        champs = {cle: valeur for cle, valeur in reference.items() if valeur not in (None, "")}
    elif isinstance(reference, str) and reference.strip():
        champs = {}
        for morceau in reference.split(". "):
            if " : " not in morceau:
                continue
            cle, valeur = morceau.split(" : ", 1)
            champs[cle.strip().lower()] = valeur.strip().rstrip(".")
        correspondances = {
            "document": "document",
            "page": "page",
            "figure": "figure_id",
            "tableau": "table_number",
            "ligne": "row_id",
            "passage": "identifiant",
            "partie": "partie",
            "type": "type_source",
        }
        champs = {
            correspondances[cle]: valeur
            for cle, valeur in champs.items()
            if cle in correspondances and valeur
        }
    else:
        champs = {}
    if champs.get("source_file") and not champs.get("document"):
        champs["document"] = champs["source_file"]
    return champs


def identifiant_source(champs: dict, citation: dict | None = None) -> str:
    """Choisit l'identifiant le plus précis disponible."""
    if isinstance(citation, dict) and citation.get("identifiant"):
        return str(citation["identifiant"])
    for cle in ("identifiant", "passage_id", "row_id", "figure_id", "table_id"):
        if champs.get(cle):
            return str(champs[cle])
    if champs.get("row_label") and champs.get("column_id"):
        return f"{champs['row_label']} / {champs['column_id']}"
    return ""


def fiche_citation(citation) -> dict:
    """Prépare l'affichage d'une citation et de son statut réel."""
    if isinstance(citation, dict) and isinstance(citation.get("reference"), (dict, str)):
        champs = normaliser_reference(citation.get("reference"))
        statut = str(citation.get("statut") or "")
        detail = str(citation.get("detail") or "")
    elif isinstance(citation, dict):
        champs = normaliser_reference(citation)
        statut = str(citation.get("statut") or "")
        detail = str(citation.get("detail") or "")
    else:
        champs = normaliser_reference(citation)
        statut = ""
        detail = ""
    return {
        "document": str(champs.get("document") or ""),
        "page": str(champs.get("page") or ""),
        "figure_id": str(champs.get("figure_id") or ""),
        "table_id": str(champs.get("table_id") or ""),
        "table_number": str(champs.get("table_number") or ""),
        "identifiant": identifiant_source(champs, citation if isinstance(citation, dict) else None),
        "statut_citation": statut,
        "detail": detail,
        "statut_validation": str(champs.get("statut_validation") or ""),
    }


def traiter_question(service, question: str, mode_libelle: str, document_id: str | None = None) -> dict:
    """Appelle le service existant pour le document choisi."""
    from ingestion_texte import DOCUMENT_REFERENCE

    mode = "agent" if mode_libelle == "Agent LangChain" else "rag"
    try:
        resultat = service.executer(
            question,
            mode,
            autoriser_repli=False,
            document_id=document_id or DOCUMENT_REFERENCE,
        )
    except Exception as exc:
        from service_maintidoc import resultat_service

        resultat = resultat_service(
            question,
            mode,
            mode,
            f"Erreur de l'interface : {message_sans_secret(exc)}",
            "ERREUR",
            [],
            [],
            [],
            ["ERREUR_EXECUTION"],
            0.0,
        )
    return dict(resultat)


def etat_ollama(url: str = URL_OLLAMA) -> dict:
    """Contrôle la présence d'Ollama sans générer de texte."""
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=3) as reponse:
            return {"disponible": reponse.status == 200, "detail": "Ollama répond."}
    except Exception as exc:
        return {"disponible": False, "detail": message_sans_secret(exc)}


def etat_index() -> dict:
    """Compte les cinq index en lecture seule."""
    try:
        from index_tables import compter_lignes
        from reglages import charger_environnement

        charger_environnement()
        comptes = {table: int(compter_lignes(table)) for table in TABLES_INDEX}
        return {"disponible": True, "comptes": comptes, "detail": ""}
    except Exception as exc:
        return {"disponible": False, "comptes": {}, "detail": message_sans_secret(exc)}
