"""Douze contrôles métier. Ce fichier ne lance pas le client MCP."""

import importlib.util
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from protocoles_validation import protocole_mcp  # noqa: E402
from tickets_simulation import (  # noqa: E402
    AutorisationRefusee,
    JetonExpire,
    JetonInvalide,
    ServeurSimulation,
    construire_graphe,
    jeton_approbation,
)


def emettre(serveur: ServeurSimulation, titre: str, description: str, user_id: str = "demo-technicien"):
    brouillon = serveur.preparer_brouillon("EQ-DEMO-POMPE", titre, description, user_id)
    jeton = serveur.approuver_brouillon(brouillon["id"], user_id)["approval_token"]
    return brouillon, jeton


def test() -> None:
    serveur = ServeurSimulation()
    historique = serveur.get_equipment_history("EQ-DEMO-POMPE", "demo-lecteur")
    assert historique and historique[0]["evenement"] == "contrôle fictif"
    assert serveur.get_open_tickets("EQ-DEMO-VENTILATEUR", "demo-lecteur") == []

    avant = len(serveur.tickets)
    brouillon = serveur.preparer_brouillon("EQ-DEMO-POMPE", "Titre fictif", "Texte exact.", "demo-technicien")
    assert brouillon["statut"] == "brouillon"
    assert len(serveur.tickets) == avant

    approbation = serveur.approuver_brouillon(brouillon["id"], "demo-technicien")
    assert len(serveur.tickets) == avant
    ticket = serveur.create_ticket(
        "EQ-DEMO-POMPE", "Titre fictif", "Texte exact.", approbation["approval_token"], "demo-technicien"
    )
    assert ticket["numero"] == 1
    identique = serveur.create_ticket(
        "EQ-DEMO-POMPE", "Titre fictif", "Texte exact.", approbation["approval_token"], "demo-technicien"
    )
    assert identique["numero"] == 1
    assert len(serveur.get_open_tickets("EQ-DEMO-POMPE", "demo-technicien")) == 1

    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Titre fictif", "Texte exact.", "", "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("création sans jeton")

    serveur.annuler("EQ-DEMO-POMPE", "Titre fictif", "demo-technicien")
    try:
        serveur.create_ticket(
            "EQ-DEMO-POMPE", "Titre fictif", "Texte exact.", approbation["approval_token"], "demo-technicien"
        )
    except JetonInvalide:
        pass
    else:
        raise AssertionError("jeton accepté après annulation")

    _, jeton = emettre(serveur, "Autre titre", "Texte exact.")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Autre titre", "Texte modifié.", jeton, "demo-technicien")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("contenu modifié accepté")
    try:
        serveur.create_ticket("EQ-DEMO-POMPE", "Autre titre", "Texte exact.", jeton, "demo-collegue")
    except JetonInvalide:
        pass
    else:
        raise AssertionError("autre utilisateur accepté")
    try:
        serveur.approuver_brouillon(brouillon["id"], "demo-collegue")
    except (AutorisationRefusee, JetonInvalide):
        pass
    else:
        raise AssertionError("approbation par un autre utilisateur")

    try:
        serveur.get_equipment_history("EQ-DEMO-INCONNU", "demo-lecteur")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("équipement inconnu accepté")
    try:
        serveur.get_equipment_history("POMPE-REELLE", "demo-lecteur")
    except AutorisationRefusee:
        pass
    else:
        raise AssertionError("équipement réel accepté")

    horloge = {"t": 0.0}
    differe = ServeurSimulation(horloge=lambda: horloge["t"])
    _, jeton_court = emettre(differe, "Titre temporaire", "Description temporaire.")
    horloge["t"] = 1000
    try:
        differe.create_ticket(
            "EQ-DEMO-POMPE", "Titre temporaire", "Description temporaire.", jeton_court, "demo-technicien"
        )
    except JetonExpire:
        pass
    else:
        raise AssertionError("jeton expiré accepté")

    try:
        construire_graphe(ServeurSimulation()).invoke(
            {"equipment_id": "EQ-DEMO-POMPE", "user_id": "demo-technicien", "action": "pilotage_machine"}
        )
    except ValueError as erreur:
        assert "inconnue" in str(erreur)
    else:
        raise AssertionError("pilotage accepté")

    empreinte = jeton_approbation("demo-technicien", "EQ-DEMO-POMPE", "Titre fictif", "Texte exact.")
    assert empreinte not in serveur.jetons
    source = (RACINE / "src" / "tickets_simulation.py").read_text(encoding="utf-8")
    assert "psycopg" not in source
    assert "socket" not in source
    mcp = protocole_mcp()
    assert mcp["paquet_present"] is (importlib.util.find_spec("mcp") is not None)
    assert mcp["statut"] == "BLOQUE"
    assert mcp["resultat"] is None
    print("TICKETS_METIER_OK")


if __name__ == "__main__":
    test()
