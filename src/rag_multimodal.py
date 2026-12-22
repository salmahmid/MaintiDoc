"""RAG multimodal : sélection des sources, budget de tokens et citations vérifiées."""

import json
import re
import sys
import time
import unicodedata
import urllib.request
from urllib.error import HTTPError, URLError

from read_pdf import CHEMIN_PDF, charger_documents
from reglages import charger_environnement, creer_modele, message_sans_secret
from lire_tableaux import colonne_confirmee
from relations_figures import relations_validees
from reponse_structuree import bloc_faits, repondre_si_preuve
from retrieve_multimodal import cle_conservation, recuperer_sources, vecteur_question

MODELE_OLLAMA = "qwen2.5:3b"
URL_CHAT = "http://127.0.0.1:11434/api/chat"
URL_GENERATION = "http://127.0.0.1:11434/api/generate"
FENETRE = 4096
JETONS_REPONSE = 400
CONSIGNE = """Tu es l'assistant documentaire MaintiDoc.
Réponds uniquement à partir des passages fournis.
Si les passages ne contiennent pas la réponse, dis que l'information est absente des documents. N'invente aucun fait, numéro, page, figure ou tableau.
Décris chaque connexion dans le sens écrit par le passage, de son origine vers sa destination.
Un passage marqué « éléments observés dans l'image » décrit le dessin.
Un passage marqué « explications issues du texte du PDF » vient du texte du PDF, pas d'une étiquette du dessin.
Ne présente pas une explication documentaire comme un élément visible.
N'ajoute aucune cause ou conséquence qui n'est pas écrite dans les passages.
Ne présente pas une hypothèse comme un fait.
Réponds d'abord par un paragraphe dans la langue de la question.
Traduis un passage si nécessaire, sans changer l'origine ni la destination d'une connexion.
Si la valeur demandée est écrite dans une ligne de tableau, utilise cette ligne.
Après le paragraphe, cite les passages réellement utilisés, une ligne par fait :
[S1] fait soutenu par ce passage
N'ajoute aucune ligne de citation dont le fait n'est pas écrit dans le passage."""

MOTS_VIDES = {
    "the", "a", "an", "of", "in", "on", "and", "or", "to", "for", "with", "from",
    "is", "are", "was", "be", "by", "as", "at", "that", "this", "it", "its",
    "how", "what", "which", "does", "do", "not", "into", "over", "than",
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "dans",
    "sur", "que", "qui", "est", "sont", "par", "pour", "avec", "dans",
    "comment", "quel", "quelle", "quels", "quelles", "ce", "ces", "ne", "pas",
    "au", "aux", "en", "il", "elle", "son", "sa", "ses", "leur", "plus",
}
VARIABLES = {"q", "k", "v", "h", "n"}
GABARIT = ""


def pages_du_pdf() -> set[str]:
    """Numéros de page réellement présents dans le PDF."""
    documents = charger_documents(CHEMIN_PDF)
    return {str(document.metadata.get("page_label")) for document in documents}


def verifier_pages(sources: list[dict], pages_valides: set[str]) -> None:
    """Refuse une source dont la page n'existe pas dans le PDF."""
    for source in sources:
        if source["page"] not in pages_valides:
            raise RuntimeError(
                f"Page citée absente du PDF : {source['page']} ({source['identifiant']})"
            )


def reference(source: dict) -> str:
    """Décrit une source avec les seuls identifiants stockés."""
    morceaux = [
        f"Type : {source['type_source']}",
        f"Document : {source['document']}",
        f"Page : {source['page']}",
    ]
    if source.get("figure_id"):
        morceaux.append(f"Figure : {source['figure_id']}")
    if source.get("partie"):
        morceaux.append(f"Partie : {source['partie']}")
    if source.get("table_number"):
        morceaux.append(f"Tableau : {source['table_number']}")
    if source.get("row_id"):
        morceaux.append(f"Ligne : {source['row_id']}")
    if source.get("passage_id"):
        morceaux.append(f"Passage : {source['passage_id']}")
    return ". ".join(morceaux) + "."


def marque_passage(source: dict) -> str:
    """Indique au modèle l'origine du passage."""
    if source["type_source"] == "description" and source.get("partie") == "visible":
        return "éléments observés dans l'image"
    if source["type_source"] == "description":
        return "explications issues du texte du PDF"
    if source["type_source"] == "legende":
        return "légende documentaire de la figure"
    if source["type_source"] == "tableau":
        return "ligne de tableau validé"
    return "texte du document"


def construire_message(question: str, retenues: list[dict], ecartees: list[dict]) -> str:
    """Assemble les passages gardés et signale ceux écartés sans recopier leur texte."""
    blocs = []
    for rang, source in enumerate(retenues, start=1):
        source["citation"] = f"S{rang}"
        blocs.append(
            f"[{source['citation']}] {marque_passage(source)}. {reference(source)}\n{source['texte']}"
        )
    if ecartees:
        lignes = ["Passages écartés pour dépassement du budget de tokens. Leur texte n'est pas fourni :"]
        for rang, source in enumerate(ecartees, start=1):
            lignes.append(f"[E{rang}] {reference(source)}")
        blocs.append("\n".join(lignes))
    corps = "\n\n".join(blocs) if blocs else "Aucun passage disponible."
    faits = bloc_faits(question)
    if faits:
        corps = f"{faits}\n\n{corps}"
    return f"Question :\n{question}\n\nPassages :\n\n{corps}"


def rendre_gabarit(systeme: str, utilisateur: str) -> str:
    """Reconstruit le prompt chat tel que le modèle Qwen le reçoit."""
    return GABARIT.format(systeme=systeme, utilisateur=utilisateur)


def appeler_ollama(url: str, requete: dict) -> dict:
    """Envoie une requête JSON à Ollama et relit la réponse."""
    demande = urllib.request.Request(
        url,
        data=json.dumps(requete).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(demande, timeout=180) as reponse:
            return json.load(reponse)
    except HTTPError as erreur:
        detail = erreur.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Ollama a répondu {erreur.code} : {detail}") from erreur
    except URLError as erreur:
        raise RuntimeError(f"Ollama est injoignable : {erreur}") from erreur


def compter_tokens(texte: str) -> int:
    """Compte les tokens avec le tokenizer réel de Qwen via Ollama."""
    contenu = appeler_ollama(
        URL_GENERATION,
        {
            "model": MODELE_OLLAMA,
            "prompt": texte,
            "raw": True,
            "stream": False,
            "options": {"temperature": 0, "num_predict": 1},
        },
    )
    compte = contenu.get("prompt_eval_count")
    if not isinstance(compte, int):
        raise RuntimeError("Ollama n'a pas renvoyé le nombre de tokens du prompt.")
    return compte


def calibrer_gabarit() -> int:
    """Mesure l'écart entre le gabarit reconstruit et le prompt réellement envoyé."""
    global GABARIT
    systeme = "S"
    utilisateur = "U"
    modeles = {
        "colle": "<|im_start|>system\n{systeme}<|im_end|>\n<|im_start|>user\n{utilisateur}<|im_end|>\n<|im_start|>assistant\n",
        "systeme_separe": "<|im_start|>system\n{systeme}\n<|im_end|>\n<|im_start|>user\n{utilisateur}<|im_end|>\n<|im_start|>assistant\n",
        "sans_newline_final": "<|im_start|>system\n{systeme}<|im_end|>\n<|im_start|>user\n{utilisateur}<|im_end|>\n<|im_start|>assistant",
    }
    contenu = appeler_ollama(
        URL_CHAT,
        {
            "model": MODELE_OLLAMA,
            "stream": False,
            "messages": [
                {"role": "system", "content": systeme},
                {"role": "user", "content": utilisateur},
            ],
            "options": {"temperature": 0, "num_ctx": FENETRE, "num_predict": 1},
        },
    )
    compte_chat = contenu.get("prompt_eval_count")
    if not isinstance(compte_chat, int):
        raise RuntimeError("Calibration impossible : prompt_eval_count absent.")
    ecarts = {}
    for nom, modele in modeles.items():
        ecarts[nom] = compte_chat - compter_tokens(modele.format(systeme=systeme, utilisateur=utilisateur))
    nom = min(ecarts, key=lambda cle: abs(ecarts[cle]))
    GABARIT = modeles[nom]
    return ecarts[nom]


def budget_prompt(ecart_gabarit: int) -> int:
    """Laisse dans la fenêtre la place réservée à la réponse."""
    return FENETRE - JETONS_REPONSE - max(ecart_gabarit, 0)


def reduire_au_budget(question: str, sources: list[dict], budget: int) -> dict:
    """Retire les passages les moins prioritaires tant que le prompt dépasse le budget."""
    retenues = list(sources)
    ecartees = []
    while True:
        message = construire_message(question, retenues, ecartees)
        nombre = compter_tokens(rendre_gabarit(CONSIGNE, message))
        if nombre <= budget or not retenues:
            return {"retenues": retenues, "ecartees": ecartees, "tokens": nombre, "budget": budget}
        index = min(range(len(retenues)), key=lambda rang: cle_conservation(retenues[rang], rang))
        retiree = retenues.pop(index)
        retiree["motif"] = "dépassement du budget de tokens"
        ecartees.append(retiree)


def interroger_qwen(question: str, sources: list[dict], ecartees: list[dict]) -> tuple[str, float, int]:
    """Envoie le contexte à Qwen et retourne la réponse, la durée et les tokens."""
    requete = {
        "model": MODELE_OLLAMA,
        "stream": False,
        "messages": [
            {"role": "system", "content": CONSIGNE},
            {"role": "user", "content": construire_message(question, sources, ecartees)},
        ],
        "options": {"temperature": 0, "num_ctx": FENETRE, "num_predict": JETONS_REPONSE},
    }
    debut = time.perf_counter()
    contenu = appeler_ollama(URL_CHAT, requete)
    duree = time.perf_counter() - debut
    message = contenu.get("message", {}).get("content", "").strip()
    if not message:
        raise RuntimeError("Ollama n'a renvoyé aucun texte.")
    return message, duree, contenu.get("prompt_eval_count") or 0


def plier(texte: str) -> str:
    """Minuscules sans accents, pour comparer une affirmation et un passage."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(caractere for caractere in decompose if unicodedata.category(caractere) != "Mn")


def jetons(texte: str) -> list[str]:
    """Découpe un texte en mots et en nombres."""
    return re.findall(r"[a-z0-9]+(?:[./^_-][a-z0-9]+)*", plier(texte))


def discriminants(texte: str) -> list[str]:
    """Garde les termes qui peuvent réellement rattacher une affirmation à un passage."""
    gardes = []
    for jeton in jetons(texte):
        if jeton in MOTS_VIDES:
            continue
        if jeton.isdigit() or any(caractere.isdigit() for caractere in jeton):
            gardes.append(jeton)
            continue
        if len(jeton) >= 3 or jeton in VARIABLES:
            gardes.append(jeton)
    return gardes


def terme_present(terme: str, vocabulaire: set[str]) -> bool:
    """Accepte le terme exact ou un préfixe commun assez long pour limiter les homonymes."""
    if terme in vocabulaire:
        return True
    if len(terme) < 5:
        return False
    return any(
        (mot.startswith(terme) or terme.startswith(mot)) and min(len(mot), len(terme)) >= 5
        for mot in vocabulaire
    )


def termes_contenu(texte: str) -> list[str]:
    """Retire les nombres : un nombre partagé ne suffit pas à soutenir une affirmation."""
    return [
        terme
        for terme in discriminants(texte)
        if not re.fullmatch(r"\d+(?:[.,]\d+)?", terme)
    ]


def compter_termes(affirmation: str, texte: str) -> int:
    """Compte les termes non numériques de l'affirmation retrouvés dans le passage."""
    vocabulaire = set(jetons(texte))
    return sum(terme_present(terme, vocabulaire) for terme in termes_contenu(affirmation))


def affirmation_factuelle(texte: str) -> str:
    """Retire les identifiants de citation avant de contrôler les nombres."""
    sans_identifiant = re.sub(r"\[S\d+\]", " ", texte)
    sans_identifiant = re.sub(r"\bS\d+\b", " ", sans_identifiant)
    return re.sub(r"\b(?:row|page|figure|table)_\d+\b", " ", sans_identifiant)


def nombres_absents(affirmation: str, source: dict) -> list[str]:
    """Repère un nombre de l'affirmation qui n'est ni dans le passage ni dans sa référence."""
    autorises = {str(source.get("page") or ""), str(source.get("table_number") or "")}
    texte = source.get("texte", "")
    absents = []
    for nombre in re.findall(r"\d+(?:[.,]\d+)?", affirmation_factuelle(affirmation)):
        if nombre in autorises:
            continue
        if re.search(rf"(?<!\d){re.escape(nombre)}(?!\d)", texte):
            continue
        absents.append(nombre)
    return absents


def nettoyer_affirmation(texte: str) -> str:
    """Enlève un identifiant répété au début d'une affirmation."""
    return re.sub(r"^(?:\[?S\d+\]?\s*\|\s*)+", "", texte).strip()


def est_constat_absence(phrase: str) -> bool:
    """Reconnaît un refus explicite, qui n'a pas à citer un passage."""
    texte = plier(phrase)
    return any(
        morceau in texte
        for morceau in (
            "information est absente",
            "absente des documents",
            "pas presente",
            "pas ete trouvee",
            "n a pas ete trouvee",
            "not mentioned",
            "not present",
            "not found",
            "do not contain",
            "does not contain",
            "no information",
            "insufficient",
        )
    )


def identifiants_de_ligne(ligne: str) -> list[str]:
    """Lit les identifiants d'une ligne qui ne contient qu'une liste de citations."""
    if re.fullmatch(r"(?:\[[^\]]+\]\s*)+", ligne) and re.search(r"\[S\d+\]", ligne):
        return re.findall(r"S\d+", ligne)
    return []


def parser_affirmations(reponse: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Extrait les affirmations citées et les phrases qui ne citent aucun passage."""
    citees = []
    sans_appui = []
    paragraphe = []
    for ligne in reponse.splitlines():
        ligne = ligne.strip()
        if not ligne or re.match(r"(?i)^(reponse|affirmations)\s*:\s*$", ligne):
            continue
        if re.match(r"(?i)^[-*]?\s*aucune\s*\.?\s*$", ligne):
            continue
        identifiants = identifiants_de_ligne(ligne)
        if identifiants:
            texte = " ".join(paragraphe).strip()
            if texte:
                for identifiant in identifiants:
                    citees.append((identifiant, texte))
                paragraphe = []
            continue
        correspondance = re.match(r"^[-*]?\s*\[(S\d+)\]\s*(.+)$", ligne)
        if correspondance:
            texte = " ".join(paragraphe).strip() or nettoyer_affirmation(correspondance.group(2))
            if texte and not re.fullmatch(r"(?i)aucune\.?", texte):
                citees.append((correspondance.group(1), texte))
            continue
        correspondance = re.match(r"^[-*]?\s*(S\d+)\s*\|\s*(.+)$", ligne)
        if correspondance:
            texte = nettoyer_affirmation(correspondance.group(2))
            if texte and not re.fullmatch(r"(?i)aucune\.?", texte):
                citees.append((correspondance.group(1), texte))
            continue
        paragraphe.append(ligne)
    reste = " ".join(paragraphe).strip()
    if reste and not any(reste == affirmation for _, affirmation in citees):
        sans_appui.append(reste)
    return citees, sans_appui


def verifier_citations(reponse: str, sources: list[dict]) -> dict:
    """Contrôle les identifiants cités et leur correspondance avec les passages fournis."""
    citees, sans_appui = parser_affirmations(reponse)
    par_identifiant = {source.get("citation"): source for source in sources}
    verifiees = []
    for identifiant, affirmation in citees:
        source = par_identifiant.get(identifiant)
        if source is None:
            verifiees.append(
                {
                    "identifiant": identifiant,
                    "affirmation": affirmation,
                    "statut": "absente",
                    "reference": None,
                    "detail": "identifiant absent des passages fournis",
                }
            )
            continue
        contenu = compter_termes(affirmation, source["texte"])
        meilleur_autre = 0
        for autre in sources:
            if autre.get("citation") == identifiant:
                continue
            meilleur_autre = max(meilleur_autre, compter_termes(affirmation, autre["texte"]))
        nombres = nombres_absents(affirmation, source)
        termes = termes_contenu(affirmation)
        if nombres:
            statut = "non justifiée"
            detail = "nombre absent du passage cité : " + ", ".join(nombres)
        elif termes and contenu == 0:
            statut = "non justifiée"
            detail = "le passage ne partage aucun terme de l'affirmation hors nombres"
        elif not termes:
            statut = "non verifiable"
            detail = "l'affirmation ne reprend qu'un nombre, sans correspondance exacte établie"
        elif source.get("row_id") and (
            detail_cellule := colonne_confirmee(affirmation, source["row_id"])
        ):
            statut = "verifiee"
            detail = detail_cellule
        elif any(
            relation["extrait"]
            and relation["extrait"] in affirmation
            and relation["extrait"] in source["texte"]
            for relation in relations_validees()
        ):
            statut = "verifiee"
            detail = "extrait intégral repris d'une description validée présente dans le passage cité"
        elif meilleur_autre > contenu:
            statut = "non verifiable"
            detail = (
                f"recouvrement lexical seulement : {contenu} terme(s) cités, "
                f"{meilleur_autre} dans un autre passage"
            )
        else:
            statut = "non verifiable"
            detail = (
                f"recouvrement lexical de {contenu} terme(s), "
                "insuffisant pour établir le fait"
            )
        verifiees.append(
            {
                "identifiant": identifiant,
                "affirmation": affirmation,
                "statut": statut,
                "reference": reference(source),
                "detail": detail,
            }
        )
    for phrase in sans_appui:
        if est_constat_absence(phrase):
            continue
        verifiees.append(
            {
                "identifiant": None,
                "affirmation": phrase,
                "statut": "non justifiée",
                "reference": None,
                "detail": "affirmation sans identifiant de passage",
            }
        )
    return {"verifications": verifiees}


def afficher_source(source: dict) -> None:
    """Affiche une source et le score qui lui correspond."""
    print(f"    {reference(source)}")
    if source.get("score") is not None and source["type_source"] in {"texte", "tableau"}:
        print(f"    Similarité E5 : {source['score']:.4f}")
    elif source.get("score_selection") is not None:
        print(f"    Score de sélection par la légende : {source['score_selection']:.4f}")
    elif source.get("score") is not None:
        print(f"    Similarité E5 : {source['score']:.4f}")
    print(f"    Identifiant stocké : {source['identifiant']}")


def afficher(question, resultat, preparation, budget) -> None:
    """Affiche la sélection, le budget, la réponse et le contrôle des citations."""
    detail = preparation["detail"]
    if resultat.get("mode"):
        print(f"Mode : {resultat['mode']}")
    print(f"Question : {question}")
    print(f"Besoin documentaire : {preparation['besoin']}")
    print(f"Décision figure : {preparation['raison_figure']}")
    print(
        "Scores E5 : "
        f"texte {formater_score(detail.get('meilleur_texte'))}, "
        f"tableau {formater_score(detail.get('meilleur_tableau'))}, "
        f"légende la plus proche {formater_score(detail.get('meilleure_legende'))} "
        f"({detail.get('figure_legende')})"
    )
    if detail.get("avantage_legende") is not None:
        print(
            "Avantage de la légende : "
            f"{detail['avantage_legende']:.4f} ; écart interne concurrent : "
            f"{detail['ecart_concurrent']:.4f} ({detail.get('famille_concurrente')})"
        )
    print(
        f"Tokens du prompt : {budget['tokens']} estimés, "
        f"{resultat['tokens_reels']} mesurés par Ollama. "
        f"Budget : {budget['budget']}. Fenêtre : {FENETRE}. "
        f"Réserve de réponse : {JETONS_REPONSE}."
    )
    print()
    print("Sources retrouvées :")
    for source in preparation["sources"]:
        afficher_source(source)
        print()
    if preparation["tableaux_refuses"]:
        print("Tableaux refusés :")
        for source in preparation["tableaux_refuses"]:
            afficher_source(source)
            print()
    print("Sources retenues :")
    if not budget["retenues"]:
        print("    aucune")
    for source in budget["retenues"]:
        print(f"[{source.get('citation', '?')}]")
        afficher_source(source)
        print()
    if budget["ecartees"]:
        print("Sources écartées pour dépassement de budget :")
        for source in budget["ecartees"]:
            afficher_source(source)
            print()
    print("Réponse :")
    print(resultat["reponse"])
    print()
    print("Citations :")
    if not resultat["analyse"]["verifications"]:
        print("    aucune affirmation structurée")
    for verification in resultat["analyse"]["verifications"]:
        print(f"- {verification['statut']} | {verification['identifiant']} | {verification['affirmation']}")
        print(f"    {verification['detail']}")
        if verification["reference"]:
            print(f"    {verification['reference']}")
    citees = {
        verification["identifiant"]
        for verification in resultat["analyse"]["verifications"]
        if verification["statut"] == "verifiee" and verification["identifiant"]
    }
    print()
    print(f"Sources consultées : {len(budget['retenues'])}")
    print(f"Sources citées avec appui valide : {len(citees)}")
    print(f"Temps de recherche : {resultat['duree_recherche']:.1f} s")
    print(f"Temps de génération : {resultat['duree_generation']:.1f} s")


def formater_score(score) -> str:
    """Affiche un score E5, ou son absence."""
    if score is None:
        return "absent"
    return f"{score:.4f}"


def preparation_preuve(mode: str) -> dict:
    """Préparation vide quand la réponse vient d'une preuve structurée."""
    return {
        "besoin": mode,
        "raison_figure": "preuve structurée, sans réécriture par le modèle",
        "detail": {},
        "sources": [],
        "tableaux_refuses": [],
    }


def repondre_simple(question: str, modele, pages_valides: set[str], budget_tokens: int) -> dict:
    """Exécute une seule demande : preuve structurée, sinon recherche et génération."""
    preuve = repondre_si_preuve(question)
    if preuve is not None:
        return {
            "mode": preuve["mode"],
            "preparation": preparation_preuve(preuve["mode"]),
            "budget": {
                "retenues": [],
                "ecartees": [],
                "tokens": 0,
                "budget": budget_tokens,
            },
            "reponse": preuve["texte"],
            "analyse": {"verifications": preuve["verifications"]},
            "tokens_reels": 0,
            "duree_recherche": preuve["duree"],
            "duree_generation": 0.0,
        }
    debut = time.perf_counter()
    preparation = recuperer_sources(question, vecteur_question(modele, question))
    verifier_pages(preparation["sources"], pages_valides)
    duree_recherche = time.perf_counter() - debut
    budget = reduire_au_budget(question, preparation["sources"], budget_tokens)
    verifier_pages(budget["retenues"], pages_valides)
    if not budget["retenues"]:
        return {
            "preparation": preparation,
            "budget": budget,
            "reponse": "L'information est absente des documents : aucun passage n'a été retenu.",
            "analyse": {"verifications": []},
            "tokens_reels": budget["tokens"],
            "duree_recherche": duree_recherche,
            "duree_generation": 0.0,
        }
    reponse, duree_generation, tokens_reels = interroger_qwen(
        question, budget["retenues"], budget["ecartees"]
    )
    return {
        "preparation": preparation,
        "budget": budget,
        "reponse": reponse,
        "analyse": verifier_citations(reponse, budget["retenues"]),
        "tokens_reels": tokens_reels,
        "duree_recherche": duree_recherche,
        "duree_generation": duree_generation,
    }


def repondre(question: str, modele, pages_valides: set[str], budget_tokens: int) -> dict:
    """Vérifie séparément les sous-demandes clairement séparées."""
    from questions_composites import assembler, decomposition, marquer_incertitude

    analyse = decomposition(question)
    if not analyse["incertaine"] and len(analyse["demandes"]) >= 2:
        resultats = [
            repondre_simple(demande, modele, pages_valides, budget_tokens)
            for demande in analyse["demandes"]
        ]
        return assembler(question, analyse["demandes"], resultats, budget_tokens)
    return marquer_incertitude(
        repondre_simple(question, modele, pages_valides, budget_tokens),
        analyse,
    )


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print('Usage : python src/rag_multimodal.py "votre question"')
        raise SystemExit(1)

    charger_environnement()
    ecart = calibrer_gabarit()
    pages_valides = pages_du_pdf()
    modele = creer_modele()
    resultat = repondre(question, modele, pages_valides, budget_prompt(ecart))
    print(f"Écart de gabarit mesuré : {ecart} token(s).")
    afficher(question, resultat, resultat["preparation"], resultat["budget"])


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
