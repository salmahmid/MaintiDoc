"""Agent LangChain : Qwen choisit les outils, les lectures validées restent déterministes."""

import json
import os
import re
import sys
import time

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_ollama import ChatOllama

from rag_multimodal import FENETRE, JETONS_REPONSE, MODELE_OLLAMA
from reglages import charger_environnement, message_sans_secret
from outils_agent import OUTILS

CONSIGNE = """You must call a tool. Do not answer from memory.
When a tool result is already present, answer from that result only, in the language of the question.
Copy numbers and arrows exactly. Cite only returned identifiers.
If statut is ambigu, do not pick one value. If statut is aucune, say the information is absent from the documents.
A result with fait_valide false is not a validated fact."""

APPELS_MODELE = 6
LIMITE_RECURSION = 20


def creer_agent():
    """Construit l'agent sans outil d'écriture et avec un nombre d'appels borné."""
    modele = ChatOllama(
        model=MODELE_OLLAMA,
        temperature=0,
        num_ctx=FENETRE,
        num_predict=JETONS_REPONSE,
        base_url="http://127.0.0.1:11434",
    )
    return create_agent(
        modele,
        tools=OUTILS,
        system_prompt=CONSIGNE,
        middleware=[
            ModelCallLimitMiddleware(run_limit=APPELS_MODELE, exit_behavior="end")
        ],
    )


def journal(messages) -> list[dict]:
    """Relève les outils réellement appelés, dans l'ordre."""
    appels = []
    par_id = {}
    for message in messages:
        for appel in getattr(message, "tool_calls", None) or []:
            entree = {
                "outil": appel.get("name"),
                "arguments": appel.get("args") or {},
                "resultat": None,
                "erreur": None,
            }
            par_id[appel.get("id")] = entree
            appels.append(entree)
        if getattr(message, "type", "") == "tool":
            entree = par_id.get(getattr(message, "tool_call_id", None))
            if entree is None:
                entree = {"outil": getattr(message, "name", None), "arguments": {}, "resultat": None, "erreur": None}
                appels.append(entree)
            try:
                entree["resultat"] = json.loads(message.content)
            except (TypeError, json.JSONDecodeError):
                entree["resultat"] = {"statut": "illisible", "contenu": str(message.content)[:500]}
                entree["erreur"] = "résultat d'outil non JSON"
    return appels


def texte_final(messages) -> str:
    """Dernier texte de l'assistant, hors appels d'outils."""
    for message in reversed(messages):
        if getattr(message, "type", "") == "ai" and (message.content or "").strip():
            return str(message.content).strip()
    return ""


def nombres(texte: str) -> list[str]:
    """Nombres présents dans une réponse."""
    return re.findall(r"\d+(?:[.,]\d+)?", texte)


def meme_formule(valeur: str, reponse: str) -> bool:
    """Reconnaît une formule recopiée malgré les espaces et le LaTeX."""
    def norm(texte: str) -> str:
        return (
            texte.replace("\\cdot", "·")
            .replace("\\", "")
            .replace("$", "")
            .replace(" ", "")
            .replace("{", "")
            .replace("}", "")
        )
    return norm(valeur) in norm(reponse)


def valeurs_cellules(resultat: dict) -> list[dict]:
    """Cellules renvoyées par une lecture de tableau."""
    contenu = resultat.get("contenu")
    if isinstance(contenu, dict) and "valeur" in contenu:
        return [contenu]
    if isinstance(contenu, list) and contenu and isinstance(contenu[0], dict) and "valeur" in contenu[0]:
        return contenu
    return []


def juger(question: str, reponse: str, appels: list[dict]) -> list[dict]:
    """Contrôle la réponse à partir des résultats d'outils, pas du recouvrement lexical."""
    if not appels:
        return [
            {
                "statut": "non justifiee",
                "detail": "aucun outil appelé : le texte vient de la mémoire du modèle",
                "reference": None,
            }
        ]
    jugements = []
    lectures = [
        appel for appel in appels
        if appel["outil"] == "lookup_table_value" and isinstance(appel.get("resultat"), dict)
    ]
    for lecture in lectures:
        resultat = lecture["resultat"]
        cellules = valeurs_cellules(resultat)
        presentes = [
            cellule for cellule in cellules
            if cellule.get("valeur") and (
                str(cellule["valeur"]) in reponse or meme_formule(str(cellule["valeur"]), reponse)
            )
        ]
        if resultat.get("statut") == "unique" and len(presentes) == 1:
            jugements.append(
                {
                    "statut": "verifiee",
                    "detail": f"valeur {presentes[0]['valeur']} recopiée depuis la cellule unique",
                    "reference": presentes[0].get("reference"),
                }
            )
        elif resultat.get("statut") == "ambigu" and len(cellules) > 1 and len(presentes) == 1:
            jugements.append(
                {
                    "statut": "non justifiee",
                    "detail": "une seule valeur a été retenue alors que l'outil a signalé une ambiguïté",
                    "reference": presentes[0].get("reference"),
                }
            )
        elif resultat.get("statut") == "ambigu" and len(presentes) > 1:
            jugements.append(
                {
                    "statut": "ambiguite conservee",
                    "detail": f"{len(presentes)} cellules recopiées, aucune choisie comme réponse unique",
                    "reference": None,
                }
            )
    extraits = []
    for appel in appels:
        resultat = appel.get("resultat")
        if not isinstance(resultat, dict) or appel["outil"] != "lookup_figure_relations":
            continue
        for relation in resultat.get("contenu") or []:
            if isinstance(relation, dict) and relation.get("extrait"):
                extraits.append(relation["extrait"])
    from relations_figures import relations_pour_question
    from retrieve_figures import figures_mentionnees
    from verifier_relations import evaluer_reponse, identifiant_relation

    figures = figures_mentionnees(question)
    evaluation = evaluer_reponse(
        question,
        reponse,
        relations_pour_question(question, figures or None),
        appels,
    )
    for element in evaluation.couvertes:
        relation = element["relation"]
        jugements.append(
            {
                "statut": "verifiee",
                "detail": element["nature"],
                "reference": {
                    "figure_id": relation.get("figure_id"),
                    "page": relation.get("page"),
                    "document": relation.get("document"),
                    "relation_id": identifiant_relation(relation),
                    "extrait": relation.get("extrait"),
                },
            }
        )
    for message in evaluation.contradictions:
        jugements.append({"statut": "non justifiee", "detail": message, "reference": None})
    autorises = set(nombres(question))
    for appel in appels:
        resultat = appel.get("resultat")
        if not isinstance(resultat, dict):
            continue
        for cellule in valeurs_cellules(resultat):
            if cellule.get("valeur"):
                autorises.add(str(cellule["valeur"]))
            reference = cellule.get("reference") or {}
            if reference.get("page"):
                autorises.add(str(reference["page"]))
        for extrait in extraits:
            autorises.update(nombres(extrait))
        for page in re.findall(r'"page": "(\d+)"', json.dumps(resultat)):
            autorises.add(page)
    for nombre in nombres(reponse):
        if nombre in autorises:
            continue
        if any(
            isinstance(appel.get("resultat"), dict)
            and re.search(
                rf"(?<!\d){re.escape(nombre)}(?!\d)",
                json.dumps(appel["resultat"], ensure_ascii=False),
            )
            for appel in appels
        ):
            continue
        jugements.append(
            {
                "statut": "non justifiee",
                "detail": f"nombre {nombre} absent des résultats d'outils",
                "reference": None,
            }
        )
    if not jugements:
        jugements.append(
            {
                "statut": "non verifiable",
                "detail": "aucun nombre ni extrait intégral ne confirme la réponse",
                "reference": None,
            }
        )
    uniques = []
    vus = set()
    for jugement in jugements:
        cle = (jugement["statut"], jugement["detail"])
        if cle in vus:
            continue
        vus.add(cle)
        uniques.append(jugement)
    return uniques


def interroger(agent, question: str) -> dict:
    """Exécute une question et conserve la trace des outils."""
    debut = time.perf_counter()
    erreur = None
    messages = []
    try:
        resultat = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": LIMITE_RECURSION},
        )
        messages = resultat.get("messages", [])
    except Exception as exc:
        erreur = message_sans_secret(exc)
    duree = time.perf_counter() - debut
    appels = journal(messages)
    reponse = texte_final(messages)
    return {
        "reponse": reponse,
        "appels": appels,
        "jugements": juger(question, reponse, appels),
        "erreur": erreur,
        "duree": duree,
        "messages": len(messages),
    }


def afficher(question: str, resultat: dict) -> None:
    """Affiche les outils, les résultats, la réponse et le contrôle."""
    print(f"Question : {question}")
    print(f"Outils appelés : {len(resultat['appels'])}")
    if not resultat["appels"]:
        print("    aucun")
    for rang, appel in enumerate(resultat["appels"], start=1):
        print(f"{rang}. {appel['outil']} {json.dumps(appel['arguments'], ensure_ascii=False)}")
        contenu = appel.get("resultat") or {}
        print(f"    statut : {contenu.get('statut')}")
        print(f"    fait_valide : {contenu.get('fait_valide')}")
        if contenu.get("incertitudes"):
            print(f"    incertitudes : {contenu['incertitudes']}")
        apercu = json.dumps(contenu.get("contenu"), ensure_ascii=False)
        print(f"    contenu : {apercu[:700]}")
        if appel.get("erreur"):
            print(f"    erreur outil : {appel['erreur']}")
    print("Réponse :")
    print(resultat["reponse"] or "(vide)")
    print("Citations :")
    for jugement in resultat["jugements"]:
        print(f"- {jugement['statut']} | {jugement['detail']}")
    if resultat["erreur"]:
        print(f"Erreur : {resultat['erreur']}")
    print(f"Messages : {resultat['messages']}")
    print(f"Temps : {resultat['duree']:.1f} s")


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print('Usage : python src/agent_langchain.py "votre question"')
        raise SystemExit(1)
    charger_environnement()
    agent = creer_agent()
    afficher(question, interroger(agent, question))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
