#!/usr/bin/env python3
"""Crée des comptes pour le tableau de bord (mots de passe saisis, jamais écrits dans le code).

Usage : python src/create_users.py
Rôles : admin (lecture et modification) ou viewer (lecture seule).
"""
import getpass
import os

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

import auth

load_dotenv()


def main():
    db = MongoClient(os.environ["MONGO_URI"])[os.environ.get("MONGO_DB", "supply_chain")]
    print("Création de comptes. Laissez l'identifiant vide pour terminer.\n")
    while True:
        username = input("Identifiant : ").strip().lower()
        if not username:
            break
        full_name = input("Nom complet : ").strip()
        role = input("Rôle (admin / viewer) : ").strip().lower()
        password = getpass.getpass("Mot de passe (8 caractères minimum) : ")
        if password != getpass.getpass("Confirmer le mot de passe : "):
            print("Les deux mots de passe sont différents.\n")
            continue
        try:
            auth.create_user(db, username, password, role, full_name)
            print(f"Compte '{username}' créé ({role}).\n")
        except DuplicateKeyError:
            print(f"Le compte '{username}' existe déjà.\n")
        except ValueError as e:
            print(f"Erreur : {e}\n")
    print(f"{db.users.count_documents({})} compte(s) au total.")


if __name__ == "__main__":
    main()