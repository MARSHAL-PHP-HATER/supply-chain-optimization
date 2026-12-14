#!/usr/bin/env python3
"""Algorithmes de graphes sur le réseau logistique (données lues dans Neo4j).

Algorithme 1 : plus courts chemins pondérés (Dijkstra) + alternatives (Yen)
Algorithme 2 : centralité (betweenness vs degré) + points d'articulation
Usage : python src/algorithms.py
"""
import os
from itertools import islice

import networkx as nx
import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


def get_driver():
    return GraphDatabase.driver(os.environ["NEO4J_URI"],
                                auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]))


def load_graph():
    """Charge le réseau ROUTE_TO de Neo4j dans un graphe orienté NetworkX."""
    G = nx.DiGraph()
    driver = get_driver()
    with driver.session() as s:
        for r in s.run("MATCH (n) WHERE n:Warehouse OR n:Platform "
                       "RETURN n.site_id AS id, n.name AS name, labels(n)[0] AS type"):
            G.add_node(r["id"], name=r["name"], type=r["type"])
        for r in s.run("MATCH (a)-[r:ROUTE_TO]->(b) RETURN a.site_id AS a, b.site_id AS b, "
                       "r.cost AS cost, r.delay_h AS delay, r.distance_km AS dist, r.mode AS mode"):
            G.add_edge(r["a"], r["b"], cost=r["cost"], delay=r["delay"],
                       dist=r["dist"], mode=r["mode"])
    driver.close()
    return G


# ---------------------------------------------------------------- Algorithme 1
def metrics(G, path):
    """Coût (MAD), délai (h) et distance (km) cumulés le long d'un chemin."""
    edges = list(zip(path, path[1:]))
    return {"sauts": len(edges),
            "cout": round(sum(G[u][v]["cost"] for u, v in edges), 1),
            "delai": round(sum(G[u][v]["delay"] for u, v in edges), 1),
            "km": round(sum(G[u][v]["dist"] for u, v in edges), 1)}


def label(G, path):
    return " > ".join(G.nodes[n]["name"].replace("Entrepôt ", "").replace("Plateforme ", "P.")
                      for n in path)


def shortest(G, src, dst, weight):
    """Dijkstra : weight = 'cost', 'delay' ou None (nombre de sauts)."""
    return nx.dijkstra_path(G, src, dst, weight=weight) if weight else nx.shortest_path(G, src, dst)


def multicriteria(G, src, dst, alpha):
    """Somme pondérée normalisée : alpha * coût + (1 - alpha) * délai (alpha entre 0 et 1)."""
    cmax = max(d["cost"] for _, _, d in G.edges(data=True))
    dmax = max(d["delay"] for _, _, d in G.edges(data=True))
    return nx.dijkstra_path(G, src, dst, weight=lambda u, v, d:
                            alpha * d["cost"] / cmax + (1 - alpha) * d["delay"] / dmax)


def pareto_paths(G, src, dst, steps=11):
    """Chemins distincts obtenus en faisant varier alpha de 0 (délai) à 1 (coût)."""
    seen = {}
    for i in range(steps):
        alpha = i / (steps - 1)
        p = tuple(multicriteria(G, src, dst, alpha))
        seen.setdefault(p, alpha)
    rows = [{"alpha": a, "itineraire": label(G, p), **metrics(G, list(p))} for p, a in seen.items()]
    return pd.DataFrame(rows).sort_values("cout").reset_index(drop=True)


def alternatives(G, src, dst, k=3, weight="cost"):
    """k plus courts chemins sans boucle (algorithme de Yen)."""
    return list(islice(nx.shortest_simple_paths(G, src, dst, weight=weight), k))


# ---------------------------------------------------------------- Algorithme 2
def centralities(G):
    """Betweenness (pondérée par le délai) comparée au degré."""
    bc = nx.betweenness_centrality(G, weight="delay", normalized=True)
    df = pd.DataFrame({
        "site": list(G.nodes),
        "nom": [G.nodes[n]["name"] for n in G.nodes],
        "type": [G.nodes[n]["type"] for n in G.nodes],
        "degre": [G.out_degree(n) for n in G.nodes],
    })
    df["betweenness"] = df["site"].map(bc).round(4)
    df["rang_degre"] = df["degre"].rank(ascending=False, method="min").astype(int)
    df["rang_betw"] = df["betweenness"].rank(ascending=False, method="min").astype(int)
    return df.sort_values("betweenness", ascending=False).reset_index(drop=True)


def articulation(G):
    """Sites dont la suppression coupe le réseau en plusieurs morceaux."""
    U = G.to_undirected()
    return [G.nodes[n]["name"] for n in nx.articulation_points(U)]


# ---------------------------------------------------------------- Démonstration
def main():
    G = load_graph()
    print(f"Graphe : {G.number_of_nodes()} sites, {G.number_of_edges()} routes\n")
    src, dst = "WH-01", "WH-06"  # Casablanca -> Agadir
    print(f"=== Algorithme 1 : itinéraires {G.nodes[src]['name']} -> {G.nodes[dst]['name']} ===")
    for crit in ("cost", "delay", None):
        p = shortest(G, src, dst, crit)
        print(f"Minimiser {crit or 'sauts':<6}: {label(G, p)}  {metrics(G, p)}")
    print("\nCompromis coût / délai (somme pondérée) :")
    print(pareto_paths(G, src, dst).to_string(index=False))
    print("\n3 meilleures alternatives (Yen, coût) :")
    for p in alternatives(G, src, dst, 3):
        print(" ", label(G, p), metrics(G, p))

    print("\n=== Algorithme 2 : centralité ===")
    df = centralities(G)
    print(df.head(10).to_string(index=False))
    print("\nCorrélation de rang degré / betweenness :",
          round(df["rang_degre"].corr(df["rang_betw"]), 2))
    print("Points d'articulation :", articulation(G) or "aucun")


if __name__ == "__main__":
    main()