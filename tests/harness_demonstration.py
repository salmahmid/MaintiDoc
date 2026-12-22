"""Harnais d'interface, sans charger le service documentaire."""

import sys
from pathlib import Path

import streamlit as st

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from interface_demonstration import page_demonstration  # noqa: E402
from tickets_simulation import ServeurSimulation  # noqa: E402

if "serveur_demo" not in st.session_state:
    st.session_state.serveur_demo = ServeurSimulation()
page_demonstration(st.session_state.serveur_demo)
