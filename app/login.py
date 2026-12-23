
"""Page de connexion Supply Chain."""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

import utils
import auth

utils.apply_style()

# Formulaire centré
left, center, right = st.columns([1, 1.15, 1])

with center:
    logo_left, logo_center, logo_right = st.columns([1, 2, 1])
    with logo_center:
        st.image(Path(__file__).resolve().parent.parent / "Supply chain logo v2.png", width=190)

    st.markdown("""
    <div class="login-heading">
        <h2>Bienvenue</h2>
        <p>Connectez-vous à votre espace de travail</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("login_form"):
        st.markdown("#### Identification")

        username = st.text_input(
            "Nom d'utilisateur",
            placeholder="Votre identifiant",
            help="Saisissez votre nom d'utilisateur."
        )

        password = st.text_input(
            "Mot de passe",
            type="password",
            placeholder="Votre mot de passe"
        )

        submitted = st.form_submit_button(
            "Se connecter",
            type="primary",
            use_container_width=True,
            icon=":material/login:"
        )

    if submitted:
        if not username.strip() or not password:
            st.warning("Veuillez saisir votre identifiant et votre mot de passe.")
        else:
            try:
                db = utils.get_mongo_db()

                if db.users.count_documents({}) == 0:
                    st.warning(
                        "Aucun compte utilisateur trouvé. "
                        "Vérifiez la création des comptes."
                    )
                else:
                    connected_user = auth.authenticate(
                        db,
                        username.strip(),
                        password
                    )

                    if connected_user:
                        st.session_state["user"] = connected_user
                        st.rerun()
                    else:
                        st.error("Identifiant ou mot de passe incorrect.")

            except Exception as e:
                st.error(f"Connexion à MongoDB impossible : {e}")

    st.markdown(
        '<div class="login-footer">Supply Chain Management · Accès sécurisé</div>',
        unsafe_allow_html=True
    )
