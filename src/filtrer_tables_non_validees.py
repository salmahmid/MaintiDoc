"""Retire du contexte les grilles des tableaux qui ne sont pas validés."""

import json
import re

from reglages import RACINE

MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"


def tables_non_validees() -> list[dict]:
    """Lit les tableaux du manifeste dont le statut n'est pas VALIDATED."""
    manifeste = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    tables = []
    for element in manifeste["elements"]:
        if element.get("type") != "tableau" or element.get("status") == "VALIDATED":
            continue
        brut = json.loads((RACINE / element["path"]).read_text(encoding="utf-8"))
        numero = re.search(r"table_(\d+)_", element["id"])
        tables.append(
            {
                "id": element["id"],
                "numero": numero.group(1) if numero else "",
                "statut": element.get("status"),
                "caption": brut.get("caption") or "",
                "jetons": jetons_de_cellules(brut.get("cells") or []),
            }
        )
    return tables


def jetons_de_cellules(lignes: list) -> set[str]:
    """Jette les mots et les nombres imprimés dans la grille extraite."""
    jetons = set()
    for ligne in lignes:
        for cellule in ligne:
            if cellule is None:
                continue
            for morceau in re.split(r"\s+", str(cellule).replace("\n", " ")):
                jeton = morceau.strip(".,;:()[]").lower()
                if jeton:
                    jetons.add(jeton)
    return jetons


def question_vise_table_non_validee(question: str) -> dict | None:
    """Reconnaît un numéro de tableau non validé écrit dans la question."""
    correspondance = re.search(r"\b(?:table|tableau)[_\s]+(\d+)\b", question, flags=re.IGNORECASE)
    if not correspondance:
        return None
    numero = correspondance.group(1)
    for table in tables_non_validees():
        if table["numero"] == numero:
            return table
    return None


def retirer_chaine(texte: str, chaine: str) -> str:
    """Retire une chaîne en tolérant les retours à la ligne du PDF."""
    mots = chaine.split()
    if len(mots) < 4:
        return texte
    motif = r"\s+".join(re.escape(mot) for mot in mots)
    return re.sub(motif, " ", texte, count=1, flags=re.IGNORECASE)


def ligne_tabulaire(ligne: str, jetons: set[str]) -> bool:
    """Reconnaît une ligne de grille, pas une phrase documentaire."""
    mots = re.findall(r"[A-Za-z0-9.+·-]{2,}", ligne)
    if not mots or len(mots) > 16:
        return False
    communs = [mot for mot in mots if mot.lower().strip(".,;:()[]") in jetons]
    if not communs:
        return False
    return len(communs) / len(mots) >= 0.6


def filtrer_texte(texte: str) -> tuple[str, list[str]]:
    """Enlève les grilles non validées et conserve le texte documentaire autour."""
    notes = []
    courant = texte
    for table in tables_non_validees():
        avant = courant
        if table["caption"]:
            courant = retirer_chaine(courant, table["caption"])
        gardes = []
        retirees = 0
        for ligne in courant.splitlines():
            if ligne_tabulaire(ligne, table["jetons"]):
                retirees += 1
                continue
            gardes.append(ligne)
        courant = "\n".join(gardes)
        courant = re.sub(r"\n{3,}", "\n\n", courant).strip()
        if courant != avant.strip():
            notes.append(
                f"{table['id']} ({table['statut']}) : grille retirée du contexte, "
                f"{retirees} ligne(s), tableau non validé"
            )
    return courant, notes
