"""Interface Streamlit de MaintiDoc.

L'application appelle le service existant. Elle ne reconstruit ni le RAG
ni l'agent, et elle n'écrit dans aucun index.
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

RACINE = Path(__file__).resolve().parent
SRC = RACINE / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import streamlit as st

from consultation_documents import (
    RejetDepot,
    catalogue_documents,
    controler_pdf,
    enregistrer_pdf,
    etat_index,
    etat_ollama,
    fiche_citation,
    traiter_question,
)
from ingestion_texte import (
    DOCUMENT_REFERENCE,
    RejetDocument,
    agent_autorise,
    documents_interrogeables,
    indexer_texte,
    inscrire_depot,
    lister_fiches,
)
from interface_demonstration import page_demonstration
from reglages import message_sans_secret
from service_maintidoc import Service
from tickets_simulation import ServeurSimulation

MODE_RAG = "RAG contrôlé"
MODE_AGENT = "Agent LangChain"
STATUTS = {
    "VERIFIEE": ("Vérifiée", "success"),
    "PARTIELLE": ("Partielle", "warning"),
    "INSUFFICIENT_EVIDENCE": ("Preuve insuffisante", "info"),
    "AMBIGUITE": ("Ambiguïté", "warning"),
    "BLOQUEE": ("Bloquée", "error"),
    "ERREUR": ("Erreur", "error"),
}
LIMITES = (
    "L'agent LangChain est expérimental.",
    "Les questions composites peuvent produire une réponse partielle.",
    "Les valeurs de Table 2 ne sont pas certifiées.",
    "Une réponse libre d'un LLM n'est pas automatiquement vérifiée.",
    "L'assistant ne pilote aucun équipement et ne remplace pas un technicien habilité.",
    "La page Démonstration utilise des tickets fictifs EQ-DEMO-. Le protocole MCP n'est pas installé.",
)


def initialiser() -> None:
    """Prépare la session sans charger les modèles ni lancer de recherche."""
    if "service" not in st.session_state:
        st.session_state.service = Service()
    if "echanges" not in st.session_state:
        st.session_state.echanges = []
    if "mode" not in st.session_state:
        st.session_state.mode = MODE_RAG
    if "document_id" not in st.session_state:
        st.session_state.document_id = DOCUMENT_REFERENCE
    if "serveur_demo" not in st.session_state:
        st.session_state.serveur_demo = ServeurSimulation()


def service_courant() -> Service:
    """Réutilise l'instance déjà créée pendant la session."""
    initialiser()
    return st.session_state.service


def afficher_limites() -> None:
    """Rappelle les limites connues de cette version."""
    for limite in LIMITES:
        st.markdown(f"- {limite}")


def afficher_statut(statut: str) -> None:
    """Affiche le statut renvoyé, sans présenter un blocage comme une validation."""
    libelle, niveau = STATUTS.get(statut, (statut or "Inconnu", "error"))
    texte = f"Statut : {statut} — {libelle}"
    if statut in {"BLOQUEE", "ERREUR"}:
        st.error(texte + ". Cette réponse n'est pas validée.")
    elif statut == "PARTIELLE":
        st.warning(texte + ". Le texte libre n'est pas entièrement vérifié.")
    elif statut == "INSUFFICIENT_EVIDENCE":
        st.info(texte + ". La réponse n'est pas établie par les documents vérifiés.")
    elif statut == "AMBIGUITE":
        st.warning(texte + ". Plusieurs candidats restent ouverts.")
    elif statut == "VERIFIEE":
        st.success(texte)
    else:
        st.error(texte + ". Cette réponse n'est pas validée.")


def afficher_reference(citation, bloquee: bool) -> None:
    """Affiche une citation avec son fichier, sa page et son statut."""
    fiche = fiche_citation(citation)
    if fiche["figure_id"]:
        element = f"Figure : {fiche['figure_id']}"
    elif fiche["table_id"] or fiche["table_number"]:
        element = "Tableau : " + (fiche["table_id"] or f"Table {fiche['table_number']}")
    else:
        element = "Tableau ou figure : non applicable"
    identifiant = fiche["identifiant"] or "non indiqué"
    statut = fiche["statut_citation"] or "non indiqué"
    st.markdown(f"**Fichier source :** {fiche['document'] or 'non indiqué'}")
    st.markdown(f"**Page :** {fiche['page'] or 'non indiquée'}")
    st.markdown(f"**{element}**")
    st.markdown(f"**Identifiant de source :** {identifiant}")
    st.markdown(f"**Statut de vérification de la citation :** {statut}")
    if fiche["statut_validation"]:
        st.markdown(f"**Statut de l'élément :** {fiche['statut_validation']}")
    if fiche["detail"]:
        st.caption(fiche["detail"])
    if bloquee or statut not in {"verifiee"}:
        st.caption("Cette référence décrit le contrôle. Elle ne certifie pas à elle seule la réponse affichée.")


def afficher_echange(echange: dict) -> None:
    """Présente une réponse, ses outils, ses avertissements et ses sources."""
    statut = echange.get("status") or ""
    afficher_statut(statut)
    if echange.get("mode_executed") == "rag_controle_repli":
        st.error(
            "Ce résultat vient du RAG contrôlé en repli. "
            "Ce n'est pas une réussite de l'agent."
        )
    st.caption(
        f"Mode demandé : {echange.get('mode_requested') or '—'} · "
        f"Mode exécuté : {echange.get('mode_executed') or '—'} · "
        f"Durée : {echange.get('elapsed_seconds', 0)} s"
    )
    if statut in {"BLOQUEE", "ERREUR"}:
        st.error(echange.get("answer") or "Aucune réponse.")
    elif statut == "VERIFIEE":
        st.markdown(echange.get("answer") or "")
    else:
        st.info(echange.get("answer") or "Aucune réponse établie.")

    sous_demandes = echange.get("sous_demandes") or []
    if sous_demandes:
        st.markdown("**Sous-demandes**")
        for element in sous_demandes:
            st.markdown(f"- `{element.get('status')}` — {element.get('demande')}")
            if element.get("answer"):
                st.caption(element["answer"])

    if echange.get("mode_requested") == "agent":
        outils = [outil for outil in (echange.get("tools_called") or []) if outil]
        st.markdown("**Outils appelés**")
        if outils:
            for outil in outils:
                st.markdown(f"- `{outil}`")
        else:
            st.caption("Aucun outil appelé.")

    avertissements = [texte for texte in (echange.get("warnings") or []) if texte]
    if avertissements:
        st.markdown("**Avertissements**")
        for texte in avertissements:
            st.warning(texte)

    st.markdown("**Citations contrôlées**")
    st.caption(
        "Une citation est affichée avec le statut renvoyé par le service. "
        "Un passage retrouvé pendant la recherche n'est pas présenté comme une citation "
        "ayant nécessairement soutenu la réponse."
    )
    citations = echange.get("citations_verified") or []
    if citations:
        for citation in citations:
            with st.container(border=True):
                afficher_reference(citation, statut in {"BLOQUEE", "ERREUR", "INSUFFICIENT_EVIDENCE"})
    else:
        st.caption("Aucune citation vérifiée pour cette réponse.")

    sources = echange.get("sources") or []
    with st.expander("Références renvoyées par le contrôle"):
        st.caption("Ces références ne signifient pas que le passage a soutenu la réponse.")
        if not sources:
            st.caption("Aucune référence renvoyée.")
        for source in sources:
            with st.container(border=True):
                afficher_reference(source, True)


def page_questions() -> None:
    """Saisit une question et conserve les échanges de la session."""
    st.header("Questions")
    disponibles = documents_interrogeables()
    identifiants = [document["document_id"] for document in disponibles]
    if st.session_state.get("document_id") not in identifiants:
        st.session_state.document_id = DOCUMENT_REFERENCE
    etiquettes = {document["document_id"]: document["nom_original"] for document in disponibles}
    choix = st.selectbox(
        "Document interrogé",
        identifiants,
        format_func=lambda identifiant: etiquettes[identifiant],
        key="document_id",
    )
    choisi = next(document for document in disponibles if document["document_id"] == choix)
    capacites = choisi["capacites"]
    st.caption(
        "Capacités : "
        f"texte {'indexé' if capacites['texte'] else 'absent'}, "
        f"tableaux {'validés' if capacites['tableaux'] else 'non validés'}, "
        f"figures {'validées' if capacites['figures'] else 'non validées'}."
    )
    if not capacites["tableaux"] or not capacites["figures"]:
        st.warning(choisi.get("limite") or "Les tableaux et les figures de ce document ne sont pas validés.")
    if not agent_autorise(choix) and st.session_state.mode == MODE_AGENT:
        st.session_state.mode = MODE_RAG
    if st.session_state.mode == MODE_AGENT:
        st.warning(
            "Mode Agent expérimental. La réponse peut être bloquée, partielle "
            "ou insuffisamment justifiée. Le RAG de repli n'est pas utilisé."
        )
    else:
        st.caption("Mode RAG contrôlé, recommandé pour une réponse vérifiable.")

    with st.form("question", clear_on_submit=False):
        question = st.text_area(
            "Question en français ou en anglais",
            height=120,
            placeholder="Exemple : quelle est la complexité par couche de l'auto-attention ?",
        )
        envoyer = st.form_submit_button("Interroger les documents indexés")

    if envoyer:
        texte = (question or "").strip()
        if not texte:
            st.warning("Saisissez une question avant l'envoi.")
        else:
            with st.spinner("Consultation des documents vérifiés…"):
                echange = traiter_question(
                    service_courant(),
                    texte,
                    st.session_state.mode,
                    st.session_state.document_id,
                )
            st.session_state.echanges.insert(0, echange)

    if not st.session_state.echanges:
        st.caption("Aucun échange pour cette session.")
        return
    for rang, echange in enumerate(st.session_state.echanges):
        with st.expander(echange.get("question") or "Question", expanded=rang == 0):
            afficher_echange(echange)


def afficher_element(element: dict, apercu: bool) -> None:
    """Affiche une figure ou un tableau avec son statut."""
    st.markdown(f"**{element['nom']}**")
    st.caption(element["legende"] or "Légende absente.")
    st.markdown(
        f"Fichier : `{element['document']}` · Page : {element['page']} · "
        f"Identifiant : `{element['id']}`"
    )
    if element["type"] == "figure":
        st.markdown(f"Statut de la description : `{element['statut_description'] or element['statut']}`")
    else:
        st.markdown(f"Statut : `{element['statut']}`")
    if element["statut"] != "VALIDATED" and element["type"] != "figure":
        st.warning("Élément non certifié. Ses valeurs ne sont pas des faits vérifiés.")
    chemin = element["chemin"] if not apercu else (element["apercu"] or element["chemin"])
    if chemin and Path(chemin).is_file():
        st.image(chemin, width="stretch")
    else:
        st.caption("Image locale absente.")


def page_documents() -> None:
    """Présente le document vérifié, ses figures et le dépôt PDF."""
    st.header("Documents")
    try:
        catalogue = catalogue_documents()
    except Exception as exc:
        st.error(f"Le catalogue des documents est illisible : {exc}")
        return

    st.subheader(catalogue["document"])
    st.markdown(
        f"Pages : **{catalogue['pages'] if catalogue['pages'] is not None else 'indisponible'}** · "
        "Statut : **indexé et vérifié** · Interrogeable : **oui**"
    )
    st.caption("Document historique, avec texte, tableaux et figures contrôlés. Table 2 reste en attente.")

    st.subheader("Figures")
    if not catalogue["figures"]:
        st.caption("Aucune figure validée.")
    for figure in catalogue["figures"]:
        with st.container(border=True):
            afficher_element(figure, apercu=False)

    st.subheader("Tableaux validés")
    for tableau in catalogue["tableaux_valides"]:
        with st.container(border=True):
            afficher_element(tableau, apercu=True)

    st.subheader("Tableau en attente de validation")
    if not catalogue["tableaux_en_attente"]:
        st.caption("Aucun tableau en attente.")
    for tableau in catalogue["tableaux_en_attente"]:
        with st.container(border=True):
            afficher_element(tableau, apercu=True)

    st.subheader("Dépôt d'un PDF")
    st.markdown(
        "Un PDF déposé reste à l'état `EN_ATTENTE` tant que le texte n'est pas indexé. "
        "Le bouton « Indexer le texte » écrit dans une collection séparée des cinq index historiques. "
        "Le document devient interrogeable pour son texte seulement. "
        "Ses tableaux et ses figures ne sont pas validés."
    )
    fichier = st.file_uploader(
        "Sélectionner un PDF",
        type=["pdf"],
        accept_multiple_files=False,
        help="PDF uniquement, 20 Mo maximum. Le fichier n'est pas indexé.",
    )
    if fichier is not None:
        contenu = fichier.getvalue()
        motif = controler_pdf(fichier.name, contenu)
        if motif:
            st.error(motif)
        else:
            st.info(
                f"{fichier.name} — {len(contenu)} octets. "
                "Statut prévu après enregistrement : EN_ATTENTE. Le texte n'est pas encore indexé."
            )
            if st.button("Enregistrer dans l'espace d'attente"):
                try:
                    fiche = enregistrer_pdf(fichier.name, contenu)
                    inscrite = inscrire_depot(fiche["nom"], contenu)
                except (RejetDepot, RejetDocument) as exc:
                    st.error(str(exc))
                else:
                    st.session_state.dernier_depot = inscrite
    if st.session_state.get("dernier_depot"):
        fiche = st.session_state.dernier_depot
        etat = fiche.get("etat", fiche.get("statut"))
        suite = (
            "Ce contenu est déjà indexé en texte."
            if etat == "TEXTE_INDEXE"
            else "Le texte n'est pas indexé tant que l'action « Indexer le texte » n'a pas réussi."
        )
        st.success(f"{fiche.get('nom_original') or fiche.get('nom')} enregistré. État : {etat}. {suite}")

    st.markdown("**PDF du registre**")
    fiches = lister_fiches()
    if not fiches:
        st.caption("Aucun PDF déposé dans le registre.")
    for fiche in fiches:
        with st.container(border=True):
            st.markdown(
                f"`{fiche.get('nom_original', 'document.pdf')}` · "
                f"**{fiche.get('etat', 'EN_ATTENTE')}** · "
                f"pages : {fiche.get('pages') if fiche.get('pages') is not None else '—'} · "
                "tableaux validés : non · figures validées : non"
            )
            if fiche.get("erreur"):
                st.error(fiche["erreur"])
            if fiche.get("etat") in {"EN_ATTENTE", "ECHEC", "TEXTE_INDEXE"}:
                libelle = "Réindexer le texte" if fiche.get("etat") == "TEXTE_INDEXE" else "Indexer le texte"
                if st.button(libelle, key=f"indexer-{fiche['document_id']}"):
                    try:
                        service = service_courant()
                        service.preparer_modele()
                        resultat = indexer_texte(
                            fiche["document_id"],
                            service.modele,
                            forcer=fiche.get("etat") == "TEXTE_INDEXE",
                        )
                    except Exception as exc:
                        st.error(message_sans_secret(exc))
                    else:
                        st.session_state[f"indexation-{fiche['document_id']}"] = resultat
            resultat = st.session_state.get(f"indexation-{fiche['document_id']}")
            if resultat:
                if resultat.get("erreur"):
                    st.error(resultat["erreur"])
                elif resultat.get("etat") == "TEXTE_INDEXE":
                    st.success(
                        f"Texte indexé. Passages : {resultat.get('chunks', 0)}. "
                        "Tableaux et figures non validés. Les cinq index historiques ne sont pas modifiés."
                    )


def page_technique() -> None:
    """Donne l'état technique sans relancer une recherche documentaire."""
    st.header("Informations techniques")
    st.markdown(
        "RAG contrôlé : mode principal, modèle `qwen2.5:3b`, embeddings E5. "
        "Agent LangChain : mode expérimental, même modèle, outils du service existant. "
        "Cinq index PostgreSQL/PGVector sont lus, jamais modifiés par cette interface."
    )
    st.subheader("Limites connues")
    afficher_limites()
    st.subheader("Services")
    st.caption("Le contrôle interroge Ollama et compte les index. Il ne génère pas de réponse.")
    if st.button("Contrôler Ollama et les index"):
        st.session_state.controle_services = {
            "ollama": etat_ollama(),
            "index": etat_index(),
        }
    controle = st.session_state.get("controle_services")
    if not controle:
        st.caption("Aucun contrôle lancé pendant cette session.")
        return
    ollama = controle["ollama"]
    if ollama["disponible"]:
        st.success(ollama["detail"])
    else:
        st.error(f"Ollama indisponible. {ollama['detail']}")
    index = controle["index"]
    if index["disponible"]:
        total = sum(index["comptes"].values())
        st.success(f"PostgreSQL accessible. {total} vecteurs au total.")
        for nom, nombre in index["comptes"].items():
            st.markdown(f"- `{nom}` : {nombre}")
    else:
        st.error(f"PostgreSQL indisponible. {index['detail']}")


def barre_laterale() -> str:
    """Navigation, choix du mode et rappel des limites."""
    st.sidebar.markdown("### MaintiDoc")
    st.sidebar.caption("Assistant documentaire de maintenance")
    page = st.sidebar.radio(
        "Navigation",
        ["Questions", "Documents", "Démonstration", "Technique"],
        key="page",
    )
    st.sidebar.divider()
    if agent_autorise(st.session_state.get("document_id")):
        st.sidebar.radio(
            "Mode de réponse",
            [MODE_RAG, MODE_AGENT],
            key="mode",
            help="Le RAG contrôlé est le mode fiable. L'agent est expérimental.",
        )
        if st.session_state.mode == MODE_AGENT:
            st.sidebar.warning("Mode expérimental, moins fiable que le RAG contrôlé.")
        else:
            st.sidebar.caption("Mode recommandé.")
    else:
        st.session_state.mode = MODE_RAG
        st.sidebar.caption("Mode RAG contrôlé.")
        st.sidebar.warning(
            "Le mode Agent est désactivé pour ce document : "
            "ses outils ne limitent pas la recherche à ce périmètre."
        )
    st.sidebar.divider()
    st.sidebar.markdown("**Limites**")
    for limite in LIMITES:
        st.sidebar.caption(limite)
    return page


def main() -> None:
    """Construit la page sans relancer une recherche déjà exécutée."""
    st.set_page_config(
        page_title="MaintiDoc",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    initialiser()
    st.title("MaintiDoc")
    st.markdown(
        "Assistant documentaire pour les techniciens de maintenance. "
        "Il répond à partir des documents indexés et vérifiés, avec les sources "
        "et le statut de chaque réponse. Il ne pilote aucun équipement et ne "
        "remplace pas un technicien habilité."
    )
    page = barre_laterale()
    if page == "Documents":
        page_documents()
    elif page == "Technique":
        page_technique()
    elif page == "Démonstration":
        page_demonstration(st.session_state.serveur_demo)
    else:
        page_questions()


main()
