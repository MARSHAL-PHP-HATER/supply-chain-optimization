"""Simple, labeled CRUD forms for MongoDB business collections."""
import re
import sys
from datetime import date, datetime, time, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
from pymongo.errors import DuplicateKeyError, PyMongoError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import utils  # noqa: E402

utils.page_header("Gestion des données", "Rechercher et gérer les données métier.")

COLLECTIONS = {
    "customers": ("Clients", ("customer_id",)),
    "suppliers": ("Fournisseurs", ("supplier_id",)),
    "products": ("Produits", ("sku",)),
    "sites": ("Sites", ("site_id",)),
    "routes": ("Itinéraires", ("route_id",)),
    "inventory": ("Stocks", ("warehouse_id", "sku")),
    "orders": ("Commandes", ("order_id",)),
}
SEARCH_FIELDS = {
    "customers": ("customer_id", "name", "email", "city", "region"),
    "suppliers": ("supplier_id", "name", "country", "category"),
    "products": ("sku", "name", "category", "supplier_id"),
    "sites": ("site_id", "name", "city", "region", "type"),
    "routes": ("route_id", "from_site", "to_site", "mode"),
    "inventory": ("warehouse_id", "sku"),
    "orders": ("order_id", "customer_id", "warehouse_id", "status"),
}
PAGE_SIZE = 50
IDENTIFIER_FORMATS = {
    "customers": {"customer_id": ("CUS", 4)},
    "suppliers": {"supplier_id": ("SUP", 3)},
    "products": {"sku": ("SKU", 4)},
    "routes": {"route_id": ("RT", 4)},
    "orders": {"order_id": ("ORD", 5)},
}


def as_date(value, fallback=None):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return fallback or date.today()


def as_datetime(value):
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def format_identifier(name, document):
    """Accept a bare number and store it in the project's standard ID format."""
    specs = dict(IDENTIFIER_FORMATS.get(name, {}))
    if name == "sites":
        specs["site_id"] = ("PF" if document.get("type") == "platform" else "WH", 2)
    for field, (prefix, width) in specs.items():
        value = str(document.get(field, "")).strip().upper()
        match = re.fullmatch(rf"(?:{prefix}-?)?(\d+)", value)
        if match:
            document[field] = f"{prefix}-{match.group(1).zfill(width)}"
        elif value:
            document[field] = value
    return document


def label_for(document, fields):
    return " · ".join(str(document.get(field, "")) for field in fields)


def display_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: display_value(item) for key, item in value.items() if key != "_id"}
    if isinstance(value, list):
        return [display_value(item) for item in value]
    return value


def choices(collection, field, current=None):
    values = sorted(value for value in collection.distinct(field) if value is not None)
    if current is not None and current not in values:
        values.insert(0, current)
    return values


def rows_table(rows, columns):
    frame = pd.DataFrame(rows, columns=columns)
    return st.data_editor(frame, num_rows="dynamic", hide_index=True, use_container_width=True)


def field_form(db, name, existing=None, suffix="create"):
    """Render understandable inputs and return a MongoDB document on submit."""
    existing = existing or {}
    coll = db[name]
    submitted_document = None
    with st.form(f"{suffix}_{name}"):
        if name == "customers":
            st.subheader("Informations du client")
            customer_id = st.text_input("Identifiant client", existing.get("customer_id", ""),
                                        help="Exemple : CUS-0001. Vous pouvez aussi saisir seulement le numéro, par exemple 1.")
            customer_name = st.text_input("Nom", existing.get("name", ""))
            segment = st.selectbox("Type de client", ["retail", "wholesale", "industry"],
                                   index=["retail", "wholesale", "industry"].index(existing.get("segment", "retail"))
                                   if existing.get("segment", "retail") in ["retail", "wholesale", "industry"] else 0,
                                   format_func=lambda x: {"retail": "Détail", "wholesale": "Grossiste", "industry": "Industrie"}[x])
            email = st.text_input("Adresse e-mail", existing.get("email", ""))
            city = st.text_input("Ville", existing.get("city", ""))
            region = st.text_input("Région", existing.get("region", ""))
            limit = st.number_input("Plafond de crédit (MAD)", min_value=0.0,
                                    value=float(existing.get("credit_limit", 5000)))
            warehouses = list(db.sites.find({"type": "warehouse"}, {"_id": 0, "site_id": 1, "name": 1}).sort("site_id", 1))
            warehouse_ids = [w["site_id"] for w in warehouses]
            current_wh = existing.get("warehouse_id", warehouse_ids[0] if warehouse_ids else "")
            if current_wh and current_wh not in warehouse_ids:
                warehouse_ids.insert(0, current_wh)
            warehouse_id = st.selectbox("Entrepôt de référence", warehouse_ids or [""] ,
                                        index=warehouse_ids.index(current_wh) if current_wh in warehouse_ids else 0,
                                        format_func=lambda value: next((w["name"] for w in warehouses if w["site_id"] == value), value))
            location = existing.get("location", {}).get("coordinates", [0.0, 0.0])
            st.markdown("**Position géographique (facultative)**")
            lat_col, lon_col = st.columns(2)
            lat = lat_col.number_input("Latitude", min_value=-90.0, max_value=90.0,
                                       value=float(location[1]) if len(location) > 1 else 0.0, format="%.6f")
            lon = lon_col.number_input("Longitude", min_value=-180.0, max_value=180.0,
                                       value=float(location[0]) if location else 0.0, format="%.6f")
            created = st.date_input("Date de création", as_date(existing.get("created_at")))
            if st.form_submit_button("Enregistrer le client", type="primary"):
                submitted_document = {"customer_id": customer_id.strip(), "name": customer_name.strip(),
                                      "segment": segment, "email": email.strip(), "city": city.strip(),
                                      "region": region.strip(), "credit_limit": limit, "warehouse_id": warehouse_id,
                                      "location": {"type": "Point", "coordinates": [lon, lat]},
                                      "created_at": as_datetime(created)}

        elif name == "suppliers":
            st.subheader("Informations du fournisseur")
            supplier_id = st.text_input("Identifiant fournisseur", existing.get("supplier_id", ""),
                                        help="Exemple : SUP-001. Vous pouvez aussi saisir seulement le numéro, par exemple 1.")
            supplier_name = st.text_input("Nom", existing.get("name", ""))
            country = st.text_input("Pays", existing.get("country", "Maroc"))
            category = st.selectbox("Catégorie", choices(coll, "category", existing.get("category")) or [""])
            rating = st.number_input("Évaluation (sur 5)", min_value=0.0, max_value=5.0,
                                     value=float(existing.get("rating", 3.0)), step=0.1)
            lead = st.number_input("Délai habituel (jours)", min_value=0,
                                   value=int(existing.get("lead_time_days", 7)), step=1)
            st.markdown("**Contacts** — ajoutez ou supprimez des lignes dans le tableau")
            contact_rows = existing.get("contacts", []) or [{"name": "", "role": "", "email": "", "phone": ""}]
            contact_table = [{"Nom": row.get("name", ""), "Rôle": row.get("role", ""),
                              "Courriel": row.get("email", ""), "Téléphone": row.get("phone", "")}
                             for row in contact_rows]
            contacts = rows_table(contact_table, ["Nom", "Rôle", "Courriel", "Téléphone"])
            certs = st.text_input("Certifications (séparées par des virgules)",
                                  ", ".join(existing.get("certifications", [])))
            warehouses = list(db.sites.find({"type": "warehouse"}, {"_id": 0, "site_id": 1, "name": 1}).sort("site_id", 1))
            wh_ids = [w["site_id"] for w in warehouses]
            selected_wh = st.multiselect("Entrepôts desservis", wh_ids,
                                         default=[x for x in existing.get("warehouse_ids", []) if x in wh_ids],
                                         format_func=lambda value: next((w["name"] for w in warehouses if w["site_id"] == value), value))
            if st.form_submit_button("Enregistrer le fournisseur", type="primary"):
                clean_contacts = [{"name": str(row.get("Nom", "")).strip(), "role": str(row.get("Rôle", "")).strip(),
                                   "email": str(row.get("Courriel", "")).strip(),
                                   "phone": str(row.get("Téléphone", "")).strip()}
                                  for row in contacts.to_dict("records") if str(row.get("Nom", "")).strip()]
                submitted_document = {"supplier_id": supplier_id.strip(), "name": supplier_name.strip(),
                                      "country": country.strip(), "category": category, "rating": rating,
                                      "lead_time_days": lead, "contacts": clean_contacts,
                                      "certifications": [x.strip() for x in certs.split(",") if x.strip()],
                                      "warehouse_ids": selected_wh}

        elif name == "products":
            st.subheader("Informations du produit")
            sku = st.text_input("Référence produit (SKU)", existing.get("sku", ""),
                                help="Exemple : SKU-0001. Vous pouvez aussi saisir seulement le numéro, par exemple 1.")
            product_name = st.text_input("Nom du produit", existing.get("name", ""))
            category = st.selectbox("Catégorie", choices(coll, "category", existing.get("category")) or [""])
            price = st.number_input("Prix unitaire (MAD)", min_value=0.0, value=float(existing.get("unit_price", 0.0)))
            weight = st.number_input("Poids (kg)", min_value=0.0, value=float(existing.get("weight_kg", 0.0)))
            suppliers = list(db.suppliers.find({}, {"_id": 0, "supplier_id": 1, "name": 1}).sort("supplier_id", 1))
            supplier_ids = [x["supplier_id"] for x in suppliers]
            current_supplier = existing.get("supplier_id", supplier_ids[0] if supplier_ids else "")
            if current_supplier and current_supplier not in supplier_ids:
                supplier_ids.insert(0, current_supplier)
            supplier_id = st.selectbox("Fournisseur", supplier_ids or [""],
                                       index=supplier_ids.index(current_supplier) if current_supplier in supplier_ids else 0,
                                       format_func=lambda value: next((x["name"] for x in suppliers if x["supplier_id"] == value), value))
            if st.form_submit_button("Enregistrer le produit", type="primary"):
                submitted_document = {"sku": sku.strip(), "name": product_name.strip(), "category": category,
                                      "unit_price": price, "weight_kg": weight, "supplier_id": supplier_id}

        elif name == "sites":
            st.subheader("Informations du site")
            site_id = st.text_input("Identifiant du site", existing.get("site_id", ""),
                                    help="Exemple : WH-01 pour un entrepôt ou PF-01 pour une plateforme. Le numéro seul est accepté.")
            site_type = st.selectbox("Type de site", ["warehouse", "platform"],
                                     index=1 if existing.get("type") == "platform" else 0,
                                     format_func=lambda x: "Entrepôt" if x == "warehouse" else "Plateforme")
            site_name = st.text_input("Nom", existing.get("name", ""))
            city = st.text_input("Ville", existing.get("city", ""))
            region = st.text_input("Région", existing.get("region", ""))
            lat_col, lon_col = st.columns(2)
            lat = lat_col.number_input("Latitude", min_value=-90.0, max_value=90.0,
                                       value=float(existing.get("lat", 0.0)), format="%.6f")
            lon = lon_col.number_input("Longitude", min_value=-180.0, max_value=180.0,
                                       value=float(existing.get("lon", 0.0)), format="%.6f")
            capacity = st.number_input("Capacité (m³)", min_value=0, value=int(existing.get("capacity_m3", 0)))
            if st.form_submit_button("Enregistrer le site", type="primary"):
                submitted_document = {"site_id": site_id.strip(), "type": site_type, "name": site_name.strip(),
                                      "city": city.strip(), "region": region.strip(), "lat": lat, "lon": lon,
                                      "capacity_m3": capacity,
                                      "location": {"type": "Point", "coordinates": [lon, lat]}}

        elif name == "routes":
            st.subheader("Informations de l’itinéraire")
            route_id = st.text_input("Identifiant itinéraire", existing.get("route_id", ""),
                                     help="Exemple : RT-0001. Vous pouvez aussi saisir seulement le numéro, par exemple 1.")
            sites = list(db.sites.find({}, {"_id": 0, "site_id": 1, "name": 1}).sort("site_id", 1))
            site_ids = [x["site_id"] for x in sites]
            def site_choice(field):
                current = existing.get(field, site_ids[0] if site_ids else "")
                options = list(site_ids)
                if current and current not in options:
                    options.insert(0, current)
                return st.selectbox("Site de départ" if field == "from_site" else "Site d’arrivée", options or [""],
                                    index=options.index(current) if current in options else 0,
                                    format_func=lambda value: next((x["name"] for x in sites if x["site_id"] == value), value))
            from_site, to_site = site_choice("from_site"), site_choice("to_site")
            mode = st.selectbox("Mode de transport", choices(coll, "mode", existing.get("mode")) or ["road"])
            distance = st.number_input("Distance (km)", min_value=0.0, value=float(existing.get("distance_km", 0.0)))
            cost = st.number_input("Coût (MAD)", min_value=0.0, value=float(existing.get("cost_mad", 0.0)))
            delay = st.number_input("Durée (heures)", min_value=0.0, value=float(existing.get("delay_h", 0.0)))
            capacity = st.number_input("Capacité (tonnes)", min_value=0.0, value=float(existing.get("capacity_tons", 0.0)))
            active = st.checkbox("Itinéraire actif", value=bool(existing.get("active", True)))
            if st.form_submit_button("Enregistrer l’itinéraire", type="primary"):
                submitted_document = {"route_id": route_id.strip(), "from_site": from_site, "to_site": to_site,
                                      "mode": mode, "distance_km": distance, "cost_mad": cost,
                                      "delay_h": delay, "capacity_tons": capacity, "active": active}

        elif name == "inventory":
            st.subheader("Quantités en stock")
            warehouses = list(db.sites.find({"type": "warehouse"}, {"_id": 0, "site_id": 1, "name": 1}).sort("site_id", 1))
            warehouse_ids = [x["site_id"] for x in warehouses]
            current_wh = existing.get("warehouse_id", warehouse_ids[0] if warehouse_ids else "")
            if current_wh and current_wh not in warehouse_ids:
                warehouse_ids.insert(0, current_wh)
            warehouse_id = st.selectbox("Entrepôt", warehouse_ids or [""],
                                        index=warehouse_ids.index(current_wh) if current_wh in warehouse_ids else 0,
                                        format_func=lambda value: next((x["name"] for x in warehouses if x["site_id"] == value), value))
            products = list(db.products.find({}, {"_id": 0, "sku": 1, "name": 1}).sort("sku", 1))
            skus = [x["sku"] for x in products]
            current_sku = existing.get("sku", skus[0] if skus else "")
            if current_sku and current_sku not in skus:
                skus.insert(0, current_sku)
            sku = st.selectbox("Produit", skus or [""], index=skus.index(current_sku) if current_sku in skus else 0,
                               format_func=lambda value: next((x["name"] for x in products if x["sku"] == value), value))
            quantity = st.number_input("Quantité disponible", min_value=0, value=int(existing.get("quantity", 0)))
            reorder = st.number_input("Seuil de réapprovisionnement", min_value=0,
                                      value=int(existing.get("reorder_level", 0)))
            unit_cost = st.number_input("Coût unitaire (MAD)", min_value=0.0, value=float(existing.get("unit_cost", 0.0)))
            restock = st.date_input("Dernier réapprovisionnement", as_date(existing.get("last_restock")))
            if st.form_submit_button("Enregistrer le stock", type="primary"):
                submitted_document = {"warehouse_id": warehouse_id, "sku": sku, "quantity": quantity,
                                      "reorder_level": reorder, "unit_cost": unit_cost,
                                      "last_restock": as_datetime(restock)}

        else:  # orders
            st.subheader("Informations de la commande")
            order_id = st.text_input("Numéro de commande", existing.get("order_id", ""),
                                     help="Exemple : ORD-00001. Vous pouvez aussi saisir seulement le numéro, par exemple 1.")
            customers = list(db.customers.find({}, {"_id": 0, "customer_id": 1, "name": 1}).sort("customer_id", 1))
            customer_ids = [x["customer_id"] for x in customers]
            customer_id = st.selectbox("Client", customer_ids or [existing.get("customer_id", "")],
                                       index=customer_ids.index(existing["customer_id"]) if existing.get("customer_id") in customer_ids else 0,
                                       format_func=lambda value: next((x["name"] for x in customers if x["customer_id"] == value), value))
            warehouses = list(db.sites.find({"type": "warehouse"}, {"_id": 0, "site_id": 1, "name": 1}).sort("site_id", 1))
            warehouse_ids = [x["site_id"] for x in warehouses]
            current_wh = existing.get("warehouse_id", warehouse_ids[0] if warehouse_ids else "")
            warehouse_id = st.selectbox("Entrepôt", warehouse_ids or [current_wh],
                                        index=warehouse_ids.index(current_wh) if current_wh in warehouse_ids else 0,
                                        format_func=lambda value: next((x["name"] for x in warehouses if x["site_id"] == value), value))
            order_date = st.date_input("Date de commande", as_date(existing.get("order_date")))
            status_values = ["processing", "shipped", "delivered", "delayed", "cancelled"]
            current_status = existing.get("status", "processing")
            if current_status not in status_values:
                status_values.insert(0, current_status)
            status = st.selectbox("État", status_values,
                                  format_func=lambda x: {"processing": "En préparation", "shipped": "Expédiée",
                                                         "delivered": "Livrée", "delayed": "En retard",
                                                         "cancelled": "Annulée"}.get(x, x))
            st.markdown("**Produits commandés** — ajoutez ou supprimez des lignes")
            line_rows = existing.get("lines", []) or [{"sku": "", "name": "", "qty": 1, "unit_price": 0.0}]
            line_table = [{"Référence produit": row.get("sku", ""), "Nom du produit": row.get("name", ""),
                           "Quantité": row.get("qty", 1), "Prix unitaire (MAD)": row.get("unit_price", 0.0)}
                          for row in line_rows]
            lines = rows_table(line_table, ["Référence produit", "Nom du produit", "Quantité", "Prix unitaire (MAD)"])
            shipping = existing.get("shipping", {})
            shipping_mode = st.selectbox("Transport", ["road", "rail"],
                                         index=1 if shipping.get("mode") == "rail" else 0,
                                         format_func=lambda x: "Route" if x == "road" else "Rail")
            promised = st.date_input("Livraison promise", as_date(shipping.get("promised_date")))
            has_delivered = st.checkbox("Commande livrée", value=bool(shipping.get("delivered_date")))
            delivered = st.date_input("Date de livraison", as_date(shipping.get("delivered_date"))) if has_delivered else None
            if st.form_submit_button("Enregistrer la commande", type="primary"):
                clean_lines = []
                for row in lines.to_dict("records"):
                    if not str(row.get("Référence produit", "")).strip():
                        continue
                    qty = int(row.get("Quantité", 1))
                    unit_price = float(row.get("Prix unitaire (MAD)", 0))
                    clean_lines.append({"sku": str(row["Référence produit"]).strip(), "name": str(row.get("Nom du produit", "")).strip(),
                                        "qty": qty, "unit_price": unit_price})
                shipping_doc = {"mode": shipping_mode, "promised_date": as_datetime(promised)}
                if delivered:
                    shipping_doc["delivered_date"] = as_datetime(delivered)
                submitted_document = {"order_id": order_id.strip(), "customer_id": customer_id,
                                      "warehouse_id": warehouse_id, "order_date": as_datetime(order_date),
                                      "status": status, "lines": clean_lines,
                                      "total_amount": round(sum(x["qty"] * x["unit_price"] for x in clean_lines), 2),
                                      "shipping": shipping_doc}
    return submitted_document


def find_documents(collection, name, term):
    if not term.strip():
        return []
    safe_term = re.escape(term.strip())
    return list(collection.find({"$or": [{field: {"$regex": safe_term, "$options": "i"}}
                                         for field in SEARCH_FIELDS[name]]})
                .sort([(field, 1) for field in COLLECTIONS[name][1]])
                .limit(PAGE_SIZE))


def show_error(error):
    if isinstance(error, DuplicateKeyError):
        message = "Cet identifiant existe déjà. Vérifiez la référence saisie."
    elif isinstance(error, PyMongoError):
        message = f"MongoDB a refusé l’opération : {error}"
    else:
        message = f"Vérifiez les champs saisis : {error}"
    st.session_state["crud_notice"] = ("error", message)
    st.rerun()


def show_notice(level, message):
    st.session_state["crud_notice"] = (level, message)
    st.rerun()


user = st.session_state.get("user")
if not user:
    st.warning("Connectez-vous pour accéder à cette page.")
    st.stop()
is_admin = user.get("role") == "admin"
if not is_admin:
    st.info("Vous pouvez consulter les données. Les ajouts, modifications et suppressions sont réservés aux administrateurs.")

notice = st.session_state.pop("crud_notice", None)
if notice:
    level, message = notice
    if level == "success":
        st.success(message)
    else:
        st.error(message)

db = utils.get_mongo_db()
st.caption("Les numéros seuls sont acceptés pour les identifiants et complétés automatiquement : 100 devient CUS-0100 pour un client.")
name = st.selectbox("Données à gérer", list(COLLECTIONS),
                    format_func=lambda key: COLLECTIONS[key][0])
collection = db[name]
tabs = st.tabs(["Rechercher / consulter", "Ajouter", "Modifier / supprimer"])

with tabs[0]:
    term = st.text_input("Filtrer la liste", placeholder="Identifiant, nom, ville, statut…", key=f"search_{name}")
    query = {}
    if term.strip():
        safe_term = re.escape(term.strip())
        query = {"$or": [{field: {"$regex": safe_term, "$options": "i"}}
                         for field in SEARCH_FIELDS[name]]}
    try:
        documents = list(collection.find(query, {"_id": 0}).sort(
            [(field, 1) for field in COLLECTIONS[name][1]]
        ))
        st.caption(f"{len(documents)} enregistrement(s) affiché(s).")
        if documents:
            st.dataframe(pd.DataFrame([display_value(doc) for doc in documents]),
                         hide_index=True, use_container_width=True)
        else:
            st.info("Aucun enregistrement ne correspond au filtre.")
    except PyMongoError as error:
        show_error(error)

with tabs[1]:
    if not is_admin:
        st.caption("Seuls les administrateurs peuvent ajouter des données.")
    else:
        try:
            new_document = field_form(db, name, suffix="create")
            if new_document is not None:
                new_document = format_identifier(name, new_document)
                if any(not str(new_document.get(field, "")).strip() for field in COLLECTIONS[name][1]):
                    raise ValueError("Veuillez renseigner tous les identifiants obligatoires.")
                collection.insert_one(new_document)
                show_notice("success", "Enregistrement ajouté.")
        except (ValueError, TypeError, PyMongoError) as error:
            show_error(error)

with tabs[2]:
    term_edit = st.text_input("Rechercher l’enregistrement à modifier", placeholder="Saisissez son identifiant ou son nom",
                              key=f"edit_search_{name}")
    if term_edit.strip():
        matches = find_documents(collection, name, term_edit)
        if not matches:
            st.info("Aucun enregistrement trouvé.")
        else:
            labels = [label_for(doc, COLLECTIONS[name][1]) for doc in matches]
            selected_label = st.selectbox("Enregistrement", labels, key=f"edit_select_{name}_{term_edit}")
            current = matches[labels.index(selected_label)]
            if not is_admin:
                st.json(display_value(current))
            else:
                try:
                    changed = field_form(db, name, existing=current, suffix="update")
                    if changed is not None:
                        changed = format_identifier(name, changed)
                        if any(not str(changed.get(field, "")).strip() for field in COLLECTIONS[name][1]):
                            raise ValueError("Veuillez renseigner tous les identifiants obligatoires.")
                        changed["_id"] = current["_id"]
                        result = collection.replace_one({"_id": current["_id"]}, changed)
                        if result.matched_count:
                            show_notice("success", "Enregistrement modifié.")
                        else:
                            show_notice("error", "Cet enregistrement n’existe plus.")
                except (ValueError, TypeError, PyMongoError) as error:
                    show_error(error)

                with st.expander("Supprimer cet enregistrement"):
                    st.warning("La suppression est définitive.")
                    confirm = st.checkbox("Je confirme la suppression", key=f"confirm_{name}")
                    if st.button("Supprimer", disabled=not confirm, key=f"delete_{name}"):
                        try:
                            result = collection.delete_one({"_id": current["_id"]})
                            if result.deleted_count:
                                show_notice("success", "Enregistrement supprimé.")
                            show_notice("error", "Cet enregistrement n’existe plus.")
                        except PyMongoError as error:
                            show_error(error)
