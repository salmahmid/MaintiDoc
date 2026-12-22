"""Fusion préparatoire entre une question, des passages et une analyse photo.

Une analyse dont la validation humaine n'est pas acquise n'entre ni dans
la réponse ni dans les citations. Ce module n'appelle ni le VLM ni le RAG.
"""

STATUT_PREUVE = "SOURCEE"
STATUT_REFUS = "INSUFFICIENT_EVIDENCE"
STATUT_PHOTO_VALIDEE = "VALIDATED_HUMAN"


def repondre_fusion(question: str, passages: list[dict], analyse: dict | None = None) -> dict:
    """Recopie seulement les passages explicitement validés."""
    if not question or not question.strip():
        raise ValueError("La question est vide.")
    avertissements: list[str] = []
    if analyse:
        if analyse.get("validation_status") != STATUT_PHOTO_VALIDEE:
            avertissements.append(
                "Analyse photo non validée par un humain : elle n'est pas utilisée comme preuve."
            )
        else:
            avertissements.append(
                "Analyse photo marquée validée par l'appelant. Ce module ne revérifie pas l'image."
            )
    preuves = []
    for passage in passages:
        texte = str(passage.get("texte") or "").strip()
        citation_complete = bool(passage.get("document_id")) and passage.get("page") is not None
        if passage.get("statut_validation") == "VALIDATED" and texte and citation_complete:
            preuves.append(passage)
        elif passage.get("statut_validation") == "VALIDATED" and texte and not citation_complete:
            avertissements.append("Citation incomplète écartée : document ou page absent.")
    sujets: dict[str, set[str]] = {}
    for passage in preuves:
        sujet = passage.get("sujet")
        if sujet:
            sujets.setdefault(str(sujet), set()).add(str(passage.get("valeur")))
    contradictoires = [sujet for sujet, valeurs in sujets.items() if len(valeurs) > 1]
    if contradictoires:
        return {
            "question": question.strip(),
            "status": "AMBIGUITE",
            "answer": "Sources validées contradictoires : aucune valeur n'est retenue.",
            "citations": [
                {
                    "document_id": passage.get("document_id"),
                    "page": passage.get("page"),
                    "extrait": passage["texte"].strip(),
                }
                for passage in preuves
            ],
            "warnings": avertissements + [f"contradiction : {sujet}" for sujet in contradictoires],
            "photo_utilisee_comme_preuve": False,
        }
    if not preuves:
        return {
            "question": question.strip(),
            "status": STATUT_REFUS,
            "answer": "Preuve documentaire insuffisante.",
            "citations": [],
            "warnings": avertissements,
            "photo_utilisee_comme_preuve": False,
        }
    citations = [
        {
            "document_id": passage.get("document_id"),
            "page": passage.get("page"),
            "extrait": passage["texte"].strip(),
        }
        for passage in preuves
    ]
    return {
        "question": question.strip(),
        "status": STATUT_PREUVE,
        "answer": "\n".join(citation["extrait"] for citation in citations),
        "citations": citations,
        "warnings": avertissements,
        "photo_utilisee_comme_preuve": False,
    }
