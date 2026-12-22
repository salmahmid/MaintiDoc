"""Point d'entrée des modes RAG contrôlé et agent LangChain."""

import json
import time
from pathlib import Path

from agent_langchain import creer_agent, interroger
from controle_reponse import MESSAGE_TABLE, controler
from filtrer_tables_non_validees import question_vise_table_non_validee
from ingestion_texte import DOCUMENT_REFERENCE, agent_autorise, repondre_document
from questions_composites import statut_preuves
from rag_multimodal import budget_prompt, calibrer_gabarit, pages_du_pdf, repondre
from reglages import RACINE, charger_environnement, creer_modele, message_sans_secret

JOURNAL = RACINE / "data" / "logs" / "journal_controle.jsonl"
MODES = {"rag", "agent"}


def resultat_service(
    question: str,
    mode_requested: str,
    mode_executed: str,
    answer: str,
    status: str,
    sources: list,
    citations_verified: list,
    tools_called: list,
    warnings: list,
    elapsed_seconds: float,
    reponse_brute: str = "",
) -> dict:
    """Structure commune aux deux modes."""
    return {
        "question": question,
        "mode_requested": mode_requested,
        "mode_executed": mode_executed,
        "answer": answer,
        "status": status,
        "sources": sources,
        "citations_verified": citations_verified,
        "tools_called": tools_called,
        "warnings": warnings,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "reponse_brute": reponse_brute,
    }


def ecrire_journal(entree: dict) -> None:
    """Ajoute une ligne de journal sans secret d'environnement."""
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    propre = json.loads(json.dumps(entree, ensure_ascii=False, default=str))
    with JOURNAL.open("a", encoding="utf-8") as fichier:
        fichier.write(json.dumps(propre, ensure_ascii=False) + "\n")


def outils_journal(appels: list[dict]) -> list[dict]:
    """Résume les appels réellement observés."""
    resume = []
    for appel in appels:
        contenu = appel.get("resultat") if isinstance(appel.get("resultat"), dict) else {}
        resume.append(
            {
                "outil": appel.get("outil"),
                "arguments": appel.get("arguments"),
                "statut": contenu.get("statut"),
                "fait_valide": contenu.get("fait_valide"),
                "incertitudes": contenu.get("incertitudes"),
                "erreur": appel.get("erreur"),
            }
        )
    return resume


def statut_rag(resultat: dict) -> str:
    """Traduit le contrôle du RAG vers un statut explicite."""
    if resultat.get("statut_composite"):
        return resultat["statut_composite"]
    return statut_preuves(resultat)


class Service:
    """Garde le RAG et l'agent disponibles, sans mélanger leurs réussites."""

    def __init__(self) -> None:
        charger_environnement()
        self.agent = None
        self.modele = None
        self.pages = None
        self.budget = None

    def preparer_modele(self) -> None:
        """Charge E5 une seule fois pour la session."""
        if self.modele is None:
            self.modele = creer_modele()

    def preparer_rag(self) -> None:
        """Charge une fois les pages, le budget et E5."""
        self.preparer_modele()
        if self.pages is None:
            self.pages = pages_du_pdf()
            self.budget = budget_prompt(calibrer_gabarit())

    def preparer_agent(self) -> None:
        """Construit une fois le graphe d'agent."""
        if self.agent is None:
            self.agent = creer_agent()

    def _publier_rag(self, question: str, brut: dict | None, erreur: str | None, duree: float, document_id: str) -> dict:
        """Range le résultat du RAG dans le contrat commun."""
        if erreur or brut is None:
            resultat = resultat_service(
                question, "rag", "rag", f"Erreur du RAG : {erreur}", "ERREUR",
                [], [], [], ["ERREUR_EXECUTION"], duree,
            )
            resultat["document_id"] = document_id
            ecrire_journal(resultat)
            return resultat
        verifications = brut.get("analyse", {}).get("verifications") or []
        preparation = brut.get("preparation") or {}
        warnings = list(preparation.get("avertissements") or [])
        resultat = resultat_service(
            question,
            "rag",
            "rag",
            brut.get("reponse") or "",
            statut_rag(brut),
            [
                verification.get("reference")
                for verification in verifications
                if verification.get("reference")
            ],
            [
                verification
                for verification in verifications
                if verification.get("statut") in {"verifiee", "ambiguite"}
            ],
            [],
            warnings,
            duree,
            brut.get("reponse") or "",
        )
        resultat["document_id"] = document_id
        resultat["sous_demandes"] = brut.get("sous_demandes") or []
        ecrire_journal(
            {
                "question": question,
                "document_id": document_id,
                "mode_executed": "rag",
                "status": resultat["status"],
                "warnings": warnings,
                "sous_demandes": [
                    {"demande": element.get("demande"), "status": element.get("status")}
                    for element in resultat["sous_demandes"]
                ],
                "elapsed_seconds": resultat["elapsed_seconds"],
            }
        )
        return resultat

    def executer_rag(self, question: str, document_id: str = DOCUMENT_REFERENCE) -> dict:
        """Exécute le RAG contrôlé, mode principal."""
        if document_id != DOCUMENT_REFERENCE:
            self.preparer_modele()
            debut = time.perf_counter()
            try:
                brut = repondre_document(question, self.modele, document_id)
                erreur = None
            except Exception as exc:
                brut = None
                erreur = message_sans_secret(exc)
            return self._publier_rag(question, brut, erreur, time.perf_counter() - debut, document_id)
        table = question_vise_table_non_validee(question)
        if table:
            resultat = resultat_service(
                question,
                "rag",
                "rag",
                f"{table['id']} est {table['statut']}. {MESSAGE_TABLE}",
                "INSUFFICIENT_EVIDENCE",
                [{"table_id": table["id"], "statut_validation": table["statut"]}],
                [],
                [],
                [f"TABLE_NON_VALIDEE:{table['id']}"],
                0.0,
            )
            ecrire_journal(resultat)
            return resultat
        self.preparer_rag()
        debut = time.perf_counter()
        try:
            brut = repondre(question, self.modele, self.pages, self.budget)
            erreur = None
        except Exception as exc:
            brut = None
            erreur = message_sans_secret(exc)
        return self._publier_rag(question, brut, erreur, time.perf_counter() - debut, document_id)

    def executer_agent(self, question: str, autoriser_repli: bool = False) -> dict:
        """Exécute l'agent, puis le contrôleur. Le repli n'est pas une réussite d'agent."""
        self.preparer_agent()
        debut = time.perf_counter()
        execution = interroger(self.agent, question)
        decision = controler(
            question,
            execution["reponse"],
            execution["appels"],
            execution["erreur"],
        )
        mode_executed = "agent"
        answer = decision["answer"]
        status = decision["status"]
        warnings = list(decision["warnings"])
        if autoriser_repli and status in {"BLOQUEE", "INSUFFICIENT_EVIDENCE", "ERREUR", "PARTIELLE"}:
            repli = self.executer_rag(question)
            mode_executed = "rag_controle_repli"
            answer = repli["answer"]
            warnings.append(f"RELI_RAG:{status}")
            warnings.extend(repli["warnings"])
            status = repli["status"]
            decision["citations_verified"] = repli["citations_verified"]
            decision["sources"] = repli["sources"]
        duree = time.perf_counter() - debut
        resultat = resultat_service(
            question,
            "agent",
            mode_executed,
            answer,
            status,
            decision["sources"],
            decision["citations_verified"],
            [appel.get("outil") for appel in execution["appels"]],
            warnings,
            duree,
            decision["reponse_brute"],
        )
        ecrire_journal(
            {
                "question": question,
                "mode_executed": mode_executed,
                "status": status,
                "tools_called": outils_journal(execution["appels"]),
                "warnings": warnings,
                "elapsed_seconds": resultat["elapsed_seconds"],
                "repli": mode_executed == "rag_controle_repli",
            }
        )
        return resultat

    def executer(
        self,
        question: str,
        mode: str = "rag",
        autoriser_repli: bool = False,
        document_id: str | None = None,
    ) -> dict:
        """Choisit explicitement le RAG contrôlé ou l'agent expérimental."""
        document = document_id or DOCUMENT_REFERENCE
        if mode not in MODES:
            return resultat_service(
                question, mode, mode, "Mode inconnu.", "ERREUR",
                [], [], [], ["MODE_INCONNU"], 0.0,
            )
        if document != DOCUMENT_REFERENCE and not agent_autorise(document) and mode == "agent":
            resultat = resultat_service(
                question,
                "agent",
                "agent",
                "Le mode Agent est désactivé pour ce document : ses outils ne limitent pas la recherche à ce périmètre.",
                "ERREUR",
                [],
                [],
                [],
                ["AGENT_INDISPONIBLE"],
                0.0,
            )
            resultat["document_id"] = document
            return resultat
        if mode == "rag":
            return self.executer_rag(question, document)
        return self.executer_agent(question, autoriser_repli=autoriser_repli)
