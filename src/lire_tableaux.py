"""Lecture des cellules dans les tableaux validés, sans remplir les vides."""

import json
import re
import unicodedata

from reglages import RACINE

MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
INDICES_LIGNE = ("layer_type", "model", "group")


def plier(texte: str) -> str:
    """Minuscules sans accents."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(caractere for caractere in decompose if unicodedata.category(caractere) != "Mn")


# Équivalences de libellés, pas de réponses. Les deux formes désignent le même intitulé.
PAIRES_LIBELLES = (
    ("self attention", "auto attention"),
    ("complexity", "complexite"),
    ("per layer", "par couche"),
    ("sequential", "sequentiel"),
    ("sequential", "sequentielle"),
    ("restricted", "restreint"),
    ("restricted", "restreinte"),
    ("recurrent", "recurrente"),
    ("convolutional", "convolutionnel"),
    ("convolutional", "convolutionnelle"),
    ("maximum path length", "longueur maximale de chemin"),
    ("maximum path length", "longueur de chemin maximale"),
    ("path length", "longueur de chemin"),
)


def aplatir(texte: str) -> str:
    """Minuscules, sans accents, parenthèses ni traits d'union."""
    texte = plier(texte).replace("(", " ").replace(")", " ").replace("-", " ")
    return re.sub(r"\s+", " ", texte).strip()


def _remplacer_mot(courant: str, origine: str, destination: str) -> str | None:
    """Remplace une expression entière, sans toucher au milieu d'un mot."""
    motif = rf"(?<!\w){re.escape(origine)}(?!\w)"
    if not re.search(motif, courant):
        return None
    return aplatir(re.sub(motif, destination, courant))


def variantes_libelle(expression: str) -> set[str]:
    """Produit les formes françaises et anglaises d'un même intitulé."""
    base = aplatir(expression)
    if not base:
        return set()
    vues = {base}
    pile = [base]
    while pile:
        courant = pile.pop()
        for source, cible in PAIRES_LIBELLES:
            for origine, destination in ((source, cible), (cible, source)):
                suivant = _remplacer_mot(courant, origine, destination)
                if suivant and suivant not in vues:
                    vues.add(suivant)
                    pile.append(suivant)
    return vues


def _motif_libelle(libelle: str) -> str:
    """Autorise le féminin et le pluriel sur les mots longs."""
    parties = []
    for mot in libelle.split():
        if len(mot) >= 8:
            parties.append(re.escape(mot) + r"(?:e|es|s)?")
        else:
            parties.append(re.escape(mot))
    return r"(?<!\w)" + r"\s+".join(parties) + r"(?!\w)"


def expression_presente(question: str, expression: str) -> bool:
    """Vérifie qu'une étiquette du tableau apparaît comme un mot ou une expression."""
    libelle = plier(expression).strip()
    if not libelle:
        return False
    if re.search(rf"(?<!\w){re.escape(libelle)}(?!\w)", plier(question)):
        return True
    texte = aplatir(question)
    for variante in variantes_libelle(expression):
        if len(variante.replace(" ", "")) < 4:
            continue
        if re.search(_motif_libelle(variante), texte):
            return True
    return False


def ligne_mentionnee(question: str, libelle: str) -> bool:
    """Reconnaît une ligne même si ses mots ne sont pas dans l'ordre imprimé."""
    if expression_presente(question, libelle):
        return True
    texte = aplatir(question)
    for variante in variantes_libelle(libelle):
        mots = [mot for mot in variante.split() if len(mot) >= 4]
        if len(mots) < 2:
            continue
        if all(re.search(_motif_libelle(mot), texte) for mot in mots):
            return True
    return False


def _libelle_plus_general(court: str, long: str) -> bool:
    """Dit si le nom court est un nom complet contenu dans un nom plus précis."""
    court_plat = aplatir(court)
    long_plat = aplatir(long)
    if len(court_plat) < 4 or court_plat == long_plat:
        return False
    return re.search(rf"(?<!\w){re.escape(court_plat)}(?!\w)", long_plat) is not None


def tableaux_valides() -> list[dict]:
    """Charge uniquement les tableaux dont le manifeste dit VALIDATED."""
    manifeste = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    tableaux = []
    for element in manifeste["elements"]:
        if element.get("type") != "tableau" or element.get("status") != "VALIDATED":
            continue
        if str(element.get("id", "")).startswith("table_2"):
            continue
        chemin = RACINE / element["validated_path"]
        tableau = json.loads(chemin.read_text(encoding="utf-8"))
        if tableau.get("status") != "VALIDATED":
            continue
        tableau["table_number"] = re.search(r"table_(\d+)_", tableau["id"]).group(1)
        tableaux.append(tableau)
    return tableaux


def libelle_ligne(ligne: dict) -> str:
    """Nom imprimé de la ligne."""
    for cle in INDICES_LIGNE:
        if ligne.get(cle):
            return str(ligne[cle])
    return ""


def ligne_base(tableau: dict) -> dict | None:
    """Ligne dont le nom est exactement base, s'il y en a une seule."""
    lignes = [ligne for ligne in tableau["rows"] if plier(libelle_ligne(ligne)) == "base"]
    if len(lignes) == 1:
        return lignes[0]
    return None


def cellule(tableau: dict, ligne: dict, entete: dict) -> dict:
    """Lit une cellule. Une valeur absente reste absente, elle ne devient pas zéro."""
    identifiant = entete["id"]
    brute = ligne.get(identifiant)
    reference = {
        "document": tableau["source_file"],
        "page": str(tableau["page"]),
        "table_id": tableau["id"],
        "table_number": tableau["table_number"],
        "row_label": libelle_ligne(ligne),
        "row_index": tableau["rows"].index(ligne) + 1,
        "column_id": identifiant,
        "column_label": entete.get("label") or identifiant,
        "span_text": ligne.get("span_text") or "",
    }
    if brute is not None and brute != "":
        return {"imprimee": True, "heritee": False, "valeur": str(brute), "reference": reference}
    regle = tableau.get("interpretation_rule")
    base = ligne_base(tableau)
    if regle and base is not None and base is not ligne:
        valeur_base = base.get(identifiant)
        if valeur_base is not None and valeur_base != "":
            return {
                "imprimee": False,
                "heritee": True,
                "valeur": str(valeur_base),
                "regle": regle,
                "reference": reference,
            }
    return {"imprimee": False, "heritee": False, "valeur": None, "reference": reference}


def lignes_citees(question: str, tableau: dict) -> list[dict]:
    """Garde les lignes dont le nom complet est écrit dans la question."""
    retenues = []
    for ligne in tableau["rows"]:
        libelle = libelle_ligne(ligne)
        if libelle and ligne_mentionnee(question, libelle):
            retenues.append(ligne)
    completes = []
    for ligne in retenues:
        libelle = libelle_ligne(ligne)
        couverte = any(
            libelle_ligne(autre) != libelle
            and _libelle_plus_general(libelle, libelle_ligne(autre))
            and ligne_mentionnee(question, libelle_ligne(autre))
            for autre in retenues
        )
        if not couverte:
            completes.append(ligne)
    return completes


def question_hors_lignes(question: str, lignes: list[dict]) -> str:
    """Retire le nom de ligne déjà reconnu, pour ne pas le relire comme une colonne."""
    texte = question
    for ligne in lignes:
        libelle = libelle_ligne(ligne)
        if not libelle:
            continue
        texte = re.sub(rf"(?i)(?<!\w){re.escape(libelle)}(?!\w)", " ", texte)
        if plier(libelle) == "base":
            texte = re.sub(r"(?i)(?<!\w)mod[eè]le(?!\w)", " ", texte)
            texte = re.sub(r"(?i)(?<!\w)model(?!\w)", " ", texte)
    return texte


def jetons_entete(entete: dict) -> list[str]:
    """Mots distinctifs d'une colonne, tirés de son identifiant et de son en-tête."""
    brut = f"{entete['id']} {entete.get('label') or ''}"
    brut = brut.replace("_", " ").replace("{", " ").replace("}", " ")
    return [jeton for jeton in re.findall(r"[a-z0-9]+", plier(brut)) if len(jeton) >= 3]


def colonnes_citees(question: str, tableau: dict, lignes: list[dict]) -> list[dict]:
    """Garde les colonnes dont l'identifiant, l'en-tête ou un de ses mots est écrit."""
    texte = question_hors_lignes(question, lignes)
    retenues = []
    for entete in tableau["headers"]:
        if entete["id"] in INDICES_LIGNE:
            continue
        candidats = [entete["id"], entete.get("label") or ""]
        if any(expression_presente(texte, candidat) for candidat in candidats if candidat):
            retenues.append(entete)
            continue
        if any(expression_presente(texte, jeton) for jeton in jetons_entete(entete)):
            retenues.append(entete)
    return retenues


def question_chiffree(question: str) -> bool:
    """Reconnaît une demande de valeur, sans viser une question de test."""
    texte = plier(question)
    return any(
        indice in texte
        for indice in ("score", "valeur", "value", "combien", "how many", "how much", "complexity", "complexite")
    )


def numero_table_demande(question: str) -> str | None:
    """Numéro de tableau écrit dans la question, s'il y en a un."""
    correspondance = re.search(r"\b(?:table|tableau)[_\s]+(\d+)\b", plier(question))
    if not correspondance:
        return None
    return correspondance.group(1)


def chercher_cellules(question: str) -> dict:
    """Trouve une cellule seulement si la ligne et la colonne sont toutes deux uniques."""
    demande = numero_table_demande(question)
    trouvees = []
    for tableau in tableaux_valides():
        if demande and tableau["table_number"] != demande:
            continue
        lignes = lignes_citees(question, tableau)
        colonnes = colonnes_citees(question, tableau, lignes)
        if len(lignes) == 1 and len(colonnes) == 1:
            lecture = cellule(tableau, lignes[0], colonnes[0])
            trouvees.append({"tableau": tableau, "lecture": lecture})
        elif colonnes and not lignes and question_chiffree(question):
            for ligne in tableau["rows"]:
                for entete in colonnes:
                    lecture = cellule(tableau, ligne, entete)
                    if lecture["valeur"] is not None:
                        trouvees.append({"tableau": tableau, "lecture": lecture})
        elif len(lignes) > 1 and len(colonnes) == 1:
            for ligne in lignes:
                trouvees.append({"tableau": tableau, "lecture": cellule(tableau, ligne, colonnes[0])})
    if len(trouvees) == 1:
        return {"statut": "unique", "lecture": trouvees[0]["lecture"]}
    if len(trouvees) > 1:
        return {"statut": "ambigu", "lectures": [element["lecture"] for element in trouvees]}
    return {"statut": "aucune", "lectures": []}


def colonne_confirmee(affirmation: str, row_id: str) -> str:
    """Confirme une valeur seulement si la colonne nommée a exactement cette valeur."""
    if not row_id:
        return ""
    for tableau in tableaux_valides():
        for index, ligne in enumerate(tableau["rows"], start=1):
            if f"{tableau['id']}_row_{index:02d}" != row_id:
                continue
            confirmees = []
            for entete in tableau["headers"]:
                if entete["id"] in INDICES_LIGNE:
                    continue
                lecture = cellule(tableau, ligne, entete)
                if lecture["valeur"] is None:
                    continue
                noms = [entete["id"], entete.get("label") or ""]
                if not any(nom and expression_presente(affirmation, nom) for nom in noms):
                    continue
                if not expression_presente(affirmation, lecture["valeur"]):
                    continue
                confirmees.append(lecture)
            if len(confirmees) != 1:
                return ""
            lecture = confirmees[0]
            origine = "imprimée" if lecture["imprimee"] else "héritée, non imprimée sur cette ligne"
            return (
                f"colonne {lecture['reference']['column_label']} = {lecture['valeur']} "
                f"({origine}), ligne {row_id}"
            )
    return ""
