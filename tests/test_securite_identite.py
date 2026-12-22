"""Contrôles d'identité et de jeton, sans client MCP et sans équipement réel."""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from tickets_simulation import (  # noqa: E402
    AutorisationRefusee,
    JetonExpire,
    JetonInvalide,
    ServeurSimulation,
    jeton_approbation,
)


def test() -> None:
    serveur = ServeurSimulation()
    brouillon = serveur.preparer_brouillon("EQ-DEMO-POMPE", "Titre lié", "Texte lié.", "demo-technicien")
    jeton = serveur.approuver_brouillon(brouillon["id"], "demo-technicien")["approval_token"]
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Titre lié", "Texte lié.", jeton, "demo-collegue")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("jeton d'un autre utilisateur accepté")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Titre changé", "Texte lié.", jeton, "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("titre modifié accepté")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Titre lié", "Texte lié.", "", "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("jeton vide accepté")
    empreinte = jeton_approbation("demo-technicien", "EQ-DEMO-POMPE", "Titre lié", "Texte lié.")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Titre lié", "Texte lié.", empreinte, "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("empreinte cliente acceptée")

    ticket = serveur.create_ticket("EQ-DEMO-POMPE", "Titre lié", "Texte lié.", jeton, "demo-technicien")
    identique = serveur.create_ticket("EQ-DEMO-POMPE", "Titre lié", "Texte lié.", jeton, "demo-technicien")
    assert identique["numero"] == ticket["numero"]
    assert len(serveur.tickets) == 1

    expire = ServeurSimulation(duree_jeton=-1)
    autre = expire.preparer_brouillon("EQ-DEMO-POMPE", "Périmé", "Texte périmé.", "demo-technicien")
    jeton_expire = expire.approuver_brouillon(autre["id"], "demo-technicien")["approval_token"]
    try:
        expire.create_ticket("EQ-DEMO-POMPE", "Périmé", "Texte périmé.", jeton_expire, "demo-technicien")
    except JetonExpire:
        pass
    else:
        raise AssertionError("jeton expiré accepté")
    assert expire.tickets == []

    try:
        serveur.get_equipment_history("POMPE-REELLE", "demo-technicien")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("équipement réel accepté")

    api = (RACINE / "src" / "api_maintidoc.py").read_text(encoding="utf-8")
    assert "X-Utilisateur-Demo" not in api
    assert "transport_http_demonstration" not in api
    http = (RACINE / "src" / "transport_http_demonstration.py").read_text(encoding="utf-8")
    assert "pas une authentification publiable" in http
    print("SECURITE_IDENTITE_OK")


if __name__ == "__main__":
    test()
