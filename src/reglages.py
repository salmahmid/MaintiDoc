"""Réglages partagés pour les embeddings locaux et PGVector."""

import os
from pathlib import Path

from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore

RACINE = Path(__file__).resolve().parent.parent
FICHIER_ENV = RACINE / ".env"

NOM_MODELE = "intfloat/multilingual-e5-small"
PREFIXE_DOCUMENT = "passage: "
PREFIXE_QUESTION = "query: "
DIMENSIONS = 384
LIMITE_TOKENS = 512
NOM_TABLE = "chunks"
TABLE_PHYSIQUE = "data_chunks"
NOM_TABLE_TABLEAUX = "maintidoc_table_embeddings"
TABLE_PHYSIQUE_TABLEAUX = "data_maintidoc_table_embeddings"
NOM_MODELE_CLIP = "openai/clip-vit-base-patch32"
DIMENSIONS_CLIP = 512
NOM_TABLE_IMAGES = "maintidoc_image_embeddings"
TABLE_PHYSIQUE_IMAGES = "data_maintidoc_image_embeddings"
NOM_TABLE_LEGENDES = "maintidoc_figure_text_embeddings"
TABLE_PHYSIQUE_LEGENDES = "data_maintidoc_figure_text_embeddings"
NOM_TABLE_DESCRIPTIONS = "maintidoc_figure_description_embeddings"
TABLE_PHYSIQUE_DESCRIPTIONS = "data_maintidoc_figure_description_embeddings"


def charger_environnement() -> None:
    """Charge le fichier .env local sans afficher les secrets."""
    if not FICHIER_ENV.is_file():
        raise FileNotFoundError(
            f"Fichier d'environnement absent : {FICHIER_ENV.name}\n"
            "Copiez .env.example vers .env et renseignez le mot de passe."
        )

    for ligne in FICHIER_ENV.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ[cle.strip()] = valeur.strip()


def message_sans_secret(erreur: Exception) -> str:
    """Retire le mot de passe d'un message d'erreur éventuel."""
    message = str(erreur)
    secret = os.environ.get("POSTGRES_PASSWORD", "")
    if secret:
        message = message.replace(secret, "***")
    return message


def creer_modele() -> HuggingFaceEmbedding:
    """Charge E5 small sur CPU, avec les préfixes de recherche."""
    return HuggingFaceEmbedding(
        model_name=NOM_MODELE,
        device="cpu",
        query_instruction=PREFIXE_QUESTION,
        text_instruction=PREFIXE_DOCUMENT,
        normalize=True,
        embed_batch_size=8,
    )


def creer_magasin():
    """Ouvre le magasin PGVector de MaintiDoc."""
    return PGVectorStore.from_params(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        table_name=NOM_TABLE,
        embed_dim=DIMENSIONS,
        use_jsonb=True,
        perform_setup=True,
        indexed_metadata_keys={("file_name", "text"), ("page_label", "text")},
    )


def creer_magasin_tableaux():
    """Ouvre l'index PGVector des tableaux, séparé des chunks textuels."""
    return PGVectorStore.from_params(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        table_name=NOM_TABLE_TABLEAUX,
        embed_dim=DIMENSIONS,
        use_jsonb=True,
        perform_setup=True,
        indexed_metadata_keys={
            ("file_name", "text"),
            ("page_label", "text"),
            ("table_id", "text"),
            ("content_type", "text"),
        },
    )


def creer_magasin_images():
    """Ouvre l'index CLIP des figures, séparé des vecteurs E5."""
    return PGVectorStore.from_params(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        table_name=NOM_TABLE_IMAGES,
        embed_dim=DIMENSIONS_CLIP,
        use_jsonb=True,
        perform_setup=True,
        indexed_metadata_keys={
            ("file_name", "text"),
            ("page_label", "text"),
            ("figure_id", "text"),
            ("content_type", "text"),
        },
    )


def creer_magasin_legendes():
    """Ouvre l'index E5 des légendes, séparé de CLIP et des autres index."""
    return PGVectorStore.from_params(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        table_name=NOM_TABLE_LEGENDES,
        embed_dim=DIMENSIONS,
        use_jsonb=True,
        perform_setup=True,
        indexed_metadata_keys={
            ("file_name", "text"),
            ("page_label", "text"),
            ("figure_id", "text"),
            ("content_type", "text"),
        },
    )


def creer_magasin_descriptions():
    """Ouvre l'index E5 des descriptions de figures validées."""
    return PGVectorStore.from_params(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        table_name=NOM_TABLE_DESCRIPTIONS,
        embed_dim=DIMENSIONS,
        use_jsonb=True,
        perform_setup=True,
        indexed_metadata_keys={
            ("file_name", "text"),
            ("page_label", "text"),
            ("figure_id", "text"),
            ("content_type", "text"),
        },
    )
