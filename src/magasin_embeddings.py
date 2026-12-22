"""Interfaces d'embeddings et de magasin. BGE-M3 et Qdrant ne sont pas installés.

Les cinq index PGVector historiques ne sont ni ouverts ni modifiés ici.
Les tests utilisent un double en mémoire.
"""

from typing import Protocol

SEUIL_DISQUE_GIO = 8
MODELE_CIBLE = "BAAI/bge-m3"
DIMENSIONS_CIBLES = 1024
MAGASIN_CIBLE = "qdrant"
INDEX_HISTORIQUES = (
    "data_chunks",
    "data_maintidoc_table_embeddings",
    "data_maintidoc_image_embeddings",
    "data_maintidoc_figure_text_embeddings",
    "data_maintidoc_figure_description_embeddings",
)


class Embeddings(Protocol):
    """Encodeur remplaçable. L'implémentation cible n'est pas chargée."""

    nom: str
    dimensions: int

    def encoder(self, textes: list[str]) -> list[list[float]]:
        """Retourne un vecteur par texte."""


class MagasinVecteurs(Protocol):
    """Magasin remplaçable, distinct des tables historiques."""

    nom: str

    def ajouter(self, identifiant: str, vecteur: list[float], metadonnees: dict) -> None:
        """Ajoute un vecteur dans ce magasin seulement."""

    def chercher(self, vecteur: list[float], limite: int = 5) -> list[dict]:
        """Retourne les plus proches voisins de ce magasin."""


def configuration_cible(espace_libre_gio: float) -> dict:
    """Décrit la cible sans la déclarer opérationnelle."""
    pret = espace_libre_gio >= SEUIL_DISQUE_GIO
    return {
        "embeddings": MODELE_CIBLE,
        "dimensions": DIMENSIONS_CIBLES,
        "magasin": MAGASIN_CIBLE,
        "operationnel": False,
        "installation_autorisee": pret,
        "index_historiques_intacts": list(INDEX_HISTORIQUES),
        "motif": (
            ""
            if pret
            else f"espace libre {espace_libre_gio:.1f} Gio, seuil {SEUIL_DISQUE_GIO} Gio"
        ),
    }


class EmbeddingsDouble:
    """Encodeur déterministe, sans modèle et sans téléchargement."""

    nom = "double-test"
    dimensions = 4

    def encoder(self, textes: list[str]) -> list[list[float]]:
        vecteurs = []
        for texte in textes:
            total = float(sum(ord(caractere) for caractere in texte) % 97)
            vecteurs.append([total, float(len(texte)), 1.0, 0.0])
        return vecteurs


class MagasinMemoire:
    """Magasin volatile. Il ne parle pas à PostgreSQL."""

    def __init__(self) -> None:
        self.nom = "memoire-test"
        self._lignes: list[dict] = []

    def ajouter(self, identifiant: str, vecteur: list[float], metadonnees: dict) -> None:
        self._lignes.append(
            {"identifiant": identifiant, "vecteur": list(vecteur), "metadonnees": dict(metadonnees)}
        )

    def chercher(self, vecteur: list[float], limite: int = 5) -> list[dict]:
        def distance(ligne: dict) -> float:
            return sum((a - b) ** 2 for a, b in zip(vecteur, ligne["vecteur"]))

        tries = sorted(self._lignes, key=distance)
        return [
            {"identifiant": ligne["identifiant"], "metadonnees": ligne["metadonnees"]}
            for ligne in tries[:limite]
        ]
