"""Page Vue d'ensemble : commandes, livraisons et stocks (agrégations MongoDB)."""
import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import utils  # noqa: E402

utils.page_header("📊 Vue d'ensemble", "Commandes, livraisons et stocks : agrégations MongoDB")

STATUS_LABELS = {"delivered": "Livrée", "shipped": "Expédiée", "processing": "En préparation",
                 "delayed": "En retard", "cancelled": "Annulée"}
STATUS_COLORS = {"Livrée": "#2ca02c", "Expédiée": "#1f77b4", "En préparation": "#8c9aa9",
                 "En retard": "#ff7f0e", "Annulée": "#d62728"}
BUCKETS = {0: "0 – 2 000", 2000: "2 000 – 5 000", 5000: "5 000 – 10 000",
           10000: "10 000 – 50 000", "50000+": "50 000 et plus"}


@st.cache_resource
def get_db():
    from pymongo import MongoClient
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=4000)
    return client[os.environ.get("MONGO_DB", "supply_chain")]


try:
    get_db().command("ping")
except Exception as e:  # noqa: BLE001
    st.error(f"MongoDB inaccessible : {e}")
    st.stop()


@st.cache_data(ttl=300)
def warehouse_names():
    docs = get_db().sites.find({"type": "warehouse"}, {"_id": 0, "site_id": 1, "name": 1})
    return {d["site_id"]: d["name"] for d in sorted(docs, key=lambda d: d["site_id"])}


@st.cache_data(ttl=120, show_spinner="Agrégation MongoDB…")
def run(collection, pipeline_json):
    return list(get_db()[collection].aggregate(json.loads(pipeline_json)))


def agg(collection, pipeline):
    return run(collection, json.dumps(pipeline))


def show_query(pipeline, collection):
    with st.expander("Voir la requête MongoDB utilisée"):
        st.code(f"db.{collection}.aggregate(" + json.dumps(pipeline, ensure_ascii=False, indent=2) + ")",
                language="javascript")


def money(x):
    return f"{x:,.0f}".replace(",", " ")


names = warehouse_names()
choice = st.selectbox("Entrepôt", ["ALL"] + list(names),
                      format_func=lambda k: "Tous les entrepôts" if k == "ALL" else f"{k} · {names[k]}")
base = {} if choice == "ALL" else {"warehouse_id": choice}

# ------------------------------------------------------------------ Pipelines
P_KPIS = [
    {"$match": base},
    {"$group": {"_id": None, "commandes": {"$sum": 1},
                "ca": {"$sum": {"$cond": [{"$ne": ["$status", "cancelled"]}, "$total_amount", 0]}},
                "annulees": {"$sum": {"$cond": [{"$eq": ["$status", "cancelled"]}, 1, 0]}},
                "en_retard": {"$sum": {"$cond": [{"$eq": ["$status", "delayed"]}, 1, 0]}}}},
]
P_MONTHLY = [
    {"$match": {**base, "status": {"$ne": "cancelled"}}},
    {"$group": {"_id": {"wh": "$warehouse_id",
                        "month": {"$dateToString": {"format": "%Y-%m", "date": "$order_date"}}},
                "ca": {"$sum": "$total_amount"}, "nb": {"$sum": 1}}},
    {"$sort": {"_id.wh": 1, "_id.month": 1}},
]
P_FACET = [
    {"$match": base},
    {"$facet": {
        "par_statut": [{"$group": {"_id": "$status", "n": {"$sum": 1}}}],
        "tranches_montant": [{"$bucket": {"groupBy": "$total_amount",
                                          "boundaries": [0, 2000, 5000, 10000, 50000],
                                          "default": "50000+", "output": {"n": {"$sum": 1}}}}],
        "top_clients": [{"$group": {"_id": "$customer_id", "ca": {"$sum": "$total_amount"}}},
                        {"$sort": {"ca": -1}}, {"$limit": 5}],
    }},
]
P_LATE = [
    {"$match": {**base, "status": "delivered"}},
    {"$addFields": {"late": {"$gt": ["$shipping.delivered_date", "$shipping.promised_date"]}}},
    {"$group": {"_id": "$warehouse_id", "livrees": {"$sum": 1},
                "en_retard": {"$sum": {"$cond": ["$late", 1, 0]}}}},
    {"$project": {"livrees": 1, "en_retard": 1,
                  "taux_retard": {"$round": [{"$multiply": [{"$divide": ["$en_retard", "$livrees"]}, 100]}, 1]}}},
    {"$sort": {"taux_retard": -1}},
]
P_PRODUCTS = [
    {"$match": base},
    {"$unwind": "$lines"},
    {"$group": {"_id": "$lines.sku", "qty": {"$sum": "$lines.qty"},
                "ca": {"$sum": {"$multiply": ["$lines.qty", "$lines.unit_price"]}}}},
    {"$sort": {"ca": -1}}, {"$limit": 10},
    {"$lookup": {"from": "products", "localField": "_id", "foreignField": "sku", "as": "p"}},
    {"$unwind": "$p"},
    {"$lookup": {"from": "suppliers", "localField": "p.supplier_id",
                 "foreignField": "supplier_id", "as": "s"}},
    {"$unwind": "$s"},
    {"$project": {"_id": 0, "sku": "$_id", "name": "$p.name", "fournisseur": "$s.name", "qty": 1, "ca": 1}},
]
P_STOCK = [
    {"$match": base},
    {"$group": {"_id": "$warehouse_id", "references": {"$sum": 1},
                "sous_seuil": {"$sum": {"$cond": [{"$lt": ["$quantity", "$reorder_level"]}, 1, 0]}},
                "unites_manquantes": {"$sum": {"$cond": [{"$lt": ["$quantity", "$reorder_level"]},
                                                         {"$subtract": ["$reorder_level", "$quantity"]}, 0]}}}},
    {"$sort": {"sous_seuil": -1}},
]

# ------------------------------------------------------------------ Indicateurs
k = (agg("orders", P_KPIS) or [{}])[0]
commandes, ca = k.get("commandes", 0), k.get("ca", 0)
annulees, en_retard = k.get("annulees", 0), k.get("en_retard", 0)
valides = commandes - annulees
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Commandes", money(commandes))
c2.metric("Chiffre d'affaires (MAD)", money(ca), help="Hors commandes annulées")
c3.metric("Panier moyen (MAD)", money(ca / valides) if valides else "—")
c4.metric("Commandes annulées", f"{annulees / commandes:.1%}" if commandes else "—")
c5.metric("Commandes en retard", money(en_retard))

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["💰 Chiffre d'affaires", "📋 Statuts et montants", "🚚 Retards de livraison", "🏆 Top produits", "📦 Stocks"])

with tab1:
    rows = agg("orders", P_MONTHLY)
    if not rows:
        st.info("Aucune commande pour ce filtre.")
    else:
        df = pd.DataFrame([{"entrepot": names.get(r["_id"]["wh"], r["_id"]["wh"]),
                            "mois": r["_id"]["month"], "ca": r["ca"], "commandes": r["nb"]} for r in rows])
        monthly = df.groupby("mois", as_index=False)["ca"].sum()
        fig = px.bar(monthly, x="mois", y="ca", template="plotly_white", height=360,
                     labels={"mois": "", "ca": "Chiffre d'affaires (MAD)"},
                     color_discrete_sequence=["#1F6FB2"])
        st.plotly_chart(fig, use_container_width=True)
        if choice == "ALL":
            pivot = df.pivot_table(index="entrepot", columns="mois", values="ca", aggfunc="sum").fillna(0)
            fig2 = px.imshow(pivot, aspect="auto", color_continuous_scale="Blues", height=480,
                             labels={"color": "MAD", "x": "", "y": ""}, template="plotly_white")
            st.markdown("**Chiffre d'affaires par entrepôt et par mois**")
            st.plotly_chart(fig2)
    show_query(P_MONTHLY, "orders")

with tab2:
    res = agg("orders", P_FACET)
    f = res[0] if res else {"par_statut": [], "tranches_montant": [], "top_clients": []}
    left, right = st.columns(2)
    with left:
        st.markdown("**Répartition par statut**")
        dfs = pd.DataFrame([{"statut": STATUS_LABELS.get(r["_id"], r["_id"]), "commandes": r["n"]}
                            for r in f["par_statut"]])
        if not dfs.empty:
            fig = px.pie(dfs, names="statut", values="commandes", hole=0.5, height=340,
                         color="statut", color_discrete_map=STATUS_COLORS)
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.markdown("**Répartition par montant de commande (MAD)**")
        dfb = pd.DataFrame([{"tranche": BUCKETS.get(r["_id"], str(r["_id"])), "commandes": r["n"]}
                            for r in f["tranches_montant"]])
        if not dfb.empty:
            fig = px.bar(dfb, x="tranche", y="commandes", template="plotly_white", height=340,
                         labels={"tranche": "", "commandes": "Commandes"},
                         color_discrete_sequence=["#1F6FB2"])
            st.plotly_chart(fig, use_container_width=True)
    st.markdown("**5 meilleurs clients (chiffre d'affaires)**")
    ids = [r["_id"] for r in f["top_clients"]]
    info = {d["customer_id"]: d for d in get_db().customers.find(
        {"customer_id": {"$in": ids}}, {"_id": 0, "customer_id": 1, "name": 1, "city": 1})}
    dft = pd.DataFrame([{"client": r["_id"], "nom": info.get(r["_id"], {}).get("name", ""),
                         "ville": info.get(r["_id"], {}).get("city", ""), "CA (MAD)": round(r["ca"])}
                        for r in f["top_clients"]])
    st.dataframe(dft, hide_index=True)
    show_query(P_FACET, "orders")

with tab3:
    rows = agg("orders", P_LATE)
    if not rows:
        st.info("Aucune livraison pour ce filtre.")
    else:
        dfl = pd.DataFrame([{"entrepot": names.get(r["_id"], r["_id"]), "livrees": r["livrees"],
                             "en_retard": r["en_retard"], "taux": r["taux_retard"]} for r in rows])
        total_l, total_r = dfl["livrees"].sum(), dfl["en_retard"].sum()
        m1, m2 = st.columns(2)
        m1.metric("Livraisons effectuées", money(total_l))
        m2.metric("Livrées après la date promise", f"{total_r / total_l:.1%}",
                  help="Date de livraison postérieure à la date promise")
        if len(dfl) > 1:
            fig = px.bar(dfl.sort_values("taux"), x="taux", y="entrepot", orientation="h", height=520,
                         template="plotly_white", color="taux", color_continuous_scale="OrRd",
                         labels={"taux": "Taux de retard (%)", "entrepot": ""})
            st.plotly_chart(fig, use_container_width=True)
        st.dataframe(dfl.rename(columns={"taux": "taux de retard (%)"}), hide_index=True)
    show_query(P_LATE, "orders")

with tab4:
    rows = agg("orders", P_PRODUCTS)
    if not rows:
        st.info("Aucun produit pour ce filtre.")
    else:
        dfp = pd.DataFrame(rows)
        fig = px.bar(dfp.sort_values("ca"), x="ca", y="name", orientation="h", height=420,
                     template="plotly_white", color_discrete_sequence=["#1F6FB2"],
                     hover_data=["fournisseur", "qty"], labels={"ca": "Chiffre d'affaires (MAD)", "name": ""})
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(dfp[["sku", "name", "fournisseur", "qty", "ca"]].round({"ca": 0}), hide_index=True)
    show_query(P_PRODUCTS, "orders")

with tab5:
    rows = agg("inventory", P_STOCK)
    if not rows:
        st.info("Aucun stock pour ce filtre.")
    else:
        dfi = pd.DataFrame([{"entrepot": names.get(r["_id"], r["_id"]), "références": r["references"],
                             "sous le seuil": r["sous_seuil"], "unités manquantes": r["unites_manquantes"],
                             "part sous le seuil": r["sous_seuil"] / r["references"]} for r in rows])
        s1, s2 = st.columns(2)
        s1.metric("Références sous le seuil de réapprovisionnement", money(dfi["sous le seuil"].sum()))
        s2.metric("Unités à recommander (minimum)", money(dfi["unités manquantes"].sum()))
        if len(dfi) > 1:
            fig = px.bar(dfi.sort_values("sous le seuil"), x="sous le seuil", y="entrepot", orientation="h",
                         height=520, template="plotly_white", color_discrete_sequence=["#ff7f0e"],
                         labels={"sous le seuil": "Références sous le seuil", "entrepot": ""})
            st.plotly_chart(fig, use_container_width=True)
        st.dataframe(dfi.style.format({"part sous le seuil": "{:.0%}"}), hide_index=True)
    show_query(P_STOCK, "inventory")