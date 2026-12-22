"""Indexation textuelle isolée des PDF déposés.

Les vecteurs vont dans une collection PGVector distincte des cinq index
historiques. Un document indexé ici n'est pas validé pour ses tableaux
ni pour ses figures, et les preuves d'attention.pdf ne lui sont pas appliquées.
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.vector_stores import FilterOperator, MetadataFilter, MetadataFilters
from llama_index.vector_stores.postgres import PGVectorStore

from chunk_pdf import decouper_documents
from index_pdf import longueur_e5
from questions_composites import assembler, decomposition, marquer_incertitude
from read_pdf import charger_documents
from reglages import (
    DIMENSIONS,
    LIMITE_TOKENS,
    RACINE,
    charger_environnement,
    message_sans_secret,
)
from reponse_structuree import en_francais

DOCUMENT_REFERENCE = "attention.pdf"
NOM_COLLECTION = "maintidoc_documents_texte"
TABLE_COLLECTION = "data_maintidoc_documents_texte"
TAILLE_MAX_OCTETS = 20 * 1024 * 1024
PAGES_MAX = 40
CHUNKS_MAX = 120
NOMBRE_PASSAGES = 4
ETATS = {"EN_ATTENTE", "EN_COURS", "TEXTE_INDEXE", "ECHEC", "REJETE"}
AVERTISSEMENT_TEXTE = (
    "Seul le texte de ce document est indexé. "
    "Ses tableaux et ses figures ne sont pas validés."
)
MOTS_VIDES = {
    "avec", "dans", "des", "est", "les", "pour", "que", "qui", "une", "sur",
    "the", "and", "for", "from", "with", "this", "that", "what", "how", "which",
    "quel", "quelle", "quelles", "quels", "comment", "combien", "pourquoi",
    "does", "dans", "sont", "cette", "before", "after",
}


class RejetDocument(ValueError):
    """Le PDF ne peut pas entrer dans le registre interrogeable."""


def chemin_registre() -> Path:
    """Emplacement local du registre, remplaçable pendant les tests."""
    force = os.environ.get("MAINTIDOC_REGISTRE", "")
    if force:
        return Path(force)
    return RACINE / "data" / "registre" / "documents.json"


def chemin_documents() -> Path:
    """Dossier interne des PDF copiés, distinct du PDF historique."""
    force = os.environ.get("MAINTIDOC_DOCUMENTS", "")
    if force:
        return Path(force)
    return RACINE / "data" / "documents"


def empreinte_contenu(contenu: bytes) -> str:
    """Identifiant stable, calculé sur les octets du fichier."""
    return hashlib.sha256(contenu).hexdigest()


def _lire_registre() -> dict:
    chemin = chemin_registre()
    if not chemin.is_file():
        return {"documents": []}
    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"documents": []}
    if not isinstance(contenu, dict) or not isinstance(contenu.get("documents"), list):
        return {"documents": []}
    return contenu


def _ecrire_registre(registre: dict) -> None:
    chemin = chemin_registre()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(registre, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _fiche_vide(document_id: str, nom: str) -> dict:
    return {
        "document_id": document_id,
        "nom_original": nom,
        "empreinte": document_id,
        "chemin": str(chemin_documents() / f"{document_id}.pdf"),
        "pages": None,
        "etat": "EN_ATTENTE",
        "capacites": {"texte": False, "tableaux": False, "figures": False},
        "indexe_le": None,
        "erreur": "",
        "chunks": 0,
        "interrogeable": False,
        "collection": NOM_COLLECTION,
    }


def chercher_fiche(document_id: str) -> dict | None:
    """Retourne la fiche du registre, sans ouvrir les index historiques."""
    for fiche in _lire_registre()["documents"]:
        if fiche.get("document_id") == document_id:
            return fiche
    return None


def lister_fiches() -> list[dict]:
    """Liste les PDF du registre, du plus récent au plus ancien."""
    return list(reversed(_lire_registre()["documents"]))


def _enregistrer_fiche(fiche: dict) -> dict:
    registre = _lire_registre()
    documents = [
        courant
        for courant in registre["documents"]
        if courant.get("document_id") != fiche["document_id"]
    ]
    documents.append(fiche)
    registre["documents"] = documents
    _ecrire_registre(registre)
    return fiche


def document_attention() -> dict:
    """Décrit le document historique, validé en dehors de cette collection."""
    return {
        "document_id": DOCUMENT_REFERENCE,
        "nom_original": DOCUMENT_REFERENCE,
        "empreinte": "",
        "etat": "VALIDE_HISTORIQUE",
        "interrogeable": True,
        "agent": True,
        "capacites": {"texte": True, "tableaux": True, "figures": True},
        "limite": "Table 2 reste REVIEW_REQUIRED.",
    }


def documents_interrogeables() -> list[dict]:
    """Documents qu'une question a le droit de viser."""
    disponibles = [document_attention()]
    for fiche in lister_fiches():
        if fiche.get("etat") == "TEXTE_INDEXE" and fiche.get("interrogeable"):
            disponibles.append(
                {
                    "document_id": fiche["document_id"],
                    "nom_original": fiche.get("nom_original") or fiche["document_id"],
                    "empreinte": fiche.get("empreinte") or "",
                    "etat": fiche["etat"],
                    "interrogeable": True,
                    "agent": False,
                    "capacites": {"texte": True, "tableaux": False, "figures": False},
                    "limite": AVERTISSEMENT_TEXTE,
                }
            )
    return disponibles


def agent_autorise(document_id: str | None) -> bool:
    """L'agent actuel ne sait pas limiter ses outils à un nouveau document."""
    return not document_id or document_id == DOCUMENT_REFERENCE


def inscrire_depot(nom: str, contenu: bytes) -> dict:
    """Copie un PDF contrôlé et l'inscrit en attente, sans l'indexer."""
    from consultation_documents import controler_pdf

    motif = controler_pdf(nom, contenu)
    if motif:
        raise RejetDocument(motif)
    document_id = empreinte_contenu(contenu)
    existante = chercher_fiche(document_id)
    if existante and existante.get("etat") in {"EN_ATTENTE", "EN_COURS", "TEXTE_INDEXE", "ECHEC", "REJETE"}:
        existante["deja_present"] = True
        return existante
    dossier = chemin_documents()
    dossier.mkdir(parents=True, exist_ok=True)
    destination = (dossier / f"{document_id}.pdf").resolve()
    if dossier.resolve() != destination.parent:
        raise RejetDocument("Le chemin interne est refusé.")
    if not destination.exists():
        destination.write_bytes(contenu)
    elif destination.read_bytes() != contenu:
        raise RejetDocument("Un autre contenu occupe déjà cet identifiant.")
    fiche = _fiche_vide(document_id, Path(nom).name)
    fiche["chemin"] = str(destination)
    fiche["deja_present"] = False
    return _enregistrer_fiche(fiche)


def _ouvrir_pdf(chemin: Path) -> int:
    """Vérifie qu'un PDF s'ouvre et contient du texte, puis retourne ses pages."""
    import pymupdf

    try:
        document = pymupdf.open(chemin)
    except Exception as exc:
        raise RejetDocument(f"PDF illisible : {message_sans_secret(exc)}") from exc
    try:
        pages = int(document.page_count)
        if pages < 1:
            raise RejetDocument("Le PDF ne contient aucune page.")
        if pages > PAGES_MAX:
            raise RejetDocument(f"Le PDF dépasse {PAGES_MAX} pages.")
        texte = "".join(page.get_text() or "" for page in document)
    finally:
        document.close()
    if len(texte.split()) < 5:
        raise RejetDocument("Le PDF ne contient pas assez de texte extractible.")
    return pages


def creer_collection():
    """Ouvre uniquement la collection textuelle des nouveaux documents."""
    charger_environnement()
    return PGVectorStore.from_params(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        table_name=NOM_COLLECTION,
        embed_dim=DIMENSIONS,
        use_jsonb=True,
        perform_setup=True,
        indexed_metadata_keys={
            ("maintidoc_id", "text"),
            ("document_id", "text"),
            ("page_label", "text"),
            ("chunk_id", "text"),
            ("statut", "text"),
        },
    )


def _connexion():
    import psycopg2

    charger_environnement()
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )


def compter_vecteurs(document_id: str | None = None) -> dict:
    """Compte les vecteurs de la nouvelle collection, pas ceux des index historiques."""
    connexion = _connexion()
    try:
        with connexion.cursor() as curseur:
            curseur.execute("SELECT to_regclass(%s)", (TABLE_COLLECTION,))
            if curseur.fetchone()[0] is None:
                return {"total": 0, "document": 0, "dimension": None}
            if document_id:
                curseur.execute(
                    f"""
                    SELECT COUNT(*), MIN(vector_dims(embedding)), COUNT(DISTINCT node_id)
                    FROM {TABLE_COLLECTION}
                    WHERE metadata_->>'maintidoc_id' = %s
                    """,
                    (document_id,),
                )
                total, dimension, distincts = curseur.fetchone()
                return {"total": int(total), "document": int(total), "distincts": int(distincts), "dimension": dimension}
            curseur.execute(
                f"SELECT COUNT(*), MIN(vector_dims(embedding)) FROM {TABLE_COLLECTION}"
            )
            total, dimension = curseur.fetchone()
            return {"total": int(total), "document": int(total), "dimension": dimension}
    finally:
        connexion.close()


def supprimer_vecteurs(document_id: str) -> None:
    """Retire les vecteurs d'un document de la collection isolée."""
    creer_collection()
    connexion = _connexion()
    try:
        with connexion.cursor() as curseur:
            curseur.execute("SELECT to_regclass(%s)", (TABLE_COLLECTION,))
            if curseur.fetchone()[0] is None:
                return
            curseur.execute(
                f"DELETE FROM {TABLE_COLLECTION} WHERE metadata_->>'maintidoc_id' = %s",
                (document_id,),
            )
        connexion.commit()
    finally:
        connexion.close()


def _preparer_chunks(chunks, document_id: str, nom: str, modele) -> None:
    tokenizer = modele._model.tokenizer
    for rang, noeud in enumerate(chunks, start=1):
        page = str(noeud.metadata.get("page_label") or "")
        texte = noeud.text or ""
        if longueur_e5(tokenizer, texte) > LIMITE_TOKENS:
            raise RejetDocument(
                f"Le passage de la page {page or '?'} dépasse {LIMITE_TOKENS} tokens E5."
            )
        chunk_id = hashlib.sha256(f"{document_id}|{page}|{rang}|{texte}".encode("utf-8")).hexdigest()
        noeud.id_ = chunk_id
        # LlamaIndex réécrit metadata.document_id avec son identifiant interne.
        # maintidoc_id reste l'identifiant stable du registre.
        noeud.metadata["maintidoc_id"] = document_id
        noeud.metadata["document_id"] = document_id
        noeud.metadata["chunk_id"] = chunk_id
        noeud.metadata["statut"] = "texte_indexe"
        noeud.metadata["file_name"] = nom
        noeud.metadata["page_label"] = page
        cles = list(noeud.metadata.keys())
        noeud.excluded_embed_metadata_keys = cles
        noeud.excluded_llm_metadata_keys = cles


def indexer_texte(document_id: str, modele, forcer: bool = False, apres_chunk=None) -> dict:
    """Indexe le texte d'un document inscrit. L'échec ne le laisse pas interrogeable."""
    fiche = chercher_fiche(document_id)
    if fiche is None:
        raise RejetDocument("Ce document n'est pas dans le registre.")
    if (
        not forcer
        and fiche.get("etat") == "TEXTE_INDEXE"
        and fiche.get("empreinte") == document_id
        and fiche.get("interrogeable")
    ):
        fiche["deja_indexe"] = True
        return fiche
    chemin = Path(fiche["chemin"])
    if not chemin.is_file():
        fiche["etat"] = "ECHEC"
        fiche["interrogeable"] = False
        fiche["erreur"] = "Le fichier interne est absent."
        return _enregistrer_fiche(fiche)
    try:
        pages = _ouvrir_pdf(chemin)
        documents = charger_documents(chemin)
        chunks = decouper_documents(documents)
        if not chunks:
            raise RejetDocument("Aucun passage textuel n'a été produit.")
        if len(chunks) > CHUNKS_MAX:
            raise RejetDocument(f"Le découpage dépasse {CHUNKS_MAX} passages.")
        _preparer_chunks(chunks, document_id, fiche["nom_original"], modele)
    except RejetDocument as exc:
        fiche["etat"] = "REJETE"
        fiche["interrogeable"] = False
        fiche["erreur"] = str(exc)
        fiche["chunks"] = 0
        return _enregistrer_fiche(fiche)

    fiche["etat"] = "EN_COURS"
    fiche["interrogeable"] = False
    fiche["erreur"] = ""
    fiche["pages"] = pages
    _enregistrer_fiche(fiche)
    try:
        supprimer_vecteurs(document_id)
        magasin = creer_collection()
        index = VectorStoreIndex(
            [],
            storage_context=StorageContext.from_defaults(vector_store=magasin),
            embed_model=modele,
        )
        for rang, noeud in enumerate(chunks):
            index.insert_nodes([noeud])
            if apres_chunk is not None:
                apres_chunk(rang)
        compte = compter_vecteurs(document_id)
        if compte["document"] != len(chunks) or compte["distincts"] != len(chunks):
            raise RuntimeError("Le nombre de vecteurs publié ne correspond pas aux passages.")
        if compte["dimension"] != DIMENSIONS:
            raise RuntimeError(f"Dimension inattendue : {compte['dimension']}.")
        _retablir_document_id(document_id)
    except Exception as exc:
        try:
            supprimer_vecteurs(document_id)
        except Exception:
            pass
        fiche["etat"] = "ECHEC"
        fiche["interrogeable"] = False
        fiche["chunks"] = 0
        fiche["erreur"] = message_sans_secret(exc)
        fiche["capacites"] = {"texte": False, "tableaux": False, "figures": False}
        return _enregistrer_fiche(fiche)

    fiche["etat"] = "TEXTE_INDEXE"
    fiche["interrogeable"] = True
    fiche["chunks"] = len(chunks)
    fiche["erreur"] = ""
    fiche["indexe_le"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    fiche["capacites"] = {"texte": True, "tableaux": False, "figures": False}
    fiche["deja_indexe"] = False
    return _enregistrer_fiche(fiche)


def _termes(question: str) -> list[str]:
    """Retient les termes discriminants. Un code chiffré garde son trait d'union."""
    termes = []
    for terme in re.findall(r"[a-z0-9à-ÿ]+(?:-[a-z0-9à-ÿ]+)*", question.lower()):
        morceaux = [terme] if any(caractere.isdigit() for caractere in terme) else terme.split("-")
        for morceau in morceaux:
            if morceau in MOTS_VIDES:
                continue
            if len(morceau) >= 4 or any(caractere.isdigit() for caractere in morceau):
                termes.append(morceau)
    return termes


def _retablir_document_id(document_id: str) -> None:
    """Remet l'identifiant stable dans les métadonnées après l'écriture LlamaIndex."""
    connexion = _connexion()
    try:
        with connexion.cursor() as curseur:
            curseur.execute(
                f"""
                UPDATE {TABLE_COLLECTION}
                SET metadata_ = jsonb_set(metadata_, '{{document_id}}', to_jsonb(%s::text), true)
                WHERE metadata_->>'maintidoc_id' = %s
                """,
                (document_id, document_id),
            )
        connexion.commit()
    finally:
        connexion.close()


def _rechercher_passages(question: str, modele, document_id: str) -> list[dict]:
    magasin = creer_collection()
    index = VectorStoreIndex.from_vector_store(vector_store=magasin, embed_model=modele)
    filtres = MetadataFilters(
        filters=[
            MetadataFilter(key="maintidoc_id", value=document_id, operator=FilterOperator.EQ),
            MetadataFilter(key="statut", value="texte_indexe", operator=FilterOperator.EQ),
        ]
    )
    trouvailles = index.as_retriever(
        similarity_top_k=NOMBRE_PASSAGES,
        filters=filtres,
    ).retrieve(question)
    passages = []
    for trouvaille in trouvailles:
        meta = trouvaille.node.metadata or {}
        identifiant = meta.get("maintidoc_id") or meta.get("document_id")
        if identifiant != document_id or meta.get("statut") != "texte_indexe":
            continue
        passages.append(
            {
                "texte": trouvaille.node.get_content() or trouvaille.node.text or "",
                "page": str(meta.get("page_label") or ""),
                "chunk_id": str(meta.get("chunk_id") or trouvaille.node.node_id),
                "document_id": document_id,
                "nom": str(meta.get("file_name") or ""),
                "score": trouvaille.score,
            }
        )
    return passages


def _couverture(passage: dict, termes: list[str]) -> int:
    texte = passage["texte"].lower()
    return sum(terme in texte for terme in termes)


def _resultat_texte(reponse: str, verifications: list[dict], duree: float) -> dict:
    return {
        "mode": "texte_isole",
        "preparation": {
            "besoin": "texte",
            "sources": [],
            "tableaux_refuses": [],
            "avertissements": [AVERTISSEMENT_TEXTE],
        },
        "budget": {"retenues": [], "ecartees": [], "tokens": 0, "budget": 0},
        "reponse": reponse,
        "analyse": {"verifications": verifications},
        "tokens_reels": 0,
        "duree_recherche": duree,
        "duree_generation": 0.0,
        "sous_demandes": [],
    }


def _citation(passage: dict, statut: str) -> dict:
    return {
        "identifiant": passage["chunk_id"],
        "affirmation": passage["texte"],
        "statut": statut,
        "reference": (
            f"Document : {passage['nom']}. Page : {passage['page']}. "
            f"Passage : {passage['chunk_id']}."
        ),
        "detail": "passage recopié intégralement depuis le document sélectionné",
        "document_id": passage["document_id"],
    }


def repondre_texte(question: str, modele, document_id: str) -> dict:
    """Répond par un passage exact du document choisi, ou refuse."""
    import time

    fiche = chercher_fiche(document_id)
    debut = time.perf_counter()
    if fiche is None or not (fiche.get("etat") == "TEXTE_INDEXE" and fiche.get("interrogeable")):
        etat = fiche.get("etat") if fiche else "absent"
        texte = (
            f"Ce document n'est pas interrogeable (état {etat})."
            if en_francais(question)
            else f"This document cannot be queried (state {etat})."
        )
        return _resultat_texte(texte, [], time.perf_counter() - debut)
    termes = _termes(question)
    passages = _rechercher_passages(question, modele, document_id) if termes else []
    duree = time.perf_counter() - debut
    if not termes or not passages:
        return _absence(question, duree)
    notes = [( _couverture(passage, termes), passage) for passage in passages]
    meilleur = max(note for note, _ in notes)
    if meilleur < min(2, len(termes)):
        return _absence(question, duree)
    retenus = [passage for note, passage in notes if note == meilleur]
    if len(retenus) == 1:
        passage = retenus[0]
        intro = (
            f"Document {passage['nom']}, page {passage['page']}. {AVERTISSEMENT_TEXTE}"
            if en_francais(question)
            else f"Document {passage['nom']}, page {passage['page']}. Only indexed text is available. Tables and figures are not validated."
        )
        return _resultat_texte(f"{intro}\n{passage['texte']}", [_citation(passage, "verifiee")], duree)
    lignes = [
        "Plusieurs passages du document correspondent. Aucun n'est choisi à la place d'un autre."
        if en_francais(question)
        else "Several passages match. None is selected in place of another."
    ]
    verifications = []
    for passage in retenus:
        lignes.append(f"Page {passage['page']} : {passage['texte']}")
        verifications.append(_citation(passage, "ambiguite"))
    resultat = _resultat_texte("\n".join(lignes), verifications, duree)
    resultat["mode"] = "ambigu"
    return resultat


def _absence(question: str, duree: float) -> dict:
    texte = (
        "L'information est absente du document sélectionné."
        if en_francais(question)
        else "The information is absent from the selected document."
    )
    return _resultat_texte(texte, [], duree)


def repondre_document(question: str, modele, document_id: str) -> dict:
    """Traite un nouveau document, y compris ses sous-demandes claires."""
    if document_id == DOCUMENT_REFERENCE:
        raise RejetDocument("Le document historique ne passe pas par cette collection.")
    analyse = decomposition(question)
    if not analyse["incertaine"] and len(analyse["demandes"]) >= 2:
        resultats = [repondre_texte(demande, modele, document_id) for demande in analyse["demandes"]]
        return assembler(question, analyse["demandes"], resultats, 0)
    return marquer_incertitude(repondre_texte(question, modele, document_id), analyse)
