"""RAG textuel : trois passages PGVector, puis une réponse locale via Ollama."""

import json
import sys
import time
import urllib.request
from urllib.error import URLError

from llama_index.core import VectorStoreIndex

from read_pdf import charger_documents, CHEMIN_PDF
from reglages import (
    charger_environnement,
    creer_magasin,
    creer_modele,
    message_sans_secret,
)

MODELE_OLLAMA = "qwen2.5:3b"
URL_OLLAMA = "http://127.0.0.1:11434/api/chat"
NOMBRE_PASSAGES = 3

CONSIGNE = """Tu es l'assistant documentaire MaintiDoc.
Réponds uniquement à partir des passages fournis.
Si ces passages ne contiennent pas la réponse, dis clairement que l'information est insuffisante dans les documents.
N'invente aucun fait, numéro, page ou citation.
Les seules pages que tu peux mentionner sont celles indiquées devant les passages.
Réponds dans la langue de la question, de façon concise."""


def pages_du_pdf() -> set[str]:
    """Numéros de page réellement présents dans le PDF."""
    documents = charger_documents(CHEMIN_PDF)
    return {str(document.metadata.get("page_label")) for document in documents}


def recuperer_passages(question: str, modele_embeddings, pages_valides: set[str]):
    """Récupère les trois passages les plus proches et leurs références réelles."""
    index = VectorStoreIndex.from_vector_store(
        vector_store=creer_magasin(),
        embed_model=modele_embeddings,
    )
    resultats = index.as_retriever(similarity_top_k=NOMBRE_PASSAGES).retrieve(question)
    passages = []
    for rang, resultat in enumerate(resultats, start=1):
        metadonnees = resultat.node.metadata
        page = str(metadonnees.get("page_label", "inconnue"))
        if page not in pages_valides:
            raise RuntimeError(f"Page citée absente du PDF : {page}")
        passages.append(
            {
                "rang": rang,
                "document": metadonnees.get("file_name", "inconnu"),
                "page": page,
                "identifiant": resultat.node.node_id,
                "score": resultat.score,
                "texte": resultat.node.text or "",
            }
        )
    return passages


def construire_message(question: str, passages) -> str:
    """Assemble la question et les passages avec leurs références."""
    blocs = []
    for passage in passages:
        blocs.append(
            f"[{passage['rang']}] Document : {passage['document']}, "
            f"page {passage['page']}\n{passage['texte']}"
        )
    return f"Question :\n{question}\n\nPassages :\n\n" + "\n\n".join(blocs)


def interroger_qwen(question: str, passages) -> tuple[str, float]:
    """Envoie le contexte à Qwen et retourne la réponse et la durée Ollama."""
    requete = {
        "model": MODELE_OLLAMA,
        "stream": False,
        "messages": [
            {"role": "system", "content": CONSIGNE},
            {"role": "user", "content": construire_message(question, passages)},
        ],
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 400},
    }
    demande = urllib.request.Request(
        URL_OLLAMA,
        data=json.dumps(requete).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    debut = time.perf_counter()
    try:
        with urllib.request.urlopen(demande, timeout=180) as reponse:
            contenu = json.load(reponse)
    except URLError as erreur:
        raise RuntimeError(f"Ollama est injoignable : {erreur}") from erreur
    duree = time.perf_counter() - debut
    message = contenu.get("message", {}).get("content", "").strip()
    if not message:
        raise RuntimeError("Ollama n'a renvoyé aucun texte.")
    return message, duree


def afficher(question: str, reponse: str, passages, duree_recherche: float, duree_generation: float) -> None:
    """Affiche la réponse et les sources réellement récupérées."""
    print(f"Question : {question}")
    print()
    print("Réponse :")
    print(reponse)
    print()
    print("Sources utilisées :")
    for passage in passages:
        print(
            f"- {passage['document']}, page {passage['page']} "
            f"(similarité {passage['score']:.4f}, identifiant {passage['identifiant']})"
        )
    print()
    print(f"Temps de recherche : {duree_recherche:.1f} s")
    print(f"Temps de génération : {duree_generation:.1f} s")


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print('Usage : python src/rag_pdf.py "votre question"')
        raise SystemExit(1)

    charger_environnement()
    pages_valides = pages_du_pdf()
    modele_embeddings = creer_modele()

    debut_recherche = time.perf_counter()
    passages = recuperer_passages(question, modele_embeddings, pages_valides)
    duree_recherche = time.perf_counter() - debut_recherche
    if not passages:
        print(f"Question : {question}")
        print("Réponse :")
        print("L'information est insuffisante dans les documents : aucun passage n'a été trouvé.")
        print(f"Temps de recherche : {duree_recherche:.1f} s")
        return

    reponse, duree_generation = interroger_qwen(question, passages)
    afficher(question, reponse, passages, duree_recherche, duree_generation)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
