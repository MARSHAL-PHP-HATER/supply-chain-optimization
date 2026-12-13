"""Page Simulation de rupture : que se passe-t-il si des sites tombent ?"""
import sys
from pathlib import Path

import networkx as nx
import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import utils  # noqa: E402
from algorithms import label, metrics  # noqa: E402
from resilience import evaluate, load_clients, minimum_cuts, rank_single_failures  # noqa: E402

st.set_page_config(page_title="Simulation de rupture", page_icon="💥", layout="wide")
utils.apply_style()
utils.page_header("💥 Simulation de rupture",
                  "Que se passe-t-il si un ou plusieurs sites du réseau tombent ?")

G = utils.get_graph()
names = {n: d["name"] for n, d in G.nodes(data=True)}
ids = sorted(G.nodes, key=lambda n: names[n])


@st.cache_data(show_spinner="Chargement des clients…")
def get_clients():
    return load_clients()


@st.cache_data(show_spinner="Test de la perte de chaque site…")
def get_ranking(_G, clients):
    return rank_single_failures(_G, clients)


@st.cache_data(show_spinner="Recherche des goulots d'étranglement…")
def get_cuts(_G, clients):
    return minimum_cuts(_G, clients)


clients = get_clients()
ranking = get_ranking(G, clients)
critical = ranking.iloc[0]["sites_retires"]
k_cut, cuts = get_cuts(G, clients)
worst_cut = cuts.iloc[0]["sites_retires"].split(", ")

presets = {
    "Personnalisé": None,
    f"Site le plus pénalisant ({names[critical]})": [critical],
    f"Pire goulot d'étranglement ({cuts.iloc[0]['noms']})": worst_cut,
    "Région de Casablanca (entrepôt + 3 plateformes)": ["WH-01", "PF-04", "PF-03", "PF-02"],
}

tab1, tab2 = st.tabs(["Scénario de rupture", "Classement des sites"])

with tab1:
    choice = st.selectbox("Scénario", list(presets))
    if presets[choice] is None:
        removed = st.multiselect("Sites à retirer du réseau", ids, default=["PF-04"],
                                 format_func=names.get)
    else:
        removed = presets[choice]
        st.write("Sites retirés : " + ", ".join(names[n] for n in removed))

    if not removed:
        st.info("Sélectionnez au moins un site à retirer.")
    else:
        r = evaluate(G, removed, clients)
        cols = st.columns(5)
        cols[0].metric("Paires d'entrepôts coupées", r["paires_perdues"],
                       help="Couples d'entrepôts qui ne peuvent plus communiquer")
        cols[1].metric("Paires en surcoût", r["paires_surcout"],
                       f"+{r['hausse_cout_pct']} % de coût" if r["paires_surcout"] else None,
                       delta_color="inverse")
        cols[2].metric("Paires plus lentes", r["paires_retard"],
                       f"+{r['hausse_delai_pct']} % de délai" if r["paires_retard"] else None,
                       delta_color="inverse")
        cols[3].metric("Clients orphelins", r["clients_orphelins"],
                       help="Clients servis par un entrepôt retiré")
        cols[4].metric("Clients déconnectés", r["clients_deconnectes"],
                       help="Clients dont l'entrepôt n'est plus relié au reste du réseau")

        st.subheader("Itinéraire de remplacement")
        whs = [n for n in ids if G.nodes[n]["type"] == "Warehouse" and n not in removed]
        c1, c2 = st.columns(2)
        src = c1.selectbox("Départ", whs, index=whs.index("WH-01") if "WH-01" in whs else 0,
                           format_func=names.get)
        dst = c2.selectbox("Arrivée", whs, index=whs.index("WH-05") if "WH-05" in whs else 1,
                           format_func=names.get)

        highlights = []
        if src != dst:
            H = G.copy()
            H.remove_nodes_from(removed)
            before = nx.dijkstra_path(G, src, dst, weight="cost")
            mb = metrics(G, before)
            highlights.append({"path": before, "name": "Avant rupture", "color": "#7f7f7f",
                               "width": 4, "dash": "dash"})
            try:
                after = nx.dijkstra_path(H, src, dst, weight="cost")
                ma = metrics(H, after)
                highlights.append({"path": after, "name": "Après rupture", "color": "#d62728",
                                   "width": 5})
                if after == before:
                    st.success("Cet itinéraire n'est pas touché par la rupture.")
                else:
                    st.warning(f"Itinéraire modifié : coût {mb['cout']} → {ma['cout']} MAD "
                               f"({ma['cout'] / mb['cout'] - 1:+.0%}), délai {mb['delai']} → "
                               f"{ma['delai']} h ({ma['delai'] / mb['delai'] - 1:+.0%}).")
                st.write(f"**Avant :** {label(G, before)}")
                st.write(f"**Après :** {label(H, after)}")
            except nx.NetworkXNoPath:
                st.error("Aucun itinéraire possible : ces deux entrepôts sont coupés l'un de l'autre.")
                st.write(f"**Avant :** {label(G, before)}")
        st.plotly_chart(utils.network_map(G, highlights, removed=removed))

with tab2:
    st.subheader("Impact de la perte de chaque site, pris isolément")
    st.caption("Aucun site seul ne coupe le réseau (paires perdues = 0 partout) : "
               "la perte d'un site provoque des détours, pas une coupure.")
    fig = px.bar(ranking.sort_values("paires_surcout"), x="paires_surcout", y="nom",
                 orientation="h", color="hausse_cout_pct", height=700,
                 color_continuous_scale="OrRd",template="plotly_white",
                 labels={"paires_surcout": "Paires d'entrepôts en surcoût", "nom": "",
                         "hausse_cout_pct": "Hausse du coût (%)"})
    st.plotly_chart(fig)
    st.dataframe(ranking[["nom", "paires_perdues", "paires_surcout", "hausse_cout_pct",
                          "paires_retard", "hausse_delai_pct", "clients_orphelins",
                          "clients_deconnectes"]], hide_index=True)

    st.subheader(f"Plus petits ensembles de sites qui coupent le réseau ({k_cut} sites)")
    st.caption("Il existe plusieurs ensembles de même taille : on les classe du plus grave au moins grave.")
    st.dataframe(cuts[["noms", "paires_perdues", "clients_orphelins", "clients_deconnectes"]],
                 hide_index=True)