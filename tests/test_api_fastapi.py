"""Contrôles de l'API V1, sans agent et sans écriture dans les index."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from api_maintidoc import application, fournir_service  # noqa: E402

IDENTIFIANT = "ab" * 32


class ServiceFactice:
    """Remplace le service le temps du test."""

    def __init__(self, resultat=None, erreur: Exception | None = None) -> None:
        self.resultat = resultat
        self.erreur = erreur
        self.appels = []

    def executer(self, question, mode="rag", autoriser_repli=False, document_id=None):
        self.appels.append(
            {
                "question": question,
                "mode": mode,
                "autoriser_repli": autoriser_repli,
                "document_id": document_id,
            }
        )
        if self.erreur is not None:
            raise self.erreur
        return self.resultat


def reponse_rag(question: str, document_id: str | None = None) -> dict:
    return {
        "question": question,
        "mode_executed": "rag",
        "answer": "Réponse du RAG contrôlé.",
        "status": "VERIFIEE",
        "sources": [{"page": "6"}],
        "citations_verified": [{"statut": "verifiee"}],
        "warnings": [],
        "elapsed_seconds": 0.2,
        "document_id": document_id or "attention.pdf",
        "tools_called": ["lookup_figure_relations"],
        "reponse_brute": "texte interne",
    }


def client_avec(service: ServiceFactice) -> TestClient:
    application.dependency_overrides[fournir_service] = lambda: service
    return TestClient(application)


def test() -> None:
    try:
        client_sante = TestClient(application)
        sante = client_sante.get("/health")
        assert sante.status_code == 200
        assert sante.json() == {"status": "ok", "service": "maintidoc", "api": "v1", "mode": "rag"}
        schema = client_sante.get("/openapi.json").json()
        assert schema["paths"]["/ask"]["post"]["requestBody"]["required"] is True
        assert "mode" not in schema["components"]["schemas"]["DemandeQuestion"]["properties"]
        assert "/agent" not in schema["paths"]

        service = ServiceFactice(reponse_rag("Quelle est la complexité ?"))
        reponse = client_avec(service).post("/ask", json={"question": "  Quelle est la complexité ?  "})
        assert reponse.status_code == 200, reponse.text
        corps = reponse.json()
        assert corps["mode_executed"] == "rag"
        assert corps["status"] == "VERIFIEE"
        assert corps["answer"] == "Réponse du RAG contrôlé."
        assert corps["document_id"] == "attention.pdf"
        assert "tools_called" not in corps
        assert "reponse_brute" not in corps
        assert service.appels == [
            {
                "question": "Quelle est la complexité ?",
                "mode": "rag",
                "autoriser_repli": False,
                "document_id": None,
            }
        ]

        cible = ServiceFactice(reponse_rag("Question limitée.", IDENTIFIANT))
        limite = client_avec(cible).post(
            "/ask",
            json={"question": "Question limitée.", "document_id": IDENTIFIANT},
        )
        assert limite.status_code == 200
        assert cible.appels[0]["document_id"] == IDENTIFIANT
        assert cible.appels[0]["mode"] == "rag"

        client = client_avec(ServiceFactice(reponse_rag("x")))
        assert client.post("/ask", json={"question": "   "}).status_code == 422
        assert client.post("/ask", json={"question": ""}).status_code == 422
        assert client.post("/ask", json={"question": "x" * 4001}).status_code == 422
        assert client.post(
            "/ask",
            json={"question": "Comment V rejoint-il le MatMul ?", "mode": "agent"},
        ).status_code == 422
        assert client.post(
            "/ask",
            json={"question": "Question.", "document_id": "../attention.pdf"},
        ).status_code == 422
        assert client.post("/agent", json={"question": "Question."}).status_code == 404
        assert client.get("/ask").status_code == 405

        secret = "mot-de-passe-de-test"
        panne = client_avec(ServiceFactice(erreur=RuntimeError(secret)))
        erreur = panne.post("/ask", json={"question": "Question."})
        assert erreur.status_code == 500
        assert secret not in erreur.text
        assert "RAG contrôlé" in erreur.json()["detail"]

        detourne = client_avec(
            ServiceFactice(
                {
                    "mode_executed": "agent",
                    "answer": "Réponse d'agent qui ne doit pas sortir.",
                    "status": "VERIFIEE",
                }
            )
        )
        refuse = detourne.post("/ask", json={"question": "Question."})
        assert refuse.status_code == 500
        assert "agent qui ne doit pas sortir" not in refuse.text

        partiel = client_avec(
            ServiceFactice(
                {
                    **reponse_rag("Preuve incomplète."),
                    "status": "INSUFFICIENT_EVIDENCE",
                    "answer": "Preuve absente.",
                    "warnings": ["TABLE_NON_VALIDEE:table_2_page_8"],
                }
            )
        )
        statut = partiel.post("/ask", json={"question": "Preuve incomplète."})
        assert statut.status_code == 200
        assert statut.json()["status"] == "INSUFFICIENT_EVIDENCE"
        assert statut.json()["warnings"] == ["TABLE_NON_VALIDEE:table_2_page_8"]

        chemins = {route.path for route in application.routes}
        assert "/health" in chemins
        assert "/ask" in chemins
        assert "/agent" not in chemins
        print("API_FASTAPI_OK")
    finally:
        application.dependency_overrides.clear()


if __name__ == "__main__":
    test()
