"""Les protocoles bloqués ne fabriquent pas de mesure."""

import importlib.util
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from protocoles_validation import (  # noqa: E402
    protocole_bot,
    protocole_mcp,
    protocole_reranking,
    protocole_vlm,
)


def test() -> None:
    vlm = protocole_vlm(RACINE / "data" / "partie_2" / "photos")
    assert vlm["statut"] == "BLOQUE"
    assert vlm["resultat_vlm"] is None
    mesures = protocole_reranking(None)
    assert mesures["configurations"] == ["sans_reranker", "reranker_initial", "reranker_adapte"]
    assert mesures["ndcg_at_5"] is None
    assert mesures["mrr_at_10"] is None
    assert mesures["mesure"] is False
    mcp = protocole_mcp()
    assert mcp["paquet_present"] is (importlib.util.find_spec("mcp") is not None)
    assert mcp["statut"] == "BLOQUE"
    assert mcp["resultat"] is None
    bot = protocole_bot(None)
    assert bot["statut"] == "BLOQUE"
    assert bot["resultat"] is None
    print("PROTOCOLES_VALIDATION_OK")


if __name__ == "__main__":
    test()
