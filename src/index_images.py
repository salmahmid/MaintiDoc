"""Indexation CLIP des trois figures validées, hors des index E5."""

import hashlib
import json
import os

import psycopg2
import torch
from llama_index.core.schema import TextNode
from llama_index.core.vector_stores import (
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

from reglages import (
    DIMENSIONS_CLIP,
    NOM_MODELE_CLIP,
    RACINE,
    TABLE_PHYSIQUE,
    TABLE_PHYSIQUE_IMAGES,
    TABLE_PHYSIQUE_TABLEAUX,
    charger_environnement,
    creer_magasin_images,
    message_sans_secret,
)

MANIFESTE = RACINE / "data" / "extracted" / "manifest.json"
FIGURES_ATTENDUES = (
    "figure_1_page_3",
    "figure_2_left_page_4",
    "figure_2_right_page_4",
)
NOMS_FIGURES = {
    "figure_1_page_3": "Figure 1",
    "figure_2_left_page_4": "Figure 2 left",
    "figure_2_right_page_4": "Figure 2 right",
}


def charger_clip():
    """Charge CLIP base sur CPU, un fil à la fois pour limiter la mémoire."""
    torch.set_num_threads(2)
    processeur = CLIPProcessor.from_pretrained(NOM_MODELE_CLIP)
    modele = CLIPModel.from_pretrained(NOM_MODELE_CLIP)
    modele.eval()
    if modele.projection_dim != DIMENSIONS_CLIP:
        raise RuntimeError(
            f"Dimension CLIP inattendue : {modele.projection_dim} "
            f"au lieu de {DIMENSIONS_CLIP}."
        )
    return modele, processeur


def normaliser(vecteur: torch.Tensor) -> list[float]:
    """Retourne un vecteur unitaire de 512 dimensions."""
    norme = torch.linalg.vector_norm(vecteur, ord=2)
    if float(norme) == 0.0:
        raise RuntimeError("Vecteur CLIP nul.")
    unitaire = vecteur / norme
    valeurs = unitaire.detach().cpu().tolist()
    controle = sum(valeur * valeur for valeur in valeurs) ** 0.5
    if len(valeurs) != DIMENSIONS_CLIP or abs(controle - 1.0) > 0.01:
        raise RuntimeError(
            f"Normalisation invalide : dimension {len(valeurs)}, norme {controle:.4f}."
        )
    return valeurs


def encoder_image(modele, processeur, chemin) -> list[float]:
    """Calcule l'embedding visuel d'une figure, sans réécrire le fichier."""
    with Image.open(chemin) as image:
        image.verify()
    with Image.open(chemin) as image:
        pixels = processeur(images=image.convert("RGB"), return_tensors="pt")
    with torch.inference_mode():
        sortie = modele.get_image_features(pixel_values=pixels["pixel_values"])
    return normaliser(sortie.pooler_output[0])


def encoder_texte(modele, processeur, texte: str) -> list[float]:
    """Calcule l'embedding textuel CLIP dans le même espace que les images."""
    jetons = processeur(
        text=[texte],
        return_tensors="pt",
        padding=True,
        truncation=True,
    )
    with torch.inference_mode():
        sortie = modele.get_text_features(
            input_ids=jetons["input_ids"],
            attention_mask=jetons["attention_mask"],
        )
    return normaliser(sortie.pooler_output[0])


def figures_validees() -> list[dict]:
    """Lit les trois figures contrôlées du manifeste."""
    manifeste = json.loads(MANIFESTE.read_text(encoding="utf-8"))
    figures = [
        element
        for element in manifeste["elements"]
        if element.get("type") == "figure"
    ]
    identifiants = [element["id"] for element in figures]
    if identifiants != list(FIGURES_ATTENDUES):
        raise RuntimeError(f"Figures inattendues dans le manifeste : {identifiants}")
    for element in figures:
        if element.get("status") != "OK":
            raise RuntimeError(f"{element['id']} n'est pas au statut OK.")
        chemin = RACINE / element["path"]
        if not chemin.is_file():
            raise RuntimeError(f"Image absente : {chemin}")
        entete = chemin.read_bytes()[:8]
        if entete != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"Le fichier n'est pas un PNG : {chemin.name}")
    return figures


def construire_noeuds(modele, processeur, figures: list[dict]) -> list[TextNode]:
    """Prépare un nœud par figure, embedding image déjà calculé."""
    noeuds = []
    for element in figures:
        chemin = RACINE / element["path"]
        vecteur = encoder_image(modele, processeur, chemin)
        metadonnees = {
            "file_name": element["source_file"],
            "page_label": str(element["page"]),
            "figure_id": element["id"],
            "figure_name": NOMS_FIGURES[element["id"]],
            "image_path": element["path"],
            "content_type": "image",
        }
        contenu = "|".join(
            [
                element["id"],
                element["source_file"],
                str(element["page"]),
                element["path"],
            ]
        )
        noeuds.append(
            TextNode(
                text=element["caption"],
                id_=hashlib.sha256(contenu.encode("utf-8")).hexdigest(),
                metadata=metadonnees,
                embedding=vecteur,
                excluded_embed_metadata_keys=list(metadonnees.keys()),
            )
        )
        print(
            f"Embedding prêt : {element['id']}, "
            f"page {element['page']}, {len(vecteur)} dimensions."
        )
    return noeuds


def retirer_anciennes_figures(magasin) -> None:
    """Retire les figures déjà présentes dans l'index CLIP seulement."""
    magasin.delete_nodes(
        filters=MetadataFilters(
            filters=[
                MetadataFilter(
                    key="content_type",
                    value="image",
                    operator=FilterOperator.EQ,
                )
            ]
        )
    )


def compter(table: str) -> int:
    """Compte les lignes d'une table physique."""
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            curseur.execute(f"SELECT COUNT(*) FROM {table}")
            return curseur.fetchone()[0]
    finally:
        connexion.close()


def afficher_stockage(texte_avant: int, tableaux_avant: int) -> None:
    """Contrôle les trois figures et l'intégrité des index E5."""
    connexion = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connexion.cursor() as curseur:
            curseur.execute(f"SELECT COUNT(*) FROM {TABLE_PHYSIQUE}")
            texte = curseur.fetchone()[0]
            curseur.execute(f"SELECT COUNT(*) FROM {TABLE_PHYSIQUE_TABLEAUX}")
            tableaux = curseur.fetchone()[0]
            curseur.execute(
                f"""
                SELECT
                    COUNT(*) AS lignes,
                    COUNT(DISTINCT node_id) AS identifiants,
                    MIN(vector_dims(embedding)) AS dimension_min,
                    MAX(vector_dims(embedding)) AS dimension_max,
                    MIN(-(embedding <#> embedding)) AS produit_min,
                    MAX(-(embedding <#> embedding)) AS produit_max
                FROM {TABLE_PHYSIQUE_IMAGES}
                """
            )
            (
                lignes,
                identifiants,
                dimension_min,
                dimension_max,
                produit_min,
                produit_max,
            ) = curseur.fetchone()
            curseur.execute(
                f"""
                SELECT metadata_->>'figure_id', metadata_->>'figure_name',
                       metadata_->>'page_label', metadata_->>'image_path',
                       metadata_->>'file_name', metadata_->>'content_type'
                FROM {TABLE_PHYSIQUE_IMAGES}
                ORDER BY metadata_->>'figure_id'
                """
            )
            references = curseur.fetchall()
    finally:
        connexion.close()

    print(f"Table physique des images : {TABLE_PHYSIQUE_IMAGES}")
    print(f"Vecteurs stockés : {lignes}")
    print(f"Identifiants distincts : {identifiants}")
    print(f"Dimensions : {dimension_min} à {dimension_max}")
    print(f"Produit scalaire : {produit_min:.4f} à {produit_max:.4f}")
    print(f"Chunks textuels : {texte} (avant : {texte_avant})")
    print(f"Vecteurs de tableaux : {tableaux} (avant : {tableaux_avant})")
    for figure_id, nom, page, chemin, fichier, type_contenu in references:
        print(
            f"- {figure_id} | {nom} | page {page} | {chemin} | "
            f"{fichier} | {type_contenu}"
        )

    if lignes != len(FIGURES_ATTENDUES) or identifiants != len(FIGURES_ATTENDUES):
        raise RuntimeError("Le nombre de figures indexées n'est pas 3.")
    if dimension_min != DIMENSIONS_CLIP or dimension_max != DIMENSIONS_CLIP:
        raise RuntimeError("Dimension différente de 512.")
    if texte != texte_avant or tableaux != tableaux_avant:
        raise RuntimeError("Un index E5 existant a changé.")


def main() -> None:
    charger_environnement()
    figures = figures_validees()
    texte_avant = compter(TABLE_PHYSIQUE)
    tableaux_avant = compter(TABLE_PHYSIQUE_TABLEAUX)
    modele, processeur = charger_clip()
    noeuds = construire_noeuds(modele, processeur, figures)
    del modele, processeur
    magasin = creer_magasin_images()
    retirer_anciennes_figures(magasin)
    magasin.add(noeuds)
    afficher_stockage(texte_avant, tableaux_avant)
    print("Indexation des figures terminée.")


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print(f"Erreur : {message_sans_secret(erreur)}")
        raise SystemExit(1)
