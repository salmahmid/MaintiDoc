"""Doubles d'embeddings et de magasin, sans BGE-M3 ni Qdrant."""

import ast
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

import magasin_embeddings as module  # noqa: E402
from magasin_embeddings import (  # noqa: E402
    EmbeddingsDouble,
    MagasinMemoire,
    configuration_cible,
)


def test() -> None:
    config = configuration_cible(4.8)
    assert config["operationnel"] is False
    assert config["installation_autorisee"] is False
    assert config["embeddings"] == "BAAI/bge-m3"
    assert len(config["index_historiques_intacts"]) == 5
    assert configuration_cible(8)["installation_autorisee"] is True
    assert configuration_cible(8)["operationnel"] is False

    encodeur = EmbeddingsDouble()
    vecteurs = encodeur.encoder(["pompe demo", "pompe demo", "ventilateur demo"])
    assert vecteurs[0] == vecteurs[1]
    assert vecteurs[0] != vecteurs[2]
    assert len(vecteurs[0]) == 4

    magasin = MagasinMemoire()
    magasin.ajouter("a", vecteurs[0], {"famille": "pompes_centrifuges"})
    magasin.ajouter("b", vecteurs[2], {"famille": "ventilateurs_industriels"})
    trouves = magasin.chercher(vecteurs[0], limite=1)
    assert trouves[0]["identifiant"] == "a"

    source = (RACINE / "src" / "magasin_embeddings.py").read_text(encoding="utf-8")
    imports = []
    for noeud in ast.walk(ast.parse(source)):
        if isinstance(noeud, ast.Import):
            imports.extend(alias.name for alias in noeud.names)
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            imports.append(noeud.module)
    assert imports == ["typing"]
    assert module.MODELE_CIBLE == "BAAI/bge-m3"
    print("MAGASIN_EMBEDDINGS_OK")


if __name__ == "__main__":
    test()
