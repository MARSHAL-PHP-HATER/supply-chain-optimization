#!/usr/bin/env python3
"""Génération des données synthétiques du réseau logistique (Maroc).

Reproductible : seed fixe. Écrit des fichiers JSON dans data/raw/.
Usage : python data/generate_data.py [--seed 42]

Volumes produits (cible du cahier des charges : 1000 docs, 500 noeuds, 1500 relations) :
  MongoDB : customers 300, suppliers 40, products 150, sites 25, routes ~150,
            inventory 900, orders 1000  (~2 500 documents)
  Neo4j   : 40 Supplier + 15 Warehouse + 10 Platform + 300 Customer + 150 Product = 515 noeuds
"""
import argparse
import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

BASE_DATE = datetime(2026, 12, 1)  # date de référence fixe (reproductibilité)
K_NEAREST = 4                       # voisins reliés par site (densité du réseau)

# (nom, latitude, longitude, région)
WAREHOUSES = [
    ("Casablanca", 33.57, -7.59, "Casablanca-Settat"),
    ("Tanger", 35.76, -5.80, "Tanger-Tétouan-Al Hoceïma"),
    ("Rabat", 34.02, -6.84, "Rabat-Salé-Kénitra"),
    ("Fès", 34.03, -5.00, "Fès-Meknès"),
    ("Marrakech", 31.63, -8.01, "Marrakech-Safi"),
    ("Agadir", 30.43, -9.60, "Souss-Massa"),
    ("Oujda", 34.68, -1.91, "Oriental"),
    ("Kénitra", 34.26, -6.58, "Rabat-Salé-Kénitra"),
    ("Meknès", 33.89, -5.55, "Fès-Meknès"),
    ("Tétouan", 35.58, -5.37, "Tanger-Tétouan-Al Hoceïma"),
    ("El Jadida", 33.26, -8.51, "Casablanca-Settat"),
    ("Safi", 32.30, -9.24, "Marrakech-Safi"),
    ("Béni Mellal", 32.34, -6.36, "Béni Mellal-Khénifra"),
    ("Nador", 35.17, -2.93, "Oriental"),
    ("Laâyoune", 27.15, -13.20, "Laâyoune-Sakia El Hamra"),
]
PLATFORMS = [
    ("Tanger Med", 35.89, -5.50, "Tanger-Tétouan-Al Hoceïma"),
    ("Nouaceur", 33.37, -7.59, "Casablanca-Settat"),
    ("Mohammedia", 33.69, -7.38, "Casablanca-Settat"),
    ("Settat", 33.00, -7.62, "Casablanca-Settat"),
    ("Benguerir", 32.24, -7.95, "Marrakech-Safi"),
    ("Taza", 34.21, -4.01, "Fès-Meknès"),
    ("Guercif", 34.23, -3.36, "Oriental"),
    ("Tiznit", 29.70, -9.73, "Souss-Massa"),
    ("Dakhla", 23.68, -15.96, "Dakhla-Oued Ed-Dahab"),
    ("Berkane", 34.92, -2.32, "Oriental"),
]
EXTRA_CITIES = [  # villes supplémentaires pour localiser les clients
    ("Essaouira", 31.51, -9.77, "Marrakech-Safi"),
    ("Khouribga", 32.89, -6.91, "Béni Mellal-Khénifra"),
    ("Ouarzazate", 30.92, -6.89, "Drâa-Tafilalet"),
    ("Errachidia", 31.93, -4.42, "Drâa-Tafilalet"),
    ("Larache", 35.19, -6.15, "Tanger-Tétouan-Al Hoceïma"),
    ("Al Hoceïma", 35.25, -3.94, "Tanger-Tétouan-Al Hoceïma"),
    ("Guelmim", 28.99, -10.06, "Guelmim-Oued Noun"),
]
COUNTRIES = ["Maroc", "Maroc", "Maroc", "Espagne", "France", "Chine", "Turquie", "Portugal"]
CERTIFICATIONS = ["ISO 9001", "ISO 14001", "ISO 45001", "HACCP", "GDP", "IATF 16949"]
CATEGORIES = {
    "Alimentaire": (5, 60), "Électronique": (30, 900), "Textile": (8, 120),
    "Pharmacie": (10, 250), "Bâtiment": (15, 400), "Automobile": (20, 700),
}
STATUSES = ["delivered"] * 70 + ["shipped"] * 10 + ["processing"] * 10 + ["cancelled"] * 5 + ["delayed"] * 5
SEGMENTS = ["retail", "wholesale", "industry"]


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_sites():
    sites = []
    for i, (name, lat, lon, region) in enumerate(WAREHOUSES, 1):
        sites.append({"site_id": f"WH-{i:02d}", "type": "warehouse", "name": f"Entrepôt {name}",
                      "city": name, "region": region, "lat": lat, "lon": lon})
    for i, (name, lat, lon, region) in enumerate(PLATFORMS, 1):
        sites.append({"site_id": f"PF-{i:02d}", "type": "platform", "name": f"Plateforme {name}",
                      "city": name, "region": region, "lat": lat, "lon": lon})
    return sites


def build_routes(sites, rng):
    """Graphe k-plus-proches-voisins, symétrisé, puis rendu connexe."""
    n = len(sites)
    d = [[haversine(sites[i]["lat"], sites[i]["lon"], sites[j]["lat"], sites[j]["lon"])
          for j in range(n)] for i in range(n)]
    pairs = set()
    for i in range(n):
        for j in sorted((j for j in range(n) if j != i), key=lambda j: d[i][j])[:K_NEAREST]:
            pairs.add(tuple(sorted((i, j))))

    def components():
        adj = {i: set() for i in range(n)}
        for a, b in pairs:
            adj[a].add(b)
            adj[b].add(a)
        seen, comps = set(), []
        for s in range(n):
            if s in seen:
                continue
            stack, comp = [s], set()
            while stack:
                u = stack.pop()
                if u in comp:
                    continue
                comp.add(u)
                stack.extend(adj[u] - comp)
            seen |= comp
            comps.append(comp)
        return comps

    comps = components()
    while len(comps) > 1:  # relie les composantes par la paire la plus proche
        a_set, rest = comps[0], set().union(*comps[1:])
        i, j = min(((i, j) for i in a_set for j in rest), key=lambda p: d[p[0]][p[1]])
        pairs.add(tuple(sorted((i, j))))
        comps = components()

    routes, k = [], 1
    for i, j in sorted(pairs):
        dist = d[i][j] * 1.3  # facteur de détour routier
        mode = "rail" if dist > 100 and rng.random() < 0.25 else "road"
        rate, fixed, speed, handling = (0.7, 150, 50, 6) if mode == "rail" else (1.2, 200, 60, 2)
        cost = round(fixed + rate * dist * rng.uniform(0.9, 1.15), 2)
        delay = round(dist / speed + handling + rng.uniform(0, 1.5), 1)
        for a, b in ((i, j), (j, i)):
            routes.append({
                "route_id": f"RT-{k:04d}", "from_site": sites[a]["site_id"], "to_site": sites[b]["site_id"],
                "mode": mode, "distance_km": round(dist, 1), "cost_mad": cost, "delay_h": delay,
                "capacity_tons": rng.choice([10, 20, 40, 80]), "active": True,
            })
            k += 1
    return routes


def main(seed):
    rng = random.Random(seed)
    fake = Faker("fr_FR")
    Faker.seed(seed)
    out = Path(__file__).parent / "raw"
    out.mkdir(exist_ok=True)

    sites = build_sites()
    warehouses = [s for s in sites if s["type"] == "warehouse"]
    for s in sites:
        s["capacity_m3"] = rng.randint(5000, 40000) if s["type"] == "warehouse" else rng.randint(2000, 15000)
        s["location"] = {"type": "Point", "coordinates": [s["lon"], s["lat"]]}
    routes = build_routes(sites, rng)

    # --- Fournisseurs (contacts et certifications imbriqués) ---
    suppliers = []
    for i in range(1, 41):
        country = rng.choice(COUNTRIES)
        suppliers.append({
            "supplier_id": f"SUP-{i:03d}", "name": fake.company(), "country": country,
            "category": rng.choice(list(CATEGORIES)), "rating": round(rng.uniform(2.5, 5.0), 1),
            "lead_time_days": rng.randint(2, 12) if country == "Maroc" else rng.randint(7, 35),
            "contacts": [{"name": fake.name(), "role": rng.choice(["Commercial", "Logistique", "Qualité"]),
                          "email": fake.company_email(), "phone": fake.phone_number()}
                         for _ in range(rng.randint(1, 3))],
            "certifications": rng.sample(CERTIFICATIONS, rng.randint(0, 3)),
            "warehouse_ids": [w["site_id"] for w in rng.sample(warehouses, rng.randint(2, 4))],
        })
    by_cat = {}
    for s in suppliers:
        by_cat.setdefault(s["category"], []).append(s["supplier_id"])

    # --- Produits ---
    products = []
    for i in range(1, 151):
        cat = rng.choice([c for c in CATEGORIES if c in by_cat])
        lo, hi = CATEGORIES[cat]
        products.append({
            "sku": f"SKU-{i:04d}", "name": f"{cat} {fake.word().capitalize()} {i}", "category": cat,
            "unit_price": round(rng.uniform(lo, hi), 2), "weight_kg": round(rng.uniform(0.1, 30), 2),
            "supplier_id": rng.choice(by_cat[cat]),
        })
    price = {p["sku"]: p for p in products}

    # --- Stocks : 60 produits par entrepôt ---
    inventory, stocked = [], {}
    for w in warehouses:
        skus = rng.sample(products, 60)
        stocked[w["site_id"]] = [p["sku"] for p in skus]
        for p in skus:
            inventory.append({
                "warehouse_id": w["site_id"], "sku": p["sku"], "quantity": rng.randint(0, 800),
                "reorder_level": rng.randint(20, 150), "unit_cost": round(p["unit_price"] * 0.7, 2),
                "last_restock": iso(BASE_DATE - timedelta(days=rng.randint(1, 120))),
            })

    # --- Clients (rattachés à l'entrepôt le plus proche) ---
    cities = [(c[0], c[1], c[2], c[3]) for c in WAREHOUSES + PLATFORMS + EXTRA_CITIES]
    customers = []
    for i in range(1, 301):
        city, lat, lon, region = rng.choice(cities)
        lat, lon = lat + rng.uniform(-0.1, 0.1), lon + rng.uniform(-0.1, 0.1)
        nearest = min(warehouses, key=lambda w: haversine(lat, lon, w["lat"], w["lon"]))
        customers.append({
            "customer_id": f"CUS-{i:04d}", "name": fake.company(), "segment": rng.choice(SEGMENTS),
            "email": fake.company_email(), "city": city, "region": region,
            "location": {"type": "Point", "coordinates": [round(lon, 4), round(lat, 4)]},
            "credit_limit": rng.choice([5000, 20000, 50000, 100000]),
            "warehouse_id": nearest["site_id"],
            "created_at": iso(BASE_DATE - timedelta(days=rng.randint(30, 1500))),
        })

    # --- Commandes (lignes imbriquées, références client/entrepôt) ---
    orders = []
    for i in range(1, 1001):
        c = rng.choice(customers)
        wh = c["warehouse_id"]
        odate = BASE_DATE - timedelta(days=rng.randint(0, 364), hours=rng.randint(0, 23))
        lines = []
        for sku in rng.sample(stocked[wh], rng.randint(1, 5)):
            qty = rng.randint(1, 20)
            lines.append({"sku": sku, "name": price[sku]["name"], "qty": qty,
                          "unit_price": price[sku]["unit_price"]})
        status = rng.choice(STATUSES)
        promised = odate + timedelta(days=rng.randint(2, 7))
        shipping = {"mode": rng.choice(["road", "rail"]), "promised_date": iso(promised)}
        if status == "delivered":
            shipping["delivered_date"] = iso(promised + timedelta(days=rng.randint(-1, 3)))
        orders.append({
            "order_id": f"ORD-{i:05d}", "customer_id": c["customer_id"], "warehouse_id": wh,
            "order_date": iso(odate), "status": status, "lines": lines,
            "total_amount": round(sum(l["qty"] * l["unit_price"] for l in lines), 2),
            "shipping": shipping,
        })

    datasets = {"customers": customers, "suppliers": suppliers, "products": products,
                "sites": sites, "routes": routes, "inventory": inventory, "orders": orders}
    for name, docs in datasets.items():
        (out / f"{name}.json").write_text(json.dumps(docs, ensure_ascii=False, indent=1), encoding="utf-8")

    total = sum(len(v) for v in datasets.values())
    print(f"Données écrites dans {out}")
    for name, docs in datasets.items():
        print(f"  {name:<10} {len(docs):>5}")
    print(f"  TOTAL documents MongoDB : {total}")
    nodes = len(suppliers) + len(sites) + len(customers) + len(products)
    pairs = {(o["customer_id"], l["sku"]) for o in orders for l in o["lines"]}
    rels = (sum(len(s["warehouse_ids"]) for s in suppliers) + len(routes)
            + len(inventory) + len(customers) + len(pairs))
    print(f"  Neo4j attendu : {nodes} noeuds, ~{rels} relations")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    main(ap.parse_args().seed)
