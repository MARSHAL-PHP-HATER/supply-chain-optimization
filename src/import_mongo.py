#!/usr/bin/env python3
"""Import des fichiers data/raw/*.json dans MongoDB (rejouable : les collections sont recréées).

Usage : python src/import_mongo.py
Les chaînes ISO 8601 (ex. 2026-11-03T10:00:00Z) sont converties en vrais types Date BSON.
"""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
COLLECTIONS = ["customers", "suppliers", "products", "sites", "routes", "inventory", "orders"]
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def convert_dates(obj):
    if isinstance(obj, dict):
        return {k: convert_dates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [convert_dates(v) for v in obj]
    if isinstance(obj, str) and ISO_RE.match(obj):
        return datetime.strptime(obj, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return obj


def main():
    client = MongoClient(os.environ["MONGO_URI"])
    db = client[os.environ.get("MONGO_DB", "supply_chain")]
    for name in COLLECTIONS:
        docs = convert_dates(json.loads((RAW / f"{name}.json").read_text(encoding="utf-8")))
        db[name].drop()
        db[name].insert_many(docs)
        print(f"{name:<10} {db[name].count_documents({}):>5} documents")
    print("Import terminé. Étape suivante : appliquer mongo/schemas.js (validation + index uniques).")


if __name__ == "__main__":
    main()
