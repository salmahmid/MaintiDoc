"""Compare CLIP, E5 sur les légendes, et leur fusion par rangs."""

from llama_index.core.vector_stores import VectorStoreQuery

from index_images import charger_clip, encoder_texte
from reglages import (
    charger_environnement,
    creer_magasin_images,
    creer_magasin_legendes,
    creer_modele,
    message_sans_secret,
)

# Constante publiée de la Reciprocal Rank Fusion. Elle n'est pas ajustée aux réponses.
CONSTANTE_RRF = 60
NOMBRE_RESULTATS = 3

# Les réponses servent seulement à mesurer le classement déjà produit.
QUESTIONS = (
    {
        "question": "Transformer encoder decoder architecture diagram",
        "attendue": "figure_1_page_3",
    },
    {
        "question": "Scaled dot product attention diagram",
        "attendue": "figure_2_left_page_4",
    },
    {
        "question": "Multi-head attention diagram",
        "attendue": "figure_2_right_page_4",
    },
    {
        "question": "Schéma de l'architecture encodeur-décodeur du Transformer",
        "attendue": "figure_1_page_3",
    },
    {
        "question": "Where are the encoder and decoder stacks shown?",
        "attendue": "figure_1_page_3",
    },
    {
        "question": "Diagramme de l'attention par produit scalaire",
        "attendue": "figure_2_left_page_4",
    },
    {
        "question": "How are queries and keys combined in scaled dot-product attention?",
        "attendue": "figure_2_left_page_4",
    },
    {
        "question": "Schéma de l'attention multi-têtes en parallèle",
        "attendue": "figure_2_right_page_4",
    },
    {
        "question": "Attention layers running in parallel",
        "attendue": "figure_2_right_page_4",
    },
)


def classer(resultat) -> list[dict]:
    """Transforme une réponse PGVector en classement décroissant."""
    couples = sorted(
        zip(resultat.similarities, resultat.nodes),
        key=lambda couple: couple[0],
        reverse=True,
    )
    classement = []
    for rang, (score, noeud) in enumerate(couples, start=1):
        metadonnees = noeud.metadata
        classement.append(
            {
                "rang": rang,
                "figure_id": metadonnees.get("figure_id", "inconnu"),
                "figure_name": metadonnees.get("figure_name", "inconnue"),
                "page": str(metadonnees.get("page_label", "inconnue")),
                "score": float(score),
            }
        )
    return classement


def fusionner(clip: list[dict], e5: list[dict]) -> list[dict]:
    """Fusionne les deux classements sans additionner leurs similarités."""
    rangs_clip = {ligne["figure_id"]: ligne["rang"] for ligne in clip}
    rangs_e5 = {ligne["figure_id"]: ligne["rang"] for ligne in e5}
    noms = {ligne["figure_id"]: ligne for ligne in clip + e5}
    lignes = []
    for figure_id in sorted(set(rangs_clip) | set(rangs_e5)):
        score = 0.0
        if figure_id in rangs_clip:
            score += 1.0 / (CONSTANTE_RRF + rangs_clip[figure_id])
        if figure_id in rangs_e5:
            score += 1.0 / (CONSTANTE_RRF + rangs_e5[figure_id])
        source = noms[figure_id]
        lignes.append(
            {
                "figure_id": figure_id,
                "figure_name": source["figure_name"],
                "page": source["page"],
                "score": score,
                "rang_clip": rangs_clip.get(figure_id),
                "rang_e5": rangs_e5.get(figure_id),
            }
        )
    lignes.sort(key=lambda ligne: (-ligne["score"], ligne["figure_id"]))
    score_precedent = None
    rang = 0
    for index, ligne in enumerate(lignes, start=1):
        if ligne["score"] != score_precedent:
            rang = index
            score_precedent = ligne["score"]
        ligne["rang"] = rang
    return lignes


def premier_unique(lignes: list[dict], cle_score: str = "score") -> str | None:
    """Retourne la figure seule en tête, ou None en cas d'égalité."""
    if not lignes:
        return None
    meilleur = lignes[0][cle_score]
    tetes = [ligne for ligne in lignes if ligne[cle_score] == meilleur]
    if len(tetes) != 1:
        return None
    return tetes[0]["figure_id"]


def afficher_strategie(nom: str, lignes: list[dict]) -> None:
    """Affiche un classement et ses scores."""
    print(f"[{nom}]")
    for ligne in lignes:
        details = f"score {ligne['score']:.4f}"
        if "rang_clip" in ligne:
            details += f", rang CLIP {ligne['rang_clip']}, rang E5 {ligne['rang_e5']}"
        print(
            f"  {ligne.get('rang', '-')} | {ligne['figure_name']} | "
            f"{ligne['figure_id']} | page {ligne['page']} | {details}"
        )


def interroger_clip(vecteurs: dict[str, list[float]]) -> dict[str, list[dict]]:
    """Classe les figures avec les embeddings CLIP déjà stockés."""
    magasin = creer_magasin_images()
    classements = {}
    for question, vecteur in vecteurs.items():
        resultat = magasin.query(
            VectorStoreQuery(query_embedding=vecteur, similarity_top_k=NOMBRE_RESULTATS)
        )
        classements[question] = classer(resultat)
    return classements


def interroger_e5(questions: list[str]) -> dict[str, list[dict]]:
    """Classe les figures avec l'index E5 des textes documentaires."""
    modele = creer_modele()
    magasin = creer_magasin_legendes()
    classements = {}
    for question in questions:
        vecteur = modele.get_query_embedding(question)
        resultat = magasin.query(
            VectorStoreQuery(query_embedding=vecteur, similarity_top_k=NOMBRE_RESULTATS)
        )
        classements[question] = classer(resultat)
    del modele
    return classements


def vecteurs_clip(questions: list[str]) -> dict[str, list[float]]:
    """Encode les questions avec CLIP, puis libère le modèle."""
    modele, processeur = charger_clip()
    vecteurs = {
        question: encoder_texte(modele, processeur, question) for question in questions
    }
    del modele, processeur
    return vecteurs


def main() -> None:
    charger_environnement()
    questions = [item["question"] for item in QUESTIONS]
    attendues = {item["question"]: item["attendue"] for item in QUESTIONS}
    print(f"Constante RRF : {CONSTANTE_RRF}")
    print(f"Questions : {len(questions)}")
    vecteurs = vecteurs_clip(questions)
    clip = interroger_clip(vecteurs)
    del vecteurs
    e5 = interroger_e5(questions)

    succes = {"CLIP": 0, "E5": 0, "Fusion": 0}
    for question in questions:
        fusion = fusionner(clip[question], e5[question])
        print()
        print(f"Question : {question}")
        print(f"Figure attendue pour l'évaluation : {attendues[question]}")
        afficher_strategie("CLIP", clip[question])
        afficher_strategie("E5", e5[question])
        afficher_strategie("Fusion RRF", fusion)
        obtenus = {
            "CLIP": premier_unique(clip[question]),
            "E5": premier_unique(e5[question]),
            "Fusion": premier_unique(fusion),
        }
        for strategie, obtenu in obtenus.items():
            if obtenu == attendues[question]:
                succes[strategie] += 1
                print(f"{strategie} : premier résultat correct.")
            elif obtenu is None:
                print(f"{strategie} : égalité en première position, non comptée comme correcte.")
            else:
                print(f"{strategie} : erreur, premier résultat {obtenu}.")

    print()
    total = len(questions)
    for strategie, nombre in succes.items():
        print(f"Top-1 {strategie} : {nombre}/{total} = {nombre / total:.3f}")


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
