"""Descriptions candidates des figures par un VLM local, sans indexation."""

import base64
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
DOSSIER_SORTIE = RACINE / "data" / "extracted" / "figures" / "descriptions_drafts"
URL_OLLAMA = "http://127.0.0.1:11434/api/chat"
NOM_MODELE = "qwen2.5vl:3b"
FIGURES_ATTENDUES = (
    "figure_1_page_3",
    "figure_2_left_page_4",
    "figure_2_right_page_4",
)
CONSIGNE = """Décris uniquement cette figure technique, en français.
Réponds par un seul objet JSON, sans texte autour, avec exactement ces clés :
- visible_elements : liste de chaînes. Chaque chaîne nomme un bloc, un symbole ou une étiquette que tu lis sur l'image.
- connections : liste de chaînes. Chaque chaîne décrit une flèche ou une liaison visible et son sens lorsque la flèche le montre.
- technical_description : un texte structuré qui décrit la figure.
- uncertainties : liste de chaînes. Place ici toute étiquette illisible, coupée ou dont la lecture n'est pas certaine.
N'invente aucun bloc, aucune flèche et aucune étiquette absents de l'image.
Si un texte n'est pas lisible, ne le devine pas : signale-le dans uncertainties.
Ne complète pas la figure avec des connaissances extérieures."""


def figures_du_manifeste() -> list[dict]:
    """Retient les trois figures déjà contrôlées."""
    manifeste = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    figures = [
        element for element in manifeste["elements"] if element.get("type") == "figure"
    ]
    identifiants = [element["id"] for element in figures]
    if identifiants != list(FIGURES_ATTENDUES):
        raise RuntimeError(f"Figures inattendues : {identifiants}")
    for element in figures:
        if element.get("status") != "OK":
            raise RuntimeError(f"{element['id']} n'est pas au statut OK.")
        chemin = RACINE / element["path"]
        if not chemin.is_file() or chemin.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"PNG original absent ou modifié : {chemin}")
    return figures


def extraire_json(texte: str) -> dict:
    """Isole le premier objet JSON renvoyé par le modèle."""
    debut = texte.find("{")
    fin = texte.rfind("}")
    if debut < 0 or fin <= debut:
        raise ValueError("Aucun objet JSON dans la réponse.")
    brut = texte[debut : fin + 1]
    candidats = [
        brut,
        brut.replace(",\n  }", "\n  }").replace(",\n}", "\n}"),
        brut.replace('\n  },\n  "uncertainties"', '\n  "uncertainties"'),
    ]
    derniere = None
    for candidat in candidats:
        try:
            return json.loads(candidat)
        except json.JSONDecodeError as erreur:
            derniere = erreur
    raise ValueError(f"JSON illisible : {derniere}")


def normaliser_liste(valeur, incertitudes: list[str], nom: str) -> list[str]:
    """Convertit une valeur du modèle en liste de chaînes, sans la compléter."""
    if isinstance(valeur, list):
        return [str(element).strip() for element in valeur if str(element).strip()]
    if isinstance(valeur, str) and valeur.strip():
        incertitudes.append(
            f"Le champ {nom} n'était pas une liste. Le texte du modèle est conservé tel quel."
        )
        return [valeur.strip()]
    incertitudes.append(f"Le champ {nom} est absent ou vide dans la réponse du modèle.")
    return []


def decrire(chemin: Path) -> tuple[dict, float]:
    """Envoie le PNG original au VLM et mesure la durée."""
    image = base64.b64encode(chemin.read_bytes()).decode("ascii")
    corps = {
        "model": NOM_MODELE,
        "stream": False,
        "messages": [
            {
                "role": "user",
                "content": CONSIGNE,
                "images": [image],
            }
        ],
        "options": {
            "temperature": 0,
            "num_ctx": 8192,
            "num_predict": 900,
        },
    }
    requete = urllib.request.Request(
        URL_OLLAMA,
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    debut = time.perf_counter()
    try:
        with urllib.request.urlopen(requete, timeout=300) as reponse:
            charge = json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        detail = erreur.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Ollama a répondu {erreur.code} : {detail}") from erreur
    except urllib.error.URLError as erreur:
        raise RuntimeError(f"Ollama injoignable : {erreur}") from erreur
    duree = time.perf_counter() - debut
    texte = charge.get("message", {}).get("content", "")
    if not texte.strip():
        raise RuntimeError("Le modèle a renvoyé une réponse vide.")
    try:
        analyse = extraire_json(texte)
    except ValueError as erreur:
        return {
            "visible_elements": [],
            "connections": [],
            "technical_description": texte.strip(),
            "uncertainties": [
                f"La réponse n'a pas pu être lue comme JSON : {erreur}. "
                "Le texte brut du modèle est conservé dans technical_description."
            ],
        }, duree
    incertitudes = []
    description = {
        "visible_elements": normaliser_liste(
            analyse.get("visible_elements"), incertitudes, "visible_elements"
        ),
        "connections": normaliser_liste(
            analyse.get("connections"), incertitudes, "connections"
        ),
        "technical_description": str(analyse.get("technical_description") or "").strip(),
        "uncertainties": normaliser_liste(
            analyse.get("uncertainties"), incertitudes, "uncertainties"
        )
        + incertitudes,
    }
    if not description["technical_description"]:
        description["uncertainties"].append(
            "La description technique est absente de la réponse du modèle."
        )
    return description, duree


def enregistrer(figure: dict, description: dict, duree: float) -> Path:
    """Écrit le brouillon sans modifier l'image ni un index."""
    DOSSIER_SORTIE.mkdir(parents=True, exist_ok=True)
    document = {
        "figure_id": figure["id"],
        "figure_name": {
            "figure_1_page_3": "Figure 1",
            "figure_2_left_page_4": "Figure 2 left",
            "figure_2_right_page_4": "Figure 2 right",
        }[figure["id"]],
        "file_name": figure["source_file"],
        "page_label": str(figure["page"]),
        "image_path": figure["path"],
        "model_name": NOM_MODELE,
        "visible_elements": description["visible_elements"],
        "connections": description["connections"],
        "technical_description": description["technical_description"],
        "uncertainties": description["uncertainties"],
        "validation_status": "PENDING_HUMAN_VALIDATION",
    }
    chemin = DOSSIER_SORTIE / f"{figure['id']}.json"
    chemin.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"{figure['id']} : {duree:.1f} s, fichier {chemin.name}")
    return chemin


def main() -> None:
    figures = figures_du_manifeste()
    total = 0.0
    for figure in figures:
        description, duree = decrire(RACINE / figure["path"])
        enregistrer(figure, description, duree)
        total += duree
    print(f"Durée totale des trois appels : {total:.1f} s")
    print("Aucune indexation n'a été lancée.")


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print(f"Erreur : {erreur}")
        raise SystemExit(1)
