"""Page Itinéraires : plus court chemin multicritère et alternatives."""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import utils  # noqa: E402
from algorithms import alternatives, label, metrics, multicriteria, pareto_paths, shortest


utils.page_header("🚚 Itinéraires multicritères",
                  "Meilleur trajet entre deux sites selon le coût et le délai")

G = utils.get_graph()
names = {n: d["name"] for n, d in G.nodes(data=True)}
ids = sorted(G.nodes, key=lambda n: names[n])

c1, c2 = st.columns(2)
src = c1.selectbox("Départ", ids, index=ids.index("WH-01"), format_func=names.get)
dst = c2.selectbox("Arrivée", ids, index=ids.index("WH-06"), format_func=names.get)
alpha = st.slider("Priorité : 0 = le plus rapide, 1 = le moins cher", 0.0, 1.0, 0.5, 0.1)
k = st.slider("Nombre d'itinéraires alternatifs", 1, 5, 3)

if src == dst:
    st.warning("Choisissez deux sites différents.")
    st.stop()

path = multicriteria(G, src, dst, alpha)
m = metrics(G, path)
cheapest = metrics(G, shortest(G, src, dst, "cost"))
fastest = metrics(G, shortest(G, src, dst, "delay"))

with st.container(border=True):
    st.subheader("🚚 Itinéraire retenu")
    st.write(label(G, path))

    a, b, c, d = st.columns(4)

    a.metric("Coût (MAD)", m["cout"])
    b.metric("Délai (h)", m["delai"])
    c.metric("Distance (km)", m["km"])
    d.metric("Étapes", m["sauts"])
a, b, c, d = st.columns(4)
a.metric("Coût (MAD)", m["cout"], f"{m['cout'] - cheapest['cout']:+.1f} vs le moins cher",
         delta_color="inverse")
b.metric("Délai (h)", m["delai"], f"{m['delai'] - fastest['delai']:+.1f} vs le plus rapide",
         delta_color="inverse")
c.metric("Distance (km)", m["km"])
d.metric("Étapes", m["sauts"])

alts = alternatives(G, src, dst, k, weight=utils.weight_fn(G, alpha))
rows = [{"rang": i + 1, "itinéraire": label(G, p), **metrics(G, p)} for i, p in enumerate(alts)]
styles = ["#d62728", "#2ca02c", "#9467bd", "#8c564b", "#17becf"]
highlights = [{"path": p, "name": f"Option {i + 1}", "color": styles[i % 5],
               "width": 5 if i == 0 else 3, "dash": "solid" if i == 0 else "dash"}
              for i, p in enumerate(alts)]
st.plotly_chart(utils.network_map(G, highlights))

st.subheader("Alternatives (algorithme de Yen)")
st.dataframe(
    pd.DataFrame(rows),
    hide_index=True,
    use_container_width=True
)

with st.expander("Compromis coût / délai (toutes priorités)"):
    st.dataframe(pareto_paths(G, src, dst), hide_index=True)
    st.caption("Chaque ligne est un itinéraire optimal pour une pondération donnée. "
               "Plus le coût baisse, plus le délai augmente.")