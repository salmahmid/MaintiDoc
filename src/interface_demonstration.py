"""Page Streamlit de la démonstration de tickets.

Les boutons appellent le serveur fictif. Aucun indicateur d'approbation
n'est accepté depuis l'écran, et aucun équipement réel n'est contacté.
"""

import streamlit as st

from tickets_simulation import (
    BANNIERE,
    AutorisationRefusee,
    DoublonTicket,
    JetonExpire,
    JetonInvalide,
    ServeurSimulation,
)


def page_demonstration(serveur: ServeurSimulation) -> None:
    """Affiche l'historique, les brouillons et les annulations de démonstration."""
    st.header("Démonstration locale")
    st.warning(BANNIERE)
    st.caption(
        "Cette page appelle le serveur fictif local. Le protocole MCP stdio "
        "est un autre processus : il n'est pas servi ici et ne pilote aucun équipement."
    )
    utilisateur = st.selectbox(
        "Utilisateur de démonstration",
        list(serveur.utilisateurs),
        key="demo_user",
    )
    equipement = st.selectbox(
        "Équipement fictif",
        sorted(serveur.equipements),
        key="demo_equipment",
    )
    try:
        historique = serveur.get_equipment_history(equipement, utilisateur)
        tickets = serveur.get_open_tickets(equipement, utilisateur)
    except AutorisationRefusee as erreur:
        st.error(str(erreur))
        return

    st.subheader("Historique")
    for evenement in historique:
        st.markdown(f"- {evenement['date']} — {evenement['evenement']}")

    st.subheader("Tickets ouverts")
    if not tickets:
        st.caption("Aucun ticket ouvert.")
    role = serveur.utilisateurs[utilisateur]
    for ticket in tickets:
        st.markdown(f"`{ticket['title']}` — {ticket['statut']} — {ticket['banniere']}")
        if role == "creer" and st.button("Annuler ce ticket", key=f"annuler-{ticket['numero']}"):
            try:
                serveur.annuler(ticket["equipment_id"], ticket["title"], utilisateur)
            except (AutorisationRefusee, ValueError) as erreur:
                st.error(str(erreur))
            else:
                st.rerun()

    st.subheader("Brouillon")
    if role != "creer":
        st.info("Cet utilisateur consulte la démonstration. Il ne prépare ni n'approuve de ticket.")
        return
    titre = st.text_input("Titre du brouillon", key="demo_titre")
    description = st.text_area("Description du brouillon", key="demo_description")
    if st.button("Préparer le brouillon"):
        try:
            st.session_state.demo_brouillon = serveur.preparer_brouillon(
                equipement, titre, description, utilisateur
            )
        except (AutorisationRefusee, ValueError) as erreur:
            st.error(str(erreur))
    brouillon = st.session_state.get("demo_brouillon")
    if not brouillon or brouillon.get("statut") != "brouillon":
        return
    if brouillon["user_id"] != utilisateur or brouillon["equipment_id"] != equipement:
        st.caption("Le brouillon affiché appartient à une autre sélection.")
        return
    st.info(f"Brouillon préparé. Aucun ticket n'est créé. Identifiant : `{brouillon['id']}`")
    if st.button("Approuver ce brouillon et créer le ticket"):
        try:
            approbation = serveur.approuver_brouillon(brouillon["id"], utilisateur)
            serveur.create_ticket(
                brouillon["equipment_id"],
                brouillon["title"],
                brouillon["description"],
                approbation["approval_token"],
                utilisateur,
            )
        except (AutorisationRefusee, JetonInvalide, JetonExpire, DoublonTicket, ValueError) as erreur:
            st.error(str(erreur))
        else:
            st.session_state.demo_brouillon = None
            st.rerun()
