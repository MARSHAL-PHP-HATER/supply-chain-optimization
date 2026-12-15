"""Fonctions communes aux pages du tableau de bord."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import algorithms  # noqa: E402


CSS = """
<style>
.block-container {padding-top: 1.6rem; max-width: 1280px;}
#MainMenu, footer {visibility: hidden;}
[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #E1E8F0; border-radius: 12px;
    padding: 14px 18px; box-shadow: 0 1px 3px rgba(16, 42, 67, 0.07);}
[data-testid="stMetricLabel"] p {font-size: 0.85rem; color: #52667A;}
[data-testid="stMetricValue"] {font-weight: 700; color: #12355B;}
button[data-baseweb="tab"] {font-weight: 600;}
.hero {background: linear-gradient(120deg, #12355B 0%, #1F6FB2 100%); padding: 22px 28px;
    border-radius: 14px; margin-bottom: 18px;}
.hero-title {color: #FFFFFF; font-size: 1.85rem; font-weight: 700; line-height: 1.2;}
.hero-sub {color: #D6E4F2; font-size: 1rem; margin-top: 6px;}

/* ---- Menu latéral ---- */
[data-testid="stSidebar"] {background: linear-gradient(180deg, #0E2A47 0%, #12355B 55%, #1A5A94 100%);
    border-right: none;}
[data-testid="stSidebarNav"]::before {content: "📦 Supply Chain"; display: block; color: #FFFFFF;
    font-size: 1.3rem; font-weight: 700; padding: 18px 20px 10px 20px;}
[data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] span {color: #8FB4D9 !important;
    text-transform: uppercase; font-size: 0.72rem; letter-spacing: 0.08em;}
[data-testid="stSidebarNavLink"] {border-radius: 10px; margin: 2px 10px; padding: 9px 12px;
    border-left: 4px solid transparent;}
[data-testid="stSidebarNavLink"] span {color: #D6E4F2 !important;}
[data-testid="stSidebarNavLink"]:hover {background: rgba(255, 255, 255, 0.12);}
[data-testid="stSidebarNavLink"][aria-current="page"] {background: rgba(255, 255, 255, 0.18);
    border-left: 4px solid #F28C28;}
[data-testid="stSidebarNavLink"][aria-current="page"] span {color: #FFFFFF !important; font-weight: 600;}
[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarCollapseButton"] svg {color: #D6E4F2 !important;}
</style>
"""


def apply_style():
    """Injecte le style commun (à appeler juste après st.set_page_config)."""
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title, subtitle=""):
    """Bandeau de titre en haut de page."""
    st.markdown(f'<div class="hero"><div class="hero-title">{title}</div>'
                f'<div class="hero-sub">{subtitle}</div></div>', unsafe_allow_html=True)


@st.cache_resource(show_spinner="Chargement du réseau depuis Neo4j…")
def get_graph():
    """Graphe NetworkX des routes, avec les coordonnées GPS de chaque site."""
    G = algorithms.load_graph()
    driver = algorithms.get_driver()
    with driver.session() as s:
        rows = s.run("MATCH (n) WHERE n:Warehouse OR n:Platform "
                     "RETURN n.site_id AS id, n.lat AS lat, n.lon AS lon")
        for r in rows:
            G.nodes[r["id"]]["lat"] = r["lat"]
            G.nodes[r["id"]]["lon"] = r["lon"]
    driver.close()
    return G


def weight_fn(G, alpha):
    """Poids d'une route : alpha * coût + (1 - alpha) * délai, chacun normalisé."""
    cmax = max(d["cost"] for _, _, d in G.edges(data=True))
    dmax = max(d["delay"] for _, _, d in G.edges(data=True))
    return lambda u, v, d: alpha * d["cost"] / cmax + (1 - alpha) * d["delay"] / dmax


def network_map(G, highlights=(), removed=()):
    """Carte du réseau. highlights : liste de dicts {path, name, color, width, dash}."""
    fig = go.Figure()
    lats, lons = [], []
    for u, v in G.edges:
        if u < v:
            lats += [G.nodes[u]["lat"], G.nodes[v]["lat"], None]
            lons += [G.nodes[u]["lon"], G.nodes[v]["lon"], None]
    fig.add_trace(go.Scattergeo(lat=lats, lon=lons, mode="lines", hoverinfo="skip",
                                line=dict(width=0.7, color="#c4c4c4"), showlegend=False))
    for h in highlights:
        p = h["path"]
        fig.add_trace(go.Scattergeo(
            lat=[G.nodes[n]["lat"] for n in p], lon=[G.nodes[n]["lon"] for n in p],
            mode="lines", name=h["name"], hoverinfo="name",
            line=dict(width=h.get("width", 4), color=h.get("color", "#d62728"),
                      dash=h.get("dash", "solid"))))
    for typ, symbol, color in (("Warehouse", "square", "#1f77b4"), ("Platform", "diamond", "#ff7f0e")):
        nodes = [n for n, d in G.nodes(data=True) if d["type"] == typ]
        fig.add_trace(go.Scattergeo(
            lat=[G.nodes[n]["lat"] for n in nodes], lon=[G.nodes[n]["lon"] for n in nodes],
            mode="markers", name="Entrepôt" if typ == "Warehouse" else "Plateforme",
            text=[G.nodes[n]["name"] for n in nodes], hoverinfo="text",
            marker=dict(size=9, symbol=symbol, color=color, line=dict(width=1, color="white"))))
    if removed:
        fig.add_trace(go.Scattergeo(
            lat=[G.nodes[n]["lat"] for n in removed], lon=[G.nodes[n]["lon"] for n in removed],
            mode="markers", name="Site en rupture", hoverinfo="skip",
            marker=dict(size=16, symbol="x", color="#d62728", line=dict(width=2))))
    fig.update_geos(lonaxis_range=[-17.5, 0], lataxis_range=[22.5, 36.5], resolution=50,
                    showcountries=True, countrycolor="#999999", showland=True,
                    landcolor="rgba(240,240,235,0.6)", showocean=True, oceancolor="rgba(200,225,245,0.5)",
                    projection_type="mercator")
    fig.update_layout(height=640, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="sans-serif", color="#16293D"),
                      legend=dict(orientation="h", yanchor="bottom", y=0.01, x=0.01,
                                  bgcolor="rgba(255,255,255,0.7)"))
    return fig