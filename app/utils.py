"""Fonctions communes aux pages du tableau de bord."""
import base64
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

/* ====== CONFIGURATION GÉNÉRALE ====== */

.block-container {
    padding-top: 0.8rem !important;
    padding-bottom: 2rem !important;
    max-width: 1450px;
}

#MainMenu, footer {
    visibility: hidden;
}

[data-testid="stAppViewContainer"] {
    background: #F4F7FB;
}

[data-testid="stHeader"] {
    background: transparent;
}

/* ====== TITRES ====== */

h1, h2, h3, h4 {
    color: #142D4E !important;
    font-weight: 700 !important;
}

p, label {
    color: #52657A;
}

/* ====== HEADER / HERO ====== */

.hero {
    background: linear-gradient(115deg, #102A43 0%, #164E7A 55%, #2176B5 100%);
    padding: 30px 34px;
    border-radius: 18px;
    margin-bottom: 28px;
    box-shadow: 0 8px 22px rgba(16, 42, 67, 0.12);
    position: relative;
    overflow: hidden;
}

.hero-title {
    color: #FFFFFF;
    font-size: 2rem;
    font-weight: 750;
    line-height: 1.3;
}

.hero-sub {
    color: #D6E6F5;
    font-size: 1rem;
    margin-top: 9px;
}

/* ====== SIDEBAR ====== */

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #102A43 0%, #153E60 65%, #1B527A 100%);
}

[data-testid="stSidebarNav"]::before {
    content: "📦 SUPPLY CHAIN";
    display: block;
    color: white;
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: 1px;
    padding: 25px 18px 25px;
    border-bottom: 1px solid rgba(255,255,255,0.15);
    margin-bottom: 18px;
}

[data-testid="stNavSectionHeader"],
[data-testid="stNavSectionHeader"] span {
    color: #8FB4D9 !important;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
}

[data-testid="stSidebarNavLink"] {
    border-radius: 10px;
    margin: 4px 10px;
    padding: 11px 13px;
    transition: all 0.2s ease;
}

[data-testid="stSidebarNavLink"] span {
    color: #DCEAF7 !important;
}

[data-testid="stSidebarNavLink"]:hover {
    background: rgba(255,255,255,0.12);
}

[data-testid="stSidebarNavLink"][aria-current="page"] {
    background: #2176B5;
    border-left: 4px solid #F59E0B;
}

[data-testid="stSidebarNavLink"][aria-current="page"] span {
    color: white !important;
    font-weight: 700;
}

/* Informations utilisateur */

[data-testid="stSidebarUserContent"] {
    background: rgba(255,255,255,0.08);
    border-radius: 12px;
    padding: 12px;
    margin: 12px;
}

[data-testid="stSidebarUserContent"] p,
[data-testid="stSidebarUserContent"] span {
    color: white !important;
}

[data-testid="stSidebarUserContent"] button {
    background: #E67E22;
    border: none;
    border-radius: 8px;
}

[data-testid="stSidebarUserContent"] button p {
    color: white !important;
}

/* ====== INDICATEURS KPI ====== */

[data-testid="stMetric"] {
    background: white;
    border: 1px solid #E4EAF1;
    border-radius: 15px;
    padding: 20px;
    box-shadow: 0 3px 12px rgba(20,45,78,0.05);
    transition: transform 0.2s, box-shadow 0.2s;
}

[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 7px 18px rgba(20,45,78,0.10);
}

[data-testid="stMetricLabel"] p {
    color: #718096;
    font-size: 0.82rem;
    font-weight: 600;
}

[data-testid="stMetricValue"] {
    color: #164E7A;
    font-weight: 800;
    font-size: 1.8rem;
}

/* ====== CARTES ====== */

[data-testid="stVerticalBlockBorderWrapper"] {
    background: white;
    border: 1px solid #E4EAF1;
    border-radius: 15px;
    padding: 12px;
    box-shadow: 0 3px 12px rgba(20,45,78,0.04);
}

/* ====== BOUTONS ====== */

.stButton > button,
.stFormSubmitButton > button {
    background: #1769AA;
    color: white;
    border: none;
    border-radius: 9px;
    padding: 10px 20px;
    font-weight: 650;
    transition: all 0.2s ease;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background: #104B7A;
    color: white;
    border: none;
}

/* ====== CHAMPS DE SAISIE ====== */

[data-baseweb="input"],
[data-baseweb="select"],
[data-baseweb="textarea"] {
    border-radius: 9px;
}

[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input {
    border-radius: 9px;
    background: white;
}

/* ====== ONGLETS ====== */

button[data-baseweb="tab"] {
    font-weight: 650;
    color: #718096;
    padding: 12px 18px;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: #1769AA;
}

/* ====== TABLEAUX ====== */

[data-testid="stDataFrame"] {
    border: 1px solid #E4EAF1;
    border-radius: 12px;
    overflow: hidden;
}

/* ====== EXPANDER ====== */

[data-testid="stExpander"] {
    background: white;
    border: 1px solid #E4EAF1;
    border-radius: 12px;
}

/* ====== MESSAGES ====== */

[data-testid="stAlert"] {
    border-radius: 12px;
}

/* ====== GRAPHIQUES ====== */

[data-testid="stPlotlyChart"] {
    background: white;
    border: 1px solid #E4EAF1;
    border-radius: 14px;
    padding: 8px;
}

/* ====== FORMULAIRES ====== */

[data-testid="stForm"] {
    background: white;
    padding: 25px;
    border: 1px solid #E4EAF1;
    border-radius: 15px;
}
/* Texte général */
html, body, [data-testid="stAppViewContainer"] {
    color: #1E293B !important;
}

/* Titres */
h1, h2, h3, h4 {
    color: #102A43 !important;
}

/* Paragraphes et textes */
p, label, span, li {
    color: #334155;
}

/* Champs de saisie */
input, textarea {
    color: #1E293B !important;
    background-color: #FFFFFF !important;
}

/* Tableaux */
[data-testid="stDataFrame"] {
    color: #1E293B !important;
}

/* Métriques */
[data-testid="stMetricValue"],
[data-testid="stMetricLabel"] {
    color: #102A43 !important;
}

/* Onglets */
button[data-baseweb="tab"] {
    color: #1E293B !important;
}

/* ===== BARRE LATÉRALE ===== */

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #102A43 0%,
        #153E60 60%,
        #1B527A 100%
    );
}

/* Logo du dashboard */
[data-testid="stSidebarNav"]::before {
    content: "📦  SUPPLY CHAIN";
    display: block;
    color: #FFFFFF;
    font-size: 21px;
    font-weight: 800;
    letter-spacing: 1px;
    padding: 25px 15px;
    border-bottom: 1px solid rgba(255,255,255,0.15);
    margin-bottom: 20px;
}

/* Titres des sections */
[data-testid="stNavSectionHeader"] span {
    color: #8FB4D9 !important;
    font-weight: 700;
    font-size: 12px;
}

/* Boutons de navigation */
[data-testid="stSidebarNavLink"] {
    border-radius: 10px;
    margin: 5px 8px;
    padding: 12px 14px;
    transition: 0.2s ease;
}

[data-testid="stSidebarNavLink"] span {
    color: #DCEAF7 !important;
}

[data-testid="stSidebarNavLink"]:hover {
    background: rgba(255,255,255,0.12);
}

[data-testid="stSidebarNavLink"][aria-current="page"] {
    background: #2176B5;
    border-left: 4px solid #F59E0B;
}

[data-testid="stSidebarNavLink"][aria-current="page"] span {
    color: white !important;
    font-weight: 700;
}
/* Carte utilisateur compacte */
.user-card {
    background: rgba(255,255,255,0.09);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 14px;
    padding: 16px 12px;
    margin-top: 12px;
    margin-bottom: 10px;
    text-align: center;
}

.user-avatar {
    width: 45px;
    height: 45px;
    margin: 0 auto 10px;
    background: #2176B5;
    border-radius: 50%;
    display: flex;
    justify-content: center;
    align-items: center;
    font-size: 22px;
}

.user-name {
    color: #FFFFFF !important;
    font-size: 16px;
    font-weight: 700;
}

.user-role {
    color: #B8D2E8 !important;
    font-size: 12px;
    margin-top: 5px;
}

/* Déconnexion */
.st-key-logout_button {
    margin-top: 5px;
}

.st-key-logout_button button {
    background: #D9534F !important;
    color: white !important;
    border: none !important;
    border-radius: 9px !important;
}

/* Réduire l'espace avant le premier élément */
[data-testid="stAppViewBlockContainer"] {
    padding-top: 0.8rem !important;
}

/* Réduire l'espace du bandeau */
.hero {
    margin-top: 0 !important;
    margin-bottom: 22px !important;
    padding: 24px 32px !important;
}





/* Bouton déconnexion */
.st-key-logout_button button {
    background: #D9534F !important;
    color: white !important;
    border: none !important;
    border-radius: 9px !important;
    font-weight: 650 !important;
}

.st-key-logout_button button:hover {
    background: #B83D39 !important;
}

/* Éviter les textes illisibles dans la barre latérale */
[data-testid="stSidebar"] p {
    color: #DCEAF7;
}
/* ===== PAGE DE CONNEXION ===== */

.login-hero {
    text-align: center;
    padding: 35px 20px 25px;
    margin: 10px auto 30px;
    max-width: 750px;
}

.login-logo {
    font-size: 48px;
    margin-bottom: 8px;
}

.login-hero h1 {
    color: #FFFFFF !important;
    font-size: 32px;
    letter-spacing: 2px;
    margin: 0;
}

.login-hero p {
    color: #D6E6F5 !important;
    font-size: 16px;
    margin-top: 10px;
}

.login-hero span {
    color: #64748B;
    font-size: 14px;
}

.login-line {
    height: 3px;
    width: 65px;
    background: #F59E0B;
    margin: 18px auto;
    border-radius: 5px;
}

.login-heading {
    text-align: center;
    margin-bottom: 20px;
}

.login-heading h2 {
    color: #102A43 !important;
    margin-bottom: 5px;
}

.login-heading p {
    color: #64748B !important;
}

.login-footer {
    text-align: center;
    color: #718096;
    font-size: 12px;
    margin-top: 20px;
}
.login-hero {
    background: linear-gradient(115deg, #102A43, #2176B5);
    border-radius: 18px;
    box-shadow: 0 8px 22px rgba(16, 42, 67, 0.12);
}
</style>
"""


MODERN_CSS = """
<style>
.block-container {
    max-width: 1480px !important;
    padding: 2rem 2rem 3rem !important;
}
[data-testid="stAppViewContainer"] { background: #f4f7fb; }
[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }
h1, h2, h3, h4 { color: #12263a !important; letter-spacing: -0.025em; }
p, label { color: #526477; }
.hero {
    position: relative;
    overflow: hidden;
    padding: 30px 34px;
    margin: 0 0 26px;
    border: 1px solid rgba(255,255,255,.12);
    border-radius: 22px;
    background: linear-gradient(118deg, #10263d 0%, #16465c 58%, #087e83 120%);
    box-shadow: 0 14px 35px rgba(16,38,61,.13);
}
.hero::after {
    content: "";
    position: absolute;
    right: -48px;
    top: -118px;
    width: 280px;
    height: 280px;
    border: 1px solid rgba(255,255,255,.14);
    border-radius: 50%;
    box-shadow: 0 0 0 28px rgba(255,255,255,.035), 0 0 0 58px rgba(255,255,255,.025);
    pointer-events: none;
}
.hero-title { color: #fff; font-size: 1.85rem; font-weight: 760; line-height: 1.2; }
.hero-sub { color: #d3e6ea; font-size: 1rem; margin-top: 8px; }
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0e1d30 0%, #122a3b 65%, #123b45 120%);
    border-right: 1px solid rgba(255,255,255,.06);
}
[data-testid="stSidebarNav"]::before {
    content: "";
    display: block;
    height: 136px;
    margin: 12px 12px 18px;
    border-radius: 14px;
    background-color: #fff;
    background-position: center;
    background-repeat: no-repeat;
    background-size: contain;
    border-bottom: 1px solid rgba(255,255,255,.1);
}
[data-testid="stNavSectionHeader"] span {
    color: #80a9b3 !important;
    font-size: .68rem;
    font-weight: 750;
    letter-spacing: .12em;
}
[data-testid="stSidebarNavLink"] {
    margin: 4px 9px;
    padding: 10px 12px;
    border-radius: 10px;
    transition: background .18s ease, transform .18s ease;
}
[data-testid="stSidebarNavLink"] span { color: #d7e2e9 !important; }
[data-testid="stSidebarNavLink"]:hover { background: rgba(255,255,255,.09); transform: translateX(2px); }
[data-testid="stSidebarNavLink"][aria-current="page"] {
    background: rgba(37, 170, 159, .2);
    box-shadow: inset 3px 0 #55d2c1;
}
[data-testid="stSidebarNavLink"][aria-current="page"] span { color: #fff !important; font-weight: 700; }
[data-testid="stMetric"] {
    min-height: 118px;
    padding: 20px 21px;
    border: 1px solid #e4ebf1;
    border-radius: 16px;
    background: #fff;
    box-shadow: 0 5px 18px rgba(21,43,63,.045);
}
[data-testid="stMetricLabel"] p { color: #67798b; font-size: .8rem; font-weight: 650; }
[data-testid="stMetricValue"] { color: #123b50; font-weight: 780; font-size: 1.65rem; }
[data-testid="stVerticalBlockBorderWrapper"] {
    border: 1px solid #e3eaf0;
    border-radius: 16px;
    background: #fff;
    box-shadow: 0 5px 18px rgba(21,43,63,.035);
}
[data-testid="stTabs"] [role="tablist"] {
    gap: 6px;
    border-bottom: 1px solid #e2eaf0;
}
[data-testid="stTabs"] button[role="tab"] {
    padding: 11px 15px;
    color: #64778a;
    font-weight: 650;
}
[data-testid="stTabs"] button[aria-selected="true"] {
    color: #087e83;
    border-bottom-color: #14a99b;
}
.stButton > button, .stFormSubmitButton > button, [data-testid="stPageLink"] a {
    min-height: 42px;
    border-radius: 10px;
    font-weight: 650;
    transition: transform .16s ease, box-shadow .16s ease, background .16s ease;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
    border: 0;
    color: #fff !important;
    background: linear-gradient(110deg, #087e83, #12a695);
    box-shadow: 0 5px 12px rgba(8,126,131,.18);
}
.stFormSubmitButton > button,
[data-testid="stFormSubmitButton"] button {
    border: 0 !important;
    color: #fff !important;
    background: #087e83 !important;
    box-shadow: 0 5px 12px rgba(8,126,131,.18);
}
.stFormSubmitButton > button *,
[data-testid="stFormSubmitButton"] button * { color: #fff !important; }
.stFormSubmitButton > button:hover,
[data-testid="stFormSubmitButton"] button:hover { background: #06676b !important; }
.stButton > button:hover, .stFormSubmitButton > button:hover { transform: translateY(-1px); }
[data-baseweb="input"], [data-baseweb="select"], [data-baseweb="textarea"] { border-radius: 9px; }
input, textarea { border-radius: 9px !important; }
[data-testid="stDataFrame"] {
    overflow: hidden;
    border: 1px solid #e2eaf0;
    border-radius: 12px;
    background: #fff;
}
[data-testid="stPlotlyChart"] {
    padding: 8px;
    border: 1px solid #e3eaf0;
    border-radius: 14px;
    background: #fff;
    box-shadow: 0 5px 18px rgba(21,43,63,.035);
}
[data-testid="stExpander"] {
    border: 1px solid #e3eaf0;
    border-radius: 12px;
    background: #fff;
}
[data-testid="stAlert"] { border-radius: 12px; }
.user-card {
    margin: 12px 9px;
    padding: 15px 12px;
    border: 1px solid rgba(255,255,255,.13);
    border-radius: 14px;
    background: rgba(255,255,255,.07);
    text-align: center;
}
.user-avatar {
    display: grid;
    place-items: center;
    width: 42px;
    height: 42px;
    margin: 0 auto 9px;
    border-radius: 50%;
    color: #fff;
    background: #087e83;
}
.user-name { color: #fff !important; font-weight: 700; }
.user-role { margin-top: 4px; color: #a9c4cc !important; font-size: .75rem; }
.st-key-logout_button button { color: #f0c7c4 !important; border-color: rgba(240,199,196,.3) !important; background: rgba(186,74,67,.12) !important; }
.login-heading { margin: 4px auto 22px; text-align: center; }
.login-heading h2 { margin-bottom: 7px; color: #12263a !important; font-size: 1.65rem; }
.login-heading p { color: #63778a !important; font-size: .95rem; }
.login-footer { margin-top: 20px; color: #75889a; font-size: .78rem; text-align: center; }
[data-testid="stForm"] {
    padding: 25px 26px;
    border: 1px solid #e3eaf0;
    border-radius: 16px;
    background: #fff;
    box-shadow: 0 12px 30px rgba(21,43,63,.07);
}
@media (max-width: 760px) {
    .block-container { padding: 1.1rem 1rem 2rem !important; }
    .hero { padding: 23px 22px; border-radius: 17px; }
    .hero-title { font-size: 1.45rem; }
}
</style>
"""


def apply_style():
    """Apply the shared dashboard theme."""
    logo_path = ROOT / "Supply chain logo v2.png"
    logo_rule = ""
    if logo_path.exists():
        encoded_logo = base64.b64encode(logo_path.read_bytes()).decode("ascii")
        logo_rule = (
            '<style>[data-testid="stSidebarNav"]::before {'
            f'background-image: url("data:image/png;base64,{encoded_logo}");'
            "}</style>"
        )
    st.markdown(CSS + MODERN_CSS + logo_rule, unsafe_allow_html=True)


def page_header(title, subtitle=""):
    """Render a shared page title banner."""
    st.markdown(
        f'<div class="hero"><div class="hero-title">{title}</div>'
        f'<div class="hero-sub">{subtitle}</div></div>',
        unsafe_allow_html=True,
    )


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

@st.cache_resource
def get_mongo_db():
    """Connexion MongoDB partagée par les pages."""
    from pymongo import MongoClient
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=4000)
    return client[os.environ.get("MONGO_DB", "supply_chain")]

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
