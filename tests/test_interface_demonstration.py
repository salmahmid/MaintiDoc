"""Parcours Streamlit de la démonstration, sans modèle documentaire."""

import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from tickets_simulation import BANNIERE  # noqa: E402


def bouton(application: AppTest, libelle: str):
    trouves = [element for element in application.button if element.label == libelle]
    assert trouves, libelle
    return trouves[0]


def test() -> None:
    source = (RACINE / "app.py").read_text(encoding="utf-8")
    assert "page_demonstration" in source
    assert '"Démonstration"' in source
    application = AppTest.from_file(str(RACINE / "tests" / "harness_demonstration.py"), default_timeout=20)
    application.run()
    assert any(BANNIERE in element.value for element in application.warning)
    assert any("MCP" in element.value for element in application.caption)
    assert all("pilotage" not in element.label.casefold() for element in application.button)

    application.text_input[0].set_value("Fuite écran").run()
    application.text_area[0].set_value("Description saisie à l'écran.").run()
    bouton(application, "Préparer le brouillon").click().run()
    assert any("Aucun ticket n'est créé" in element.value for element in application.info)
    assert application.session_state.serveur_demo.tickets == []

    bouton(application, "Approuver ce brouillon et créer le ticket").click().run()
    titres = [element.value for element in application.markdown]
    assert any("Fuite écran" in texte for texte in titres)
    assert len(application.session_state.serveur_demo.tickets) == 1
    assert application.session_state.serveur_demo.tickets[0]["statut"] == "ouvert"

    bouton(application, "Annuler ce ticket").click().run()
    assert application.session_state.serveur_demo.tickets[0]["statut"] == "annule"
    assert any("Aucun ticket ouvert" in element.value for element in application.caption)

    application.selectbox[0].set_value("demo-lecteur").run()
    assert any("ne prépare ni n'approuve" in element.value for element in application.info)
    assert all(element.label != "Préparer le brouillon" for element in application.button)
    print("INTERFACE_DEMONSTRATION_OK")


if __name__ == "__main__":
    test()
