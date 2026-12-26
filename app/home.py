"""Page d'accueil (appelée par dashboard.py)."""
import os

import pandas as pd
import streamlit as st

import utils

utils.page_header("📦 Optimisation d'une chaîne logistique",
                  "Comment optimiser les itinéraires et repérer les points de fragilité d'un réseau ?")

COLLECTIONS = ["customers", "suppliers", "products", "sites", "routes", "inventory", "orders"]


@st.cache_data(ttl=60, show_spinner=False)
def mongo_stats():
    from pymongo import MongoClient
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=3000)
    db = client[os.environ.get("MONGO_DB", "supply_chain")]
    return {name: db[name].count_documents({}) for name in COLLECTIONS}


@st.cache_data(ttl=60, show_spinner=False)
def neo4j_stats():
    driver = utils.algorithms.get_driver()
    with driver.session() as s:
        nodes = {r["k"]: r["n"] for r in s.run(
            "MATCH (n) RETURN labels(n)[0] AS k, count(*) AS n ORDER BY k")}
        rels = {r["k"]: r["n"] for r in s.run(
            "MATCH ()-[r]->() RETURN type(r) AS k, count(*) AS n ORDER BY k")}
    driver.close()
    return nodes, rels


mongo, nodes, rels, errors = {}, {}, {}, []
try:
    mongo = mongo_stats()
except Exception as e:  # noqa: BLE001
    errors.append(f"MongoDB inaccessible : {e}")
try:
    nodes, rels = neo4j_stats()
except Exception as e:  # noqa: BLE001
    errors.append(f"Neo4j inaccessible : {e}")
for msg in errors:
    st.error(msg)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Documents MongoDB", f"{sum(mongo.values()):,}".replace(",", " ") if mongo else "—")
k2.metric("Nœuds Neo4j", sum(nodes.values()) if nodes else "—")
k3.metric("Relations Neo4j", f"{sum(rels.values()):,}".replace(",", " ") if rels else "—")
k4.metric("Routes du réseau", rels.get("ROUTE_TO", "—"))

st.markdown("### 🗄️ Infrastructure des données")

left, right = st.columns(2, gap="large")

with left:
    with st.container(border=True):
        st.markdown("### 🍃 MongoDB")
        st.caption("BASE DE DONNÉES MÉTIER")

        st.write(
            "Gestion centralisée des commandes, clients, fournisseurs, "
            "produits, stocks et livraisons."
        )

        st.metric(
            "Documents enregistrés",
            f"{sum(mongo.values()):,}".replace(",", " ")
            if mongo else "—"
        )

        if mongo:
            with st.expander("Explorer les collections"):
                st.dataframe(
                    pd.DataFrame({
                        "Collection": list(mongo),
                        "Documents": list(mongo.values())
                    }),
                    hide_index=True,
                    use_container_width=True
                )

with right:
    with st.container(border=True):
        st.markdown("### 🕸️ Neo4j")
        st.caption("BASE DE DONNÉES GRAPHE")

        st.write(
            "Modélisation des entrepôts, plateformes et routes "
            "pour analyser les itinéraires et la résilience du réseau."
        )

        st.metric("Nœuds du réseau", sum(nodes.values()) if nodes else "—")
        st.metric("Relations", sum(rels.values()) if rels else "—")

        if nodes:
            with st.expander("Explorer le réseau"):
                c1, c2 = st.columns(2)

                c1.dataframe(
                    pd.DataFrame({
                        "Type": list(nodes),
                        "Nombre": list(nodes.values())
                    }),
                    hide_index=True,
                    use_container_width=True
                )

                c2.dataframe(
                    pd.DataFrame({
                        "Relation": list(rels),
                        "Nombre": list(rels.values())
                    }),
                    hide_index=True,
                    use_container_width=True
                )


st.write("")

st.markdown("### 🚀 Modules de l'application")

CARDS = [
    ("🗂️ Gestion des données",
     "Rechercher, consulter et gérer les collections métier.",
     "pages/5_Gestion_donnees.py"),

    ("📊 Vue d'ensemble",
     "Analyse des commandes, chiffres d'affaires, livraisons et stocks.",
     "pages/1_Vue_ensemble.py"),

    ("🚚 Itinéraires",
     "Calcul des meilleurs trajets selon le coût et le délai.",
     "pages/2_Itineraires.py"),

    ("🛡️ Fragilité du réseau",
     "Identification des sites critiques et des goulots d'étranglement.",
     "pages/3_Fragilite_reseau.py"),

    ("💥 Simulation de rupture",
     "Simulation des pannes et mesure de leurs conséquences.",
     "pages/4_Simulation_rupture.py"),
]

cols = st.columns(2, gap="large")

for i, (title, description, path) in enumerate(CARDS):
    with cols[i % 2]:
        with st.container(border=True):
            st.markdown(f"### {title}")
            st.write(description)
            st.page_link(
                path,
                label="Explorer le module →",
                use_container_width=True
            )
