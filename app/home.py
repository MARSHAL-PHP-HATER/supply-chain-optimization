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

st.write("")
left, right = st.columns(2)
with left:
    with st.container(border=True):
        st.markdown("#### 🍃 MongoDB : les données métier")
        st.write("Commandes avec leurs lignes imbriquées, stocks par entrepôt, fiches clients "
                 "et fournisseurs. Idéal pour les agrégations : chiffre d'affaires, retards, statuts.")
        if mongo:
            with st.expander("Détail des collections"):
                st.dataframe(pd.DataFrame({"collection": list(mongo), "documents": list(mongo.values())}),
                             hide_index=True)
with right:
    with st.container(border=True):
        st.markdown("#### 🕸️ Neo4j : le réseau logistique")
        st.write("Entrepôts, plateformes et routes avec coût et délai. Idéal pour les parcours "
                 "multi-sauts, les itinéraires alternatifs et la détection des sites critiques.")
        if nodes:
            with st.expander("Détail des nœuds et relations"):
                c1, c2 = st.columns(2)
                c1.dataframe(pd.DataFrame({"nœud": list(nodes), "nombre": list(nodes.values())}),
                             hide_index=True)
                c2.dataframe(pd.DataFrame({"relation": list(rels), "nombre": list(rels.values())}),
                             hide_index=True)

st.write("")
st.markdown("#### Explorer")
CARDS = [
    ("📊 Vue d'ensemble", "Chiffre d'affaires, statuts, retards de livraison, top produits et stocks (MongoDB).",
     "pages/1_Vue_ensemble.py"),
    ("🚚 Itinéraires", "Meilleur trajet entre deux sites selon le coût et le délai, avec alternatives.",
     "pages/2_Itineraires.py"),
    ("🛡️ Fragilité du réseau", "Sites centraux, impact réel d'une panne et goulots d'étranglement.",
     "pages/3_Fragilite_reseau.py"),
    ("💥 Simulation de rupture", "Retirer des sites et mesurer l'impact sur le réseau et les clients.",
     "pages/4_Simulation_rupture.py"),
]
cols = st.columns(2)
for i, (title, text, path) in enumerate(CARDS):
    with cols[i % 2]:
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.caption(text)
            st.page_link(path, label="Ouvrir la page", icon="➡️")