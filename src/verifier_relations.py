"""Vérifie une reformulation contre les relations déjà validées.

La comparaison porte sur la source, la destination, le sens et le type.
Elle n'utilise ni embedding ni similarité lexicale globale.
"""

import hashlib
import re

from relations_figures import plier, relations_validees

MOTS_VIDES = frozenset(
    """
    a an the of to into onto in on for by and or but as at from with within
    up down over under above below between through then than this that these
    those its it he she they them their his her our your my we you
    is are was were be been being do does did not no nor via per each
    where when how what which who why also only just directly
    le la les un une des du de dans vers sur sous avec sans plus
    ne pas est sont qui que dont ce cet cette ces il elle ils elles
    se sa son ses leur leurs au aux en y ou et mais donc car ni si
    par une the block bloc part partie
    connect connects connecting connection connections
    rejoint rejoignent relie relient
    enter enters entering entre entrent
    join joins joining feed feeds
    goes going go monte montent
    placed place placee beside next
    """.split()
)
TRADUCTIONS = {
    "superieur": "upper",
    "inferieur": "lower",
    "empilement": "stack",
    "pile": "stack",
    "accolade": "bracket",
    "situe": "located",
    "juste": "just",
    "dessus": "above",
    "gauche": "left",
    "droite": "right",
    "sortie": "output",
    "courbe": "curved",
    "fleche": "arrow",
    "contourne": "bypasses",
    "branche": "branch",
    "verticale": "vertically",
    "distincte": "separate",
    "separee": "separate",
    "principale": "main",
    "colonne": "column",
    "ligne": "line",
    "directement": "directly",
    "cote": "beside",
    "masque": "masked",
}
PAIRES = tuple(TRADUCTIONS.items()) + (
    ("branche", "branching"),
    ("branche", "branches"),
    ("verticale", "vertical"),
    ("contourne", "bypass"),
    ("contourne", "bypassing"),
    ("fleche", "arrows"),
)
MARQUEURS_TYPE = {
    "residuelle": (
        "residuelle", "residual", "residuals", "courbe", "curved",
        "contourne", "bypasses", "bypass", "bypassing",
    ),
    "branche_separee": (
        "separee", "separate", "distincte", "branch", "branche", "branching", "branches",
    ),
    "annotation": ("accolade", "bracket", "beside", "cote"),
    "fleche": ("fleche", "arrow", "arrows"),
    "entree": ("entre", "enters", "entering", "enter"),
    "sortie": ("sortie", "output"),
}
VERBES = (
    "connect", "connects", "connecting", "rejoint", "rejoignent", "relie", "relient",
    "enter", "enters", "entering", "entre", "entrent", "join", "joins", "joining",
    "feed", "feeds", "branch", "branches", "branching", "monte", "montent",
    "goes", "going", "go", "bypass", "bypasses", "bypassing", "contourne", "contournent",
)
MARQUEURS_ANNOTATION = ("beside", "cote", "bracket", "accolade", "placed", "placee")
PASSIFS = (
    "entered by", "rejoint par", "joined by", "fed by", "reached by",
    "recoit", "recoivent", "receives", "received",
)
NEGATIONS = ("not", "ne", "pas", "without", "sans", "no", "aucun", "aucune")


class EvaluationRelations:
    """Résultat du contrôle relationnel, sans décider encore du statut global."""

    def __init__(self) -> None:
        self.couvertes = []
        self.attendues = []
        self.contradictions = []
        self.incertaines = []
        self.non_soutenues = []
        self.manquantes = []


def identifiant_relation(relation: dict) -> str:
    """Identifiant stable, dérivé de la relation validée, sans modifier son JSON."""

    def bout(valeur: str) -> str:
        texte = re.sub(r"[^a-z0-9]+", "-", normaliser_bout(valeur)).strip("-")
        return texte or "nd"

    empreinte = hashlib.sha256((relation.get("extrait") or "").encode("utf-8")).hexdigest()[:8]
    return (
        f"{relation.get('figure_id')}:{relation.get('type')}:"
        f"{bout(relation.get('source') or '')}:{bout(relation.get('destination') or '')}:{empreinte}"
    )


def normaliser_texte(texte: str) -> str:
    """Minuscules, sans accents ni ponctuation, pour comparer des libellés."""
    texte = plier(texte).replace("&", " et ").replace("-", " ")
    texte = texte.replace("'", " ").replace("’", " ")
    texte = re.sub(r"[^a-z0-9\s]", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def normaliser_bout(texte: str) -> str:
    """Retire l'article initial d'un bloc validé."""
    texte = normaliser_texte(texte)
    for article in ("le ", "la ", "les ", "un ", "une ", "the ", "l "):
        if texte.startswith(article):
            texte = texte[len(article):]
            break
    return texte.strip()


def classe_mot(mot: str) -> set[str]:
    """Formes linguistiques contrôlées d'un même mot."""
    groupe = {mot}
    change = True
    while change:
        change = False
        for origine, cible in PAIRES:
            if origine in groupe and cible not in groupe:
                groupe.add(cible)
                change = True
            if cible in groupe and origine not in groupe:
                groupe.add(origine)
                change = True
    return groupe


def mot_present(texte: str, mot: str) -> bool:
    if not mot:
        return False
    return re.search(rf"(?<!\w){re.escape(mot)}(?!\w)", texte) is not None


def generer_formes(cle: str) -> set[str]:
    """Formes entières d'un bloc, y compris l'ordre adjectif-nom."""
    if not cle:
        return set()
    tokens = cle.split()
    formes = {cle}
    traduit = [TRADUCTIONS.get(token, token) for token in tokens]
    formes.add(" ".join(traduit))
    if len(tokens) >= 2 and tokens[-1] in TRADUCTIONS:
        reste = tokens[:-1]
        formes.add(f"{tokens[-1]} {' '.join(reste)}")
        formes.add(f"{TRADUCTIONS[tokens[-1]]} {' '.join(TRADUCTIONS.get(token, token) for token in reste)}")
    if len(tokens) >= 2 and tokens[0] in TRADUCTIONS:
        suite = tokens[1:]
        formes.add(f"{' '.join(suite)} {tokens[0]}")
        formes.add(f"{' '.join(TRADUCTIONS.get(token, token) for token in suite)} {TRADUCTIONS[tokens[0]]}")
    elargi = set()
    for forme in formes:
        elargi.add(forme.replace(" de ", " of "))
        elargi.add(forme.replace("situe juste au dessus", "just above").replace("au dessus", "above"))
        elargi.add(forme.replace("located just above", "just above"))
    formes |= elargi
    return {forme.strip() for forme in formes if forme.strip()}


def determinee(relation: dict) -> bool:
    return bool(relation.get("destination_determinee")) and relation.get("type") not in {
        "explication",
        "masquage",
    }


def meme_relation(gauche: dict, droite: dict) -> bool:
    return (
        gauche.get("figure_id") == droite.get("figure_id")
        and gauche.get("type") == droite.get("type")
        and normaliser_bout(gauche.get("source") or "") == normaliser_bout(droite.get("source") or "")
        and normaliser_bout(gauche.get("destination") or "")
        == normaliser_bout(droite.get("destination") or "")
        and (gauche.get("extrait") or "") == (droite.get("extrait") or "")
    )


def relations_confirmees(relations: list[dict], appels: list[dict]) -> list[dict]:
    """Ne retient qu'une relation renvoyée par lookup_figure_relations."""
    confirmees = []
    vues = set()
    for appel in appels:
        if appel.get("outil") != "lookup_figure_relations":
            continue
        resultat = appel.get("resultat")
        if not isinstance(resultat, dict) or resultat.get("statut") == "ambigu" or not resultat.get("fait_valide"):
            continue
        for item in resultat.get("contenu") or []:
            if not isinstance(item, dict):
                continue
            for relation in relations:
                if not determinee(relation) or not meme_relation(relation, item):
                    continue
                cle = identifiant_relation(relation)
                if cle in vues:
                    continue
                vues.add(cle)
                confirmees.append(relation)
    return confirmees


def phrases(texte: str) -> list[str]:
    return [morceau.strip() for morceau in re.split(r"(?<=[.!?])\s+", texte or "") if morceau.strip()]


def indexer(catalogue: list[dict]) -> tuple[dict, dict]:
    index: dict[str, set[str]] = {}
    affichage: dict[str, str] = {}
    for relation in catalogue:
        for bout in (relation.get("source") or "", relation.get("destination") or ""):
            cle = normaliser_bout(bout)
            if not cle:
                continue
            affichage.setdefault(cle, bout)
            for forme in generer_formes(cle):
                index.setdefault(forme, set()).add(cle)
    return index, affichage


def mentions(phrase: str, index: dict[str, set[str]]) -> list[tuple[int, int, str | None]]:
    """Repère les blocs validés. La forme la plus longue l'emporte."""
    occupes = []
    trouvees = []
    for forme, cles in sorted(index.items(), key=lambda item: len(item[0]), reverse=True):
        motif = re.compile(rf"(?<!\w){re.escape(forme)}(?!\w)")
        for correspondance in motif.finditer(phrase):
            debut, fin = correspondance.span()
            if any(not (fin <= gauche or debut >= droite) for gauche, droite in occupes):
                continue
            occupes.append((debut, fin))
            cle = next(iter(cles)) if len(cles) == 1 else None
            trouvees.append((debut, fin, cle))
    return sorted(trouvees)


def verbe_present(texte: str) -> bool:
    return any(mot_present(texte, verbe) for verbe in VERBES)


def annotation_presente(texte: str) -> bool:
    return any(mot_present(texte, mot) for mot in MARQUEURS_ANNOTATION)


def passif_present(texte: str) -> bool:
    return any(mot_present(texte, mot) if " " not in mot else mot in texte for mot in PASSIFS)


def filtrer_type(candidats: list[dict], phrase: str) -> list[dict]:
    if len(candidats) <= 1:
        return candidats
    presents = {
        type_relation
        for type_relation, mots in MARQUEURS_TYPE.items()
        if any(mot_present(phrase, mot) for mot in mots)
    }
    if "residuelle" in presents:
        presents.discard("fleche")
    if "branche_separee" in presents:
        presents.discard("fleche")
    if not presents:
        return candidats
    filtres = [relation for relation in candidats if relation.get("type") in presents]
    return filtres or candidats


def candidats_sens(catalogue: list[dict], source: str, destination: str, phrase: str) -> list[dict]:
    bruts = [
        relation
        for relation in catalogue
        if normaliser_bout(relation.get("source") or "") == source
        and normaliser_bout(relation.get("destination") or "") == destination
    ]
    return filtrer_type(bruts, phrase)


def libelle(affichage: dict[str, str], cle: str) -> str:
    return affichage.get(cle, cle)


def nier_extrait(relation: dict, phrase: str) -> bool:
    """Repère une affirmation qui renverse une négation écrite dans l'extrait validé."""
    source = normaliser_bout(relation.get("source") or "")
    if not source or not mot_present(phrase, source):
        return False
    if any(mot_present(phrase, mot) for mot in NEGATIONS):
        return False
    extrait = normaliser_texte(relation.get("extrait") or "")
    for segment in re.findall(r"\bpas\b\s+([^.]+)", extrait):
        groupes = []
        for mot in segment.split():
            if len(mot) < 5 or mot in MOTS_VIDES:
                continue
            groupes.append(classe_mot(mot))
        if len(groupes) < 2:
            continue
        if all(any(mot_present(phrase, variante) for variante in groupe) for groupe in groupes):
            return True
    return False


def evaluer_reponse(
    question: str,
    reponse: str,
    relations: list[dict],
    appels: list[dict],
) -> EvaluationRelations:
    """Compare les affirmations dirigées aux relations validées de la figure."""
    evaluation = EvaluationRelations()
    figures = {relation.get("figure_id") for relation in relations if relation.get("figure_id")}
    catalogue = [
        relation
        for relation in relations_validees()
        if relation.get("figure_id") in figures and determinee(relation)
    ]
    evaluation.attendues = relations_confirmees(relations, appels)
    index, affichage = indexer(catalogue)
    couvertes_ids = set()
    textes_autorises = [question]
    for originale in phrases(reponse):
        phrase = normaliser_texte(originale)
        trouvees = mentions(phrase, index)
        claims = []
        for rang, (debut, fin, cle) in enumerate(trouvees[:-1]):
            suivante = trouvees[rang + 1]
            if cle is None or suivante[2] is None:
                continue
            milieu = phrase[fin:suivante[0]]
            if passif_present(milieu):
                claims.append((suivante[2], cle, phrase))
            elif verbe_present(milieu):
                claims.append((cle, suivante[2], phrase))
            elif annotation_presente(milieu):
                if len(cle) <= 2:
                    claims.append((cle, suivante[2], phrase))
                elif len(suivante[2]) <= 2:
                    claims.append((suivante[2], cle, phrase))
                else:
                    claims.append((cle, suivante[2], phrase))
        if claims:
            source, _, _ = claims[0]
            for rang in range(len(trouvees) - 1):
                milieu = phrase[trouvees[rang][1]:trouvees[rang + 1][0]]
                if trouvees[rang + 1][2] and re.search(r"\b(?:and|et)\b(?:\s+\w+){0,3}\s+(?:to|vers|into|dans)\b", milieu):
                    claims.append((source, trouvees[rang + 1][2], phrase))
        if (verbe_present(phrase) or annotation_presente(phrase)) and trouvees and not claims:
            evaluation.incertaines.append(originale)
        for source, destination, phrase_claim in claims:
            retenues = candidats_sens(catalogue, source, destination, phrase_claim)
            if len(retenues) == 1:
                relation = retenues[0]
                cle = identifiant_relation(relation)
                if cle not in couvertes_ids:
                    nature = (
                        "preuve_validee"
                        if (relation.get("extrait") or "") and relation["extrait"] in reponse
                        else "reformulation_verifiee"
                    )
                    evaluation.couvertes.append({"relation": relation, "nature": nature})
                    couvertes_ids.add(cle)
                    textes_autorises.extend(
                        [
                            relation.get("extrait") or "",
                            relation.get("source") or "",
                            relation.get("destination") or "",
                        ]
                    )
                continue
            if len(retenues) > 1:
                evaluation.incertaines.append(originale)
                continue
            inverse = candidats_sens(catalogue, destination, source, phrase_claim)
            if inverse:
                relation = inverse[0]
                evaluation.contradictions.append(
                    "contradiction détectée : le sens validé est "
                    f"{relation['source']} → {relation['destination']} ({relation['figure_id']})"
                )
                continue
            evaluation.contradictions.append(
                "contradiction détectée : "
                f"{libelle(affichage, source)} → {libelle(affichage, destination)} "
                "n'est pas une relation validée"
            )
        for relation in catalogue:
            if nier_extrait(relation, phrase):
                evaluation.contradictions.append(
                    "contradiction détectée : l'extrait validé écarte cette lecture "
                    f"({relation['figure_id']}, {identifiant_relation(relation)})"
                )
    evaluation.contradictions = list(dict.fromkeys(evaluation.contradictions))
    for relation in evaluation.attendues:
        if identifiant_relation(relation) not in couvertes_ids:
            evaluation.manquantes.append(relation)
    if evaluation.couvertes:
        evaluation.non_soutenues = affirmations_sans_preuve(reponse, textes_autorises)
    return evaluation


def affirmations_sans_preuve(reponse: str, textes: list[str]) -> list[str]:
    """Signale une phrase dont un mot matériel n'appartient à aucune preuve couverte."""
    autorises = set(MOTS_VIDES)
    for texte in textes:
        for token in normaliser_texte(texte).split():
            autorises |= classe_mot(token)
    manquantes = []
    for originale in phrases(reponse):
        inconnus = []
        for token in normaliser_texte(originale).split():
            if token.isdigit() or len(token) <= 2 or token in autorises:
                continue
            inconnus.append(token)
        if inconnus:
            manquantes.append(originale)
    return manquantes
