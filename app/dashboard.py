"""Point d'entrée du tableau de bord. Lancer : python -m streamlit run app/dashboard.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import utils  # noqa: E402

st.set_page_config(page_title="Chaîne logistique", page_icon="📦", layout="wide")
utils.apply_style()

pages = {
    "Général": [
        st.Page("home.py", title="Accueil", icon="🏠", default=True),
    ],
    "Données métier (MongoDB)": [
        st.Page("pages/1_Vue_ensemble.py", title="Vue d'ensemble", icon="📊"),
    ],
    "Réseau (Neo4j)": [
        st.Page("pages/2_Itineraires.py", title="Itineraires", icon="🚚"),
        st.Page("pages/3_Fragilite_reseau.py", title="Fragilité du réseau", icon="🛡️"),
        st.Page("pages/4_Simulation_rupture.py", title="Simulation de rupture", icon="💥"),
    ],
}
st.navigation(pages).run()