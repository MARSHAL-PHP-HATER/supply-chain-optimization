
"""Point d'entrée du tableau de bord."""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import utils

st.set_page_config(
    page_title="SupplyFlow | Supply Chain Platform",
    page_icon=str(Path(__file__).resolve().parent.parent / "Supply chain logo v2.png"),
    layout="wide",
    initial_sidebar_state="expanded"
)

utils.apply_style()

ROLE_LABELS = {
    "admin": "Administrateur",
    "viewer": "Lecture seule"
}

user = st.session_state.get("user")

if user is None:
    pages = [
        st.Page(
            "login.py",
            title="Connexion",
            icon=":material/login:",
            default=True
        )
    ]
    nav = st.navigation(pages, position="hidden")

else:
    pages = {
        "GÉNÉRAL": [
            st.Page(
                "home.py",
                title="Accueil",
                icon=":material/home:",
                default=True
            ),
        ],
        "DONNÉES MÉTIER": [
            st.Page(
                "pages/1_Vue_ensemble.py",
                title="Vue d'ensemble",
                icon=":material/analytics:"
            ),
            st.Page(
                "pages/5_Gestion_donnees.py",
                title="Gestion des données",
                icon=":material/edit_document:"
            ),
        ],
        "RÉSEAU LOGISTIQUE": [
            st.Page(
                "pages/2_Itineraires.py",
                title="Itinéraires",
                icon=":material/route:"
            ),
            st.Page(
                "pages/3_Fragilite_reseau.py",
                title="Fragilité du réseau",
                icon=":material/shield:"
            ),
            st.Page(
                "pages/4_Simulation_rupture.py",
                title="Simulation de rupture",
                icon=":material/hub:"
            ),
        ],
    }

    nav = st.navigation(pages)

    # Profil utilisateur en bas de la barre latérale
    with st.sidebar:
        st.markdown("---")

        full_name = (
            user.get("full_name")
            or user.get("username", "Utilisateur")
        )

        role = ROLE_LABELS.get(
            user.get("role"),
            "Utilisateur"
        )

        st.markdown(
            f"""
            <div class="user-card">
                <div class="user-avatar">👤</div>
                <div class="user-name">{full_name}</div>
                <div class="user-role">{role}</div>
            </div>
            """,
            unsafe_allow_html=True
        )

        if st.button(
            "Déconnexion",
            icon=":material/logout:",
            key="logout_button",
            use_container_width=True
        ):
            st.session_state.pop("user", None)
            st.rerun()

nav.run()
