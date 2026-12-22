"""Relations explicitement écrites dans les descriptions de figures validées."""

import json
import re
import unicodedata

from reglages import RACINE

DOSSIER = RACINE / "data" / "extracted" / "figures" / "descriptions_validated"
ALIAS_TYPES = {
    "residuelle": ("residuel", "residuelle", "residuelles", "residual", "residuals"),
    "annotation": ("accolade", "bracket"),
    "masquage": ("masque", "masquage", "mask"),
}


def plier(texte: str) -> str:
    """Minuscules sans accents."""
    decompose = unicodedata.normalize("NFD", str(texte).lower())
    return "".join(caractere for caractere in decompose if unicodedata.category(caractere) != "Mn")


def expression_presente(question: str, expression: str) -> bool:
    """Vérifie la présence d'une étiquette, y compris un symbole d'une lettre."""
    libelle = plier(expression).strip(" .")
    if len(libelle) < 1:
        return False
    return re.search(rf"(?<!\w){re.escape(libelle)}(?!\w)", plier(question)) is not None


def descriptions_validees() -> list[dict]:
    """Lit les descriptions dont le statut est VALIDATED."""
    documents = []
    for chemin in sorted(DOSSIER.glob("*.json")):
        document = json.loads(chemin.read_text(encoding="utf-8"))
        if document.get("validation_status") == "VALIDATED":
            documents.append(document)
    return documents


def nettoyer_destination(texte: str) -> str:
    """Retire une précision de lieu qui n'est pas la destination."""
    return texte.split(", au-dessus de ")[0].strip(" .")


def memoriser(memoire: list[str], nom: str) -> None:
    """Retient un bloc nommé pour résoudre une reprise comme « ce bloc »."""
    libelle = nom.strip(" .")
    if libelle and not plier(libelle).startswith(("ce ", "cette ", "cet ")):
        memoire.append(libelle)


def resoudre(memoire: list[str], nom: str, derniere_destination: str) -> str | None:
    """Résout une reprise démonstrative vers le dernier bloc nommé du même genre."""
    libelle = plier(nom)
    if "meme symbole" in libelle:
        return derniere_destination or None
    if not libelle.startswith(("ce ", "cette ", "cet ")):
        return nom.strip(" .")
    if libelle in {"ce bloc", "cet bloc"}:
        return memoire[-1] if memoire else None
    mot = libelle.split()[-1]
    for candidat in reversed(memoire):
        if mot in plier(candidat):
            return candidat
    return None


def ajouter(relations, figure, provenance, extrait, source, destination, type_relation, memoire, determinee=True):
    """Enregistre une relation et les blocs explicitement nommés."""
    if determinee:
        memoriser(memoire, source)
        memoriser(memoire, destination)
    relations.append(
        {
            "source": source,
            "destination": destination if determinee else "non déterminée",
            "type": type_relation,
            "figure_id": figure["figure_id"],
            "page": str(figure["page_label"]),
            "document": figure["file_name"],
            "provenance": provenance,
            "extrait": extrait,
            "statut": figure["validation_status"],
            "destination_determinee": determinee,
        }
    )


def relations_visibles(figure: dict) -> list[dict]:
    """Extrait les connexions dont les deux bouts, ou l'absence de bout, sont écrits."""
    relations = []
    memoire = []
    traverse = ""
    derniere = ""
    motifs = (
        (r"^(?P<src>\w+) monte .+ entre directement dans (?P<dst>.+)$", "branche_separee"),
        (r"^Une flèche sort du (?P<src>.+?), se dirige vers la droite et entre dans (?P<dst>.+)$", "fleche"),
        (r"^Une flèche monte de (?P<src>.+?) vers (?P<dst>.+)$", "fleche"),
        (r"^Une flèche courbe contourne (?P<src>.+?) et rejoint (?P<dst>.+)$", "residuelle"),
        (r"^Une flèche monte ensuite à travers (?P<src>.+?) puis vers (?P<dst>.+)$", "fleche"),
        (r"^Une flèche monte à travers (?P<src>.+?) puis vers (?P<dst>.+)$", "fleche"),
        (r"^(?P<src>.+?) montent dans (?P<dst>.+)$", "entree"),
        (r"^(?P<src>.+?) monte dans (?P<dst>.+)$", "entree"),
        (r"^(?P<src>.+?) entre dans (?P<dst>.+)$", "entree"),
        (r"^(?P<src>La sortie de .+?) monte vers (?P<dst>.+)$", "fleche"),
        (r"^(?P<src>.+?), représenté par .+?, rejoint (?P<dst>.+)$", "fleche"),
        (r"^Ces trois piles Linear montent vers (?P<dst>.+)$", "fleche"),
        (r"^Plusieurs flèches montent du haut de ces blocs vers (?P<dst>.+)$", "fleche"),
        (r"^L'accolade (?P<src>h) est placée à côté de (?P<dst>.+)$", "annotation"),
        (r"^Au-dessus du (?P<src>.+?), une flèche monte vers (?P<dst>.+)$", "chaine"),
        (r"^Une flèche sans étiquette sort vers le haut du (?P<src>.+)$", "sortie"),
    )
    for bloc in figure.get("visible_connections", []):
        for phrase in re.split(r"(?<=\.)\s+", bloc):
            phrase = phrase.strip().rstrip(".")
            if phrase.startswith("Dans ce cadre, une flèche"):
                phrase = "Une flèche" + phrase.split(", une flèche", 1)[1]
            if " : " in phrase and not phrase.startswith("Une "):
                phrase = phrase.split(" : ", 1)[1]
            reconnu = False
            for motif, type_relation in motifs:
                correspondance = re.match(motif, phrase)
                if not correspondance:
                    continue
                groupes = correspondance.groupdict()
                if type_relation == "chaine":
                    etapes = [groupes["src"]] + [etape.strip() for etape in groupes["dst"].split(", puis vers ")]
                    for origine, arrivee in zip(etapes, etapes[1:]):
                        ajouter(relations, figure, "visible_connections", bloc, origine, arrivee, "fleche", memoire)
                        derniere = arrivee
                    reconnu = True
                    break
                if type_relation == "sortie":
                    ajouter(
                        relations, figure, "visible_connections", bloc,
                        groupes["src"], "", "sortie", memoire, determinee=False,
                    )
                    reconnu = True
                    break
                if "trois piles" in phrase:
                    source = "piles Linear"
                elif phrase.startswith("Plusieurs flèches"):
                    source = traverse or "blocs précédents"
                else:
                    source = groupes.get("src", "")
                if " et " in source and type_relation == "entree":
                    sources = [partie.strip() for partie in source.split(" et ")]
                else:
                    sources = [source]
                destination = nettoyer_destination(groupes.get("dst", ""))
                for origine in sources:
                    resolu = traverse if plier(origine) in {"ce bloc", "cet bloc"} and traverse else resoudre(memoire, origine, derniere)
                    arrivee = resoudre(memoire, destination, derniere)
                    if not resolu or not arrivee:
                        continue
                    ajouter(relations, figure, "visible_connections", bloc, resolu, arrivee, type_relation, memoire)
                    derniere = arrivee
                    if "à travers" in phrase:
                        traverse = resolu
                reconnu = True
                break
            if not reconnu and phrase.startswith("Le résultat"):
                correspondance = re.search(r"entre dans (?P<dst>.+)$", phrase)
                if correspondance:
                    ajouter(
                        relations, figure, "visible_connections", bloc,
                        "résultat de l'addition", nettoyer_destination(correspondance.group("dst")),
                        "entree", memoire,
                    )
    for bloc in figure.get("documentary_explanations", []):
        if "masquage" in plier(bloc):
            ajouter(
                relations, figure, "documentary_explanations", bloc,
                "non déterminée", "", "masquage", memoire, determinee=False,
            )
        else:
            relations.append(
                {
                    "source": "",
                    "destination": "",
                    "type": "explication",
                    "figure_id": figure["figure_id"],
                    "page": str(figure["page_label"]),
                    "document": figure["file_name"],
                    "provenance": "documentary_explanations",
                    "extrait": bloc,
                    "statut": figure["validation_status"],
                    "destination_determinee": False,
                }
            )
    return relations


def relations_validees() -> list[dict]:
    """Réunit les relations de toutes les descriptions validées."""
    relations = []
    for figure in descriptions_validees():
        relations.extend(relations_visibles(figure))
    return relations


def types_demandes(question: str) -> set[str]:
    """Repère un type de relation nommé dans la question."""
    texte = plier(question)
    return {
        type_relation
        for type_relation, alias in ALIAS_TYPES.items()
        if any(re.search(rf"(?<!\w){re.escape(plier(nom))}(?!\w)", texte) for nom in alias)
    }


def relations_pour_question(question: str, figures: list[str] | None = None) -> list[dict]:
    """Sélectionne les relations dont un bout ou un type est écrit dans la question."""
    demandees = types_demandes(question)
    retenues = []
    for relation in relations_validees():
        if figures and relation["figure_id"] not in figures:
            continue
        if demandees:
            bouts = plier(f"{relation['source']} {relation['destination']}")
            if relation["type"] in demandees or (
                "masquage" in demandees and "mask" in bouts
            ):
                retenues.append(relation)
            continue
        if relation["type"] == "explication":
            continue
        bout_source = relation["source"] and expression_presente(question, relation["source"])
        bout_destination = (
            relation["destination_determinee"] and expression_presente(question, relation["destination"])
        )
        if bout_source or bout_destination:
            retenues.append(relation)
    nommes = [
        relation
        for relation in retenues
        if (relation["source"] and expression_presente(question, relation["source"]))
        or (
            relation["destination_determinee"]
            and expression_presente(question, relation["destination"])
        )
    ]
    if nommes and {relation["figure_id"] for relation in nommes} != {
        relation["figure_id"] for relation in retenues
    }:
        retenues = nommes
    symboles = [
        relation
        for relation in retenues
        if len(plier(relation["source"])) <= 2 and expression_presente(question, relation["source"])
    ]
    if symboles:
        figures_symbole = {relation["figure_id"] for relation in symboles}
        mots = {plier(relation["source"]) for relation in symboles}
        explications = [
            relation
            for relation in relations_validees()
            if relation["type"] == "explication"
            and relation["figure_id"] in figures_symbole
            and any(
                re.search(rf"(?<!\w){re.escape(mot)}(?!\w)", plier(relation["extrait"]))
                for mot in mots
            )
        ]
        return symboles + explications
    return retenues
