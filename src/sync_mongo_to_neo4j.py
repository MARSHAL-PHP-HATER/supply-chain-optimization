#!/usr/bin/env python3
"""Synchronisation MongoDB -> Neo4j. Rejouable : MERGE partout, aucun doublon.
Usage : python src/sync_mongo_to_neo4j.py
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase
from pymongo import MongoClient

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
BATCH = 500


def run_batches(session, query, rows):
    for i in range(0, len(rows), BATCH):
        session.run(query, rows=rows[i:i + BATCH]).consume()
    print(f"  {len(rows):>5} lignes traitées")


def apply_constraints(session):
    text = (ROOT / "neo4j" / "constraints.cypher").read_text(encoding="utf-8")
    lines = [l for l in text.splitlines() if not l.strip().startswith("//")]
    for stmt in "\n".join(lines).split(";"):
        if stmt.strip():
            session.run(stmt).consume()


# ---------- Noeuds ----------
Q_SUPPLIER = """UNWIND $rows AS r
MERGE (s:Supplier {supplier_id: r.supplier_id})
SET s.name = r.name, s.country = r.country, s.rating = r.rating,
    s.lead_time_days = r.lead_time_days, s.category = r.category"""

Q_WAREHOUSE = """UNWIND $rows AS r
MERGE (w:Warehouse {site_id: r.site_id})
SET w.name = r.name, w.city = r.city, w.region = r.region,
    w.lat = r.lat, w.lon = r.lon, w.capacity_m3 = r.capacity_m3"""

Q_PLATFORM = """UNWIND $rows AS r
MERGE (p:Platform {site_id: r.site_id})
SET p.name = r.name, p.city = r.city, p.region = r.region,
    p.lat = r.lat, p.lon = r.lon, p.capacity_m3 = r.capacity_m3"""

Q_CUSTOMER = """UNWIND $rows AS r
MERGE (c:Customer {customer_id: r.customer_id})
SET c.name = r.name, c.segment = r.segment, c.city = r.city,
    c.region = r.region, c.credit_limit = r.credit_limit"""

Q_PRODUCT = """UNWIND $rows AS r
MERGE (p:Product {sku: r.sku})
SET p.name = r.name, p.category = r.category, p.unit_price = r.unit_price,
    p.weight_kg = r.weight_kg, p.supplier_id = r.supplier_id"""

# ---------- Relations ----------
Q_SUPPLIES = """UNWIND $rows AS r
MATCH (s:Supplier {supplier_id: r.supplier_id})
MATCH (w:Warehouse {site_id: r.warehouse_id})
MERGE (s)-[:SUPPLIES]->(w)"""

Q_ROUTE = """UNWIND $rows AS r
MATCH (a) WHERE (a:Warehouse OR a:Platform) AND a.site_id = r.from_site
MATCH (b) WHERE (b:Warehouse OR b:Platform) AND b.site_id = r.to_site
MERGE (a)-[x:ROUTE_TO {route_id: r.route_id}]->(b)
SET x.cost = r.cost_mad, x.delay_h = r.delay_h, x.distance_km = r.distance_km,
    x.mode = r.mode, x.capacity_tons = r.capacity_tons, x.active = r.active"""

Q_STORES = """UNWIND $rows AS r
MATCH (w:Warehouse {site_id: r.warehouse_id})
MATCH (p:Product {sku: r.sku})
MERGE (w)-[x:STORES]->(p)
SET x.quantity = r.quantity, x.reorder_level = r.reorder_level"""

Q_SERVES = """UNWIND $rows AS r
MATCH (w:Warehouse {site_id: r.warehouse_id})
MATCH (c:Customer {customer_id: r.customer_id})
MERGE (w)-[:SERVES]->(c)"""

Q_ORDERED = """UNWIND $rows AS r
MATCH (c:Customer {customer_id: r.customer_id})
MATCH (p:Product {sku: r.sku})
MERGE (c)-[x:ORDERED]->(p)
SET x.qty = r.qty, x.nb_orders = r.nb_orders, x.last_order = r.last_order"""

PIPELINE_ORDERED = [
    {"$unwind": "$lines"},
    {"$group": {"_id": {"c": "$customer_id", "sku": "$lines.sku"},
                "qty": {"$sum": "$lines.qty"},
                "orders": {"$addToSet": "$order_id"},
                "last": {"$max": "$order_date"}}},
    {"$project": {"_id": 0, "customer_id": "$_id.c", "sku": "$_id.sku", "qty": 1,
                  "nb_orders": {"$size": "$orders"},
                  "last_order": {"$dateToString": {"format": "%Y-%m-%d", "date": "$last"}}}},
]


def main():
    mongo = MongoClient(os.environ["MONGO_URI"])
    db = mongo[os.environ.get("MONGO_DB", "supply_chain")]
    driver = GraphDatabase.driver(os.environ["NEO4J_URI"],
                                  auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]))
    driver.verify_connectivity()

    suppliers = list(db.suppliers.find({}, {"_id": 0, "contacts": 0, "certifications": 0}))
    sites = list(db.sites.find({}, {"_id": 0, "location": 0}))
    warehouses = [s for s in sites if s["type"] == "warehouse"]
    platforms = [s for s in sites if s["type"] == "platform"]
    customers = list(db.customers.find({}, {"_id": 0, "location": 0}))
    products = list(db.products.find({}, {"_id": 0}))
    routes = list(db.routes.find({}, {"_id": 0}))
    inventory = list(db.inventory.find({}, {"_id": 0}))
    ordered = list(db.orders.aggregate(PIPELINE_ORDERED))
    supplies = [{"supplier_id": s["supplier_id"], "warehouse_id": w}
                for s in suppliers for w in s["warehouse_ids"]]

    with driver.session() as session:
        print("Contraintes et index")
        apply_constraints(session)
        print("Noeuds")
        for label, q, rows in [("Supplier", Q_SUPPLIER, suppliers),
                               ("Warehouse", Q_WAREHOUSE, warehouses),
                               ("Platform", Q_PLATFORM, platforms),
                               ("Customer", Q_CUSTOMER, customers),
                               ("Product", Q_PRODUCT, products)]:
            print(f" {label}")
            run_batches(session, q, rows)
        print("Relations")
        for label, q, rows in [("SUPPLIES", Q_SUPPLIES, supplies),
                               ("ROUTE_TO", Q_ROUTE, routes),
                               ("STORES", Q_STORES, inventory),
                               ("SERVES", Q_SERVES, customers),
                               ("ORDERED", Q_ORDERED, ordered)]:
            print(f" {label}")
            run_batches(session, q, rows)

        print("\nBilan Neo4j :")
        for r in session.run("MATCH (n) RETURN labels(n)[0] AS k, count(*) AS n ORDER BY k"):
            print(f"  noeuds {r['k']:<10} {r['n']}")
        for r in session.run("MATCH ()-[r]->() RETURN type(r) AS k, count(*) AS n ORDER BY k"):
            print(f"  relations {r['k']:<10} {r['n']}")
    driver.close()


if __name__ == "__main__":
    main()