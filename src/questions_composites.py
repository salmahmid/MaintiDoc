"""Décomposition des questions dont les sous-demandes sont clairement séparées.

La présence de mots communs dans une réponse ne compte pas comme une preuve.
Une séparation incertaine est signalée, elle n'est pas traitée comme vérifiée.
"""

import re

INDICE_DEMANDE = re.compile(
    r"\b(what|how|which|where|why|who|quel(?:le|s)?|comment|combien|pourquoi|où|ou)\b",
    re.IGNORECASE,
)
AVERTISSEMENT_INCERTAIN = (
    "DECOMPOSITION_INCERTAINE: la question semble contenir plusieurs demandes, "
    "mais leur séparation n'est pas assez claire pour les vérifier séparément."
)


def demandes_claires(question: str) -> list[str]:
    """Sépare une question seulement si chaque partie porte sa propre demande."""
    texte = " ".join((question or "").split())
    if not texte:
        return []
    if texte.count("?") >= 2:
        morceaux = [morceau.strip(" ?.,;") for morceau in texte.split("?")]
        morceaux = [morceau for morceau in morceaux if len(morceau.split()) >= 3]
        if len(morceaux) >= 2 and sum(bool(INDICE_DEMANDE.search(morceau)) for morceau in morceaux) >= 2:
            return morceaux
    morceaux = re.split(r"\s*,?\s+(?:and|et)\s+", texte, flags=re.IGNORECASE)
    morceaux = [morceau.strip(" ?.,;") for morceau in morceaux if morceau.strip()]
    if len(morceaux) >= 2 and sum(bool(INDICE_DEMANDE.search(morceau)) for morceau in morceaux) >= 2:
        return morceaux
    return [texte]


def decomposition(question: str) -> dict:
    """Décide si les sous-demandes peuvent être vérifiées séparément."""
    claires = demandes_claires(question)
    if len(claires) >= 2:
        return {"demandes": claires, "incertaine": False, "avertissement": ""}
    texte = " ".join((question or "").split())
    morceaux = re.split(r"\s*,?\s+(?:and|et)\s+", texte, flags=re.IGNORECASE)
    morceaux = [morceau.strip(" ?.,;") for morceau in morceaux if morceau.strip()]
    longueurs = [len(morceau.split()) >= 4 for morceau in morceaux]
    indices = [bool(INDICE_DEMANDE.search(morceau)) for morceau in morceaux]
    if len(morceaux) >= 2 and any(longueurs) and any(indices) and sum(indices) < 2:
        return {"demandes": [texte], "incertaine": True, "avertissement": AVERTISSEMENT_INCERTAIN}
    return {"demandes": [texte] if texte else [], "incertaine": False, "avertissement": ""}


def statut_preuves(resultat: dict) -> str:
    """Traduit les preuves d'une réponse, sans regarder les mots hors citations."""
    if resultat.get("mode") == "ambigu":
        return "AMBIGUITE"
    verifications = (resultat.get("analyse") or {}).get("verifications") or []
    statuts = [verification.get("statut") for verification in verifications]
    if "verifiee" in statuts and "non justifiee" not in statuts and "ambiguite" not in statuts:
        return "VERIFIEE"
    if "ambiguite" in statuts:
        return "AMBIGUITE"
    if any(statut == "verifiee" for statut in statuts):
        return "PARTIELLE"
    return "INSUFFICIENT_EVIDENCE"


def statut_global(statuts: list[str]) -> str:
    """Combine les statuts de sous-demandes indépendantes."""
    if not statuts:
        return "INSUFFICIENT_EVIDENCE"
    if all(statut == "VERIFIEE" for statut in statuts):
        return "VERIFIEE"
    if any(statut == "VERIFIEE" for statut in statuts):
        return "PARTIELLE"
    if any(statut == "AMBIGUITE" for statut in statuts):
        return "AMBIGUITE"
    if any(statut == "BLOQUEE" for statut in statuts):
        return "BLOQUEE"
    if any(statut == "ERREUR" for statut in statuts):
        return "ERREUR"
    return "INSUFFICIENT_EVIDENCE"


def marquer_incertitude(resultat: dict, analyse: dict) -> dict:
    """Signale une séparation incertaine et ne la présente pas comme entièrement vérifiée."""
    if not analyse.get("incertaine"):
        return resultat
    preparation = resultat.setdefault("preparation", {})
    avertissements = list(preparation.get("avertissements") or [])
    avertissements.append(analyse["avertissement"])
    preparation["avertissements"] = list(dict.fromkeys(avertissements))
    resultat["sous_demandes"] = []
    if statut_preuves(resultat) == "VERIFIEE":
        resultat["statut_composite"] = "PARTIELLE"
    return resultat


def assembler(question: str, demandes: list[str], resultats: list[dict], budget_tokens: int) -> dict:
    """Réunit les preuves de chaque sous-demande sans en inventer."""
    sous_demandes = []
    verifications = []
    avertissements = []
    textes = []
    for demande, resultat in zip(demandes, resultats):
        statut = statut_preuves(resultat)
        reponse = resultat.get("reponse") or ""
        preuves = (resultat.get("analyse") or {}).get("verifications") or []
        sous_demandes.append(
            {
                "demande": demande,
                "status": statut,
                "answer": reponse,
                "citations_verified": [
                    preuve for preuve in preuves if preuve.get("statut") in {"verifiee", "ambiguite"}
                ],
            }
        )
        textes.append(f"Sous-demande : {demande}\nStatut : {statut}\n{reponse}")
        verifications.extend(preuves)
        avertissements.extend((resultat.get("preparation") or {}).get("avertissements") or [])
    return {
        "mode": "composite",
        "statut_composite": statut_global([element["status"] for element in sous_demandes]),
        "sous_demandes": sous_demandes,
        "preparation": {
            "besoin": "composite",
            "raison_figure": "sous-demandes vérifiées séparément",
            "detail": {},
            "sources": [],
            "tableaux_refuses": [],
            "avertissements": list(dict.fromkeys(avertissements)),
        },
        "budget": {"retenues": [], "ecartees": [], "tokens": 0, "budget": budget_tokens},
        "reponse": "\n\n".join(textes),
        "analyse": {"verifications": verifications},
        "tokens_reels": sum(int(resultat.get("tokens_reels") or 0) for resultat in resultats),
        "duree_recherche": sum(float(resultat.get("duree_recherche") or 0) for resultat in resultats),
        "duree_generation": sum(float(resultat.get("duree_generation") or 0) for resultat in resultats),
        "question": question,
    }
