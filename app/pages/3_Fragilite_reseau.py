"""Page Fragilité du réseau : sites centraux, impact réel d'une panne, goulots d'étranglement."""
import sys
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import utils  # noqa: E402
from algorithms import articulation, centralities  # noqa: E402
from resilience import load_clients, minimum_cuts, rank_single_failures  # noqa: E402

utils.page_header("🛡️ Fragilité du réseau",
                  "Quels sites concentrent le trafic, et que se passe-t-il s'ils tombent ?")

G = utils.get_graph()
TYPES = {"Warehouse": "Entrepôt", "Platform": "Plateforme"}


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
cent = centralities(G)
rank = get_ranking(G, clients)
k_cut, cuts = get_cuts(G, clients)

df = cent.merge(rank[["sites_retires", "paires_surcout", "hausse_cout_pct", "hausse_delai_pct",
                      "clients_orphelins"]], left_on="site", right_on="sites_retires")
df["rang_impact"] = df["paires_surcout"].rank(ascending=False, method="min").astype(int)
df["type_fr"] = df["type"].map(TYPES)
corr = df["rang_betw"].corr(df["rang_impact"])
artic = articulation(G)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Points d'articulation", len(artic),
          help="Sites dont la perte seule coupe le réseau en deux")
k2.metric("Sites à retirer pour couper le réseau", k_cut,
          help="Connectivité : taille du plus petit ensemble de sites dont la perte déconnecte le réseau")
top_sites = df[df["betweenness"] == df["betweenness"].max()]["nom"]
k3.metric("Sites les plus centraux", " + ".join(n.replace("Entrepôt ", "").replace("Plateforme ", "")
                                                for n in top_sites))
k4.metric("Corrélation centralité / impact", f"{corr:.2f}",
          help="Corrélation de rang entre la betweenness et l'impact réel d'une panne (1 = identiques)")

tab1, tab2, tab3 = st.tabs(["🗺️ Carte de criticité", "📊 Centralité contre impact réel",
                            "⛓️ Goulots d'étranglement"])

with tab1:
    measure = st.radio("Taille des bulles", ["Betweenness (rôle de passage)", "Degré (nombre de routes)"],
                       horizontal=True)
    col = "betweenness" if measure.startswith("Betweenness") else "degre"
    sizes = 12 + 38 * df[col] / df[col].max()
    fig = utils.network_map(G)
    fig.add_trace(go.Scattergeo(
        lat=[G.nodes[n]["lat"] for n in df["site"]], lon=[G.nodes[n]["lon"] for n in df["site"]],
        mode="markers", name="Criticité",
        marker=dict(size=sizes, color=df["paires_surcout"], colorscale="OrRd", opacity=0.75,
                    line=dict(width=1, color="white"), showscale=True,
                    colorbar=dict(title="Paires en surcoût<br>si le site tombe", len=0.6, x=0.99)),
        text=[f"{r.nom}<br>Betweenness : {r.betweenness:.3f}<br>Routes sortantes : {r.degre}"
              f"<br>Paires en surcoût si panne : {r.paires_surcout}<br>Hausse du coût : +{r.hausse_cout_pct} %"
              for r in df.itertuples()], hoverinfo="text"))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("La taille de la bulle mesure la centralité, sa couleur l'impact réel d'une panne "
               "(simulation de rupture site par site).")

with tab2:
    left, right = st.columns(2)
    with left:
        st.markdown("**10 sites les plus centraux (betweenness)**")
        top = df.sort_values("betweenness", ascending=False).head(10).sort_values("betweenness")
        fig = px.bar(top, x="betweenness", y="nom", color="type_fr", orientation="h", height=420,
                     template="plotly_white", labels={"betweenness": "Betweenness", "nom": "", "type_fr": ""},
                     color_discrete_map={"Entrepôt": "#1f77b4", "Plateforme": "#ff7f0e"})
        st.plotly_chart(fig)
    with right:
        st.markdown("**La centralité prédit-elle l'impact d'une panne ?**")
        df["etiquette"] = [n.replace("Entrepôt ", "").replace("Plateforme ", "")
                           if (a <= 6 or b <= 3) else ""
                           for n, a, b in zip(df["nom"], df["rang_impact"], df["rang_betw"])]
        fig = px.scatter(df, x="betweenness", y="paires_surcout", color="type_fr", text="etiquette",
                         height=420, template="plotly_white",
                         labels={"betweenness": "Betweenness", "paires_surcout": "Paires en surcoût si panne",
                                 "type_fr": ""},
                         color_discrete_map={"Entrepôt": "#1f77b4", "Plateforme": "#ff7f0e"})
        fig.update_traces(textposition="top center", marker=dict(size=11))
        st.plotly_chart(fig)

    gap = df.assign(ecart=df["rang_betw"] - df["rang_impact"]).sort_values("ecart", ascending=False).iloc[0]
    st.info(f"**Lecture.** La corrélation de rang entre centralité et impact réel est de {corr:.2f} : "
            f"la betweenness est un bon indicateur, mais pas suffisant. "
            f"Le site le plus sous-estimé est **{gap['nom']}** : {gap['rang_betw']}ᵉ en centralité, "
            f"mais {gap['rang_impact']}ᵉ en impact d'une panne (+{gap['hausse_cout_pct']} % de coût "
            f"sur les trajets touchés). Il faut donc simuler les pannes, pas seulement calculer des scores.")

    st.markdown("**Détail par site**")
    table = df.sort_values("rang_impact")[["nom", "type_fr", "degre", "betweenness", "rang_betw", "rang_degre",
                                           "paires_surcout", "rang_impact", "hausse_cout_pct",
                                           "hausse_delai_pct", "clients_orphelins"]]
    st.dataframe(table.rename(columns={
        "nom": "site", "type_fr": "type", "degre": "routes sortantes", "rang_betw": "rang betweenness",
        "rang_degre": "rang degré", "paires_surcout": "paires en surcoût", "rang_impact": "rang impact",
        "hausse_cout_pct": "hausse coût (%)", "hausse_delai_pct": "hausse délai (%)",
        "clients_orphelins": "clients orphelins"}), hide_index=True)

with tab3:
    st.markdown(f"**Plus petits ensembles de {k_cut} sites dont la perte coupe le réseau**")
    if artic:
        st.warning("Points d'articulation : " + ", ".join(artic))
    else:
        st.success("Aucun point d'articulation : la perte d'un seul site ne coupe jamais le réseau.")
    st.dataframe(cuts[["noms", "paires_perdues", "clients_orphelins", "clients_deconnectes"]].rename(columns={
        "noms": "sites retirés", "paires_perdues": "paires d'entrepôts coupées",
        "clients_orphelins": "clients orphelins", "clients_deconnectes": "clients déconnectés"}),
        hide_index=True)
    st.caption("Il existe plusieurs ensembles de même taille : on les classe du plus grave au moins grave. "
               "Un site qui revient dans plusieurs d'entre eux est un point de fragilité structurel.")
    counts = {}
    for c in cuts["noms"]:
        for part in c.split(" + "):
            counts[part] = counts.get(part, 0) + 1
    recurrent = sorted(counts.items(), key=lambda kv: -kv[1])[:3]
    st.info("**Sites qui reviennent le plus souvent :** "
            + ", ".join(f"{n} ({c} ensembles sur {len(cuts)})" for n, c in recurrent))