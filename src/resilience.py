#!/usr/bin/env python3
"""Simulation de rupture : que se passe-t-il si un ou plusieurs sites tombent ?

Pour chaque scénario : on retire des sites du graphe, on recalcule les plus courts chemins
entre entrepôts (coût et délai), et on compte les clients touchés.
Usage : python src/resilience.py
"""
from itertools import combinations
import networkx as nx
import pandas as pd

from algorithms import centralities, get_driver, load_graph


def load_clients():
    """Nombre de clients servis par entrepôt (relation SERVES dans Neo4j)."""
    driver = get_driver()
    with driver.session() as s:
        rows = s.run("MATCH (w:Warehouse)-[:SERVES]->(c:Customer) "
                     "RETURN w.site_id AS w, count(c) AS n")
        clients = {r["w"]: r["n"] for r in rows}
    driver.close()
    return clients


def pair_table(G, whs):
    """Coût minimal, délai minimal et chemin de moindre coût entre chaque paire d'entrepôts."""
    res = {}
    for a in whs:
        costs, paths = nx.single_source_dijkstra(G, a, weight="cost")
        delays, _ = nx.single_source_dijkstra(G, a, weight="delay")
        for b in whs:
            if a != b and b in costs:
                res[(a, b)] = {"cost": costs[b], "delay": delays[b], "path": paths[b]}
    return res


def evaluate(G, removed, clients, base=None):
    """Mesure l'impact de la suppression des sites 'removed' (liste d'identifiants)."""
    whs = [n for n, d in G.nodes(data=True) if d["type"] == "Warehouse"]
    base = base or pair_table(G, whs)
    H = G.copy()
    H.remove_nodes_from(removed)
    rem = [w for w in whs if w not in removed]
    after = pair_table(H, rem)
    pairs = [p for p in base if p[0] in rem and p[1] in rem]

    lost = [p for p in pairs if p not in after]

    def hausse(key):
        inc = [after[p][key] / base[p][key] - 1 for p in pairs
               if p in after and after[p][key] > base[p][key] + 1e-9]
        return len(inc), (round(100 * sum(inc) / len(inc), 1) if inc else 0.0)

    n_cout, h_cout = hausse("cost")
    n_delai, h_delai = hausse("delay")

    main = max(nx.strongly_connected_components(H), key=len)
    stranded = [w for w in rem if w not in main]
    return {
        "sites_retires": ", ".join(removed),
        "paires_perdues": len(lost),
        "paires_surcout": n_cout, "hausse_cout_pct": h_cout,
        "paires_retard": n_delai, "hausse_delai_pct": h_delai,
        "clients_orphelins": sum(clients.get(w, 0) for w in removed),
        "clients_deconnectes": sum(clients.get(w, 0) for w in stranded),
    }


def rank_single_failures(G, clients):
    """Teste la perte de chaque site, un par un, et classe par impact."""
    whs = [n for n, d in G.nodes(data=True) if d["type"] == "Warehouse"]
    base = pair_table(G, whs)
    rows = []
    for n in G.nodes:
        r = evaluate(G, [n], clients, base)
        r["nom"] = G.nodes[n]["name"]
        rows.append(r)
    df = pd.DataFrame(rows)
    return df.sort_values(["paires_perdues", "paires_surcout", "hausse_delai_pct"],
                          ascending=False).reset_index(drop=True)

def minimum_cuts(G, clients):
    """Tous les plus petits ensembles de sites dont la perte coupe le réseau, du plus grave au moins grave."""
    U = G.to_undirected()
    k = nx.node_connectivity(U)
    whs = [n for n, d in G.nodes(data=True) if d["type"] == "Warehouse"]
    base = pair_table(G, whs)
    rows = []
    for cut in combinations(sorted(U.nodes), k):
        if not nx.is_connected(U.subgraph(set(U) - set(cut))):
            r = evaluate(G, list(cut), clients, base)
            r["noms"] = " + ".join(G.nodes[n]["name"] for n in cut)
            rows.append(r)
    df = pd.DataFrame(rows)
    return k, df.sort_values(["paires_perdues", "clients_deconnectes"],
                             ascending=False).reset_index(drop=True)
def main():
    G = load_graph()
    clients = load_clients()
    print(f"Réseau : {G.number_of_nodes()} sites, {G.number_of_edges()} routes, "
          f"{sum(clients.values())} clients\n")

    print("=== 1. Perte d'un seul site (top 10 des plus pénalisants) ===")
    df = rank_single_failures(G, clients)
    cols = ["nom", "paires_perdues", "paires_surcout", "hausse_cout_pct",
            "paires_retard", "hausse_delai_pct", "clients_orphelins", "clients_deconnectes"]
    print(df[cols].head(10).to_string(index=False))

    print("\n=== 2. La betweenness prédit-elle l'impact ? ===")
    c = centralities(G).set_index("site")["rang_betw"]
    df["site"] = [s for s in df["sites_retires"]]
    df["rang_betw"] = df["site"].map(c)
    df["rang_impact"] = df["paires_surcout"].rank(ascending=False, method="min")
    print("Corrélation de rang betweenness / impact (paires en surcoût) :",
          round(df["rang_betw"].corr(df["rang_impact"]), 2))

    k, cuts = minimum_cuts(G, clients)
    print(f"\n=== 3. Plus petits ensembles de sites dont la perte coupe le réseau (connectivité = {k}) ===")
    print(cuts[["noms", "paires_perdues", "clients_orphelins", "clients_deconnectes"]].to_string(index=False))

    print("\n=== 4. Scénario régional : Casablanca + Settat + Mohammedia + Nouaceur ===")
    r = evaluate(G, ["WH-01", "PF-04", "PF-03", "PF-02"], clients)
    print(pd.Series(r).to_string())


if __name__ == "__main__":
    main()