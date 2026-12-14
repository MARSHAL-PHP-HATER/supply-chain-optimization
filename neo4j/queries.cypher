// ============================================================
// Q1 : Degré sortant de chaque site (OPTIONAL MATCH + agrégation)
// Question : quels sites sont les mieux connectés ?
// Technique : OPTIONAL MATCH garde les sites sans route sortante (count = 0).
// ============================================================
MATCH (s) WHERE s:Warehouse OR s:Platform
OPTIONAL MATCH (s)-[r:ROUTE_TO]->()
RETURN s.site_id AS site, s.name AS nom, labels(s)[0] AS type, count(r) AS routes_sortantes
ORDER BY routes_sortantes DESC, site;

// ============================================================
// Q2 : Sites atteignables en 1 à 3 sauts depuis Casablanca (longueur variable)
// Question : jusqu'où peut-on aller depuis WH-01 en 3 étapes maximum ?
// Technique : [:ROUTE_TO*1..3], min(length(p)) pour garder le trajet le plus court.
// ============================================================
MATCH p = (a:Warehouse {site_id: 'WH-01'})-[:ROUTE_TO*1..3]->(b)
WHERE b <> a
RETURN b.site_id AS site, b.name AS nom, labels(b)[0] AS type, min(length(p)) AS sauts_min
ORDER BY sauts_min, site;

// ============================================================
// Q3 : 5 itinéraires les moins chers entre Casablanca (WH-01) et Agadir (WH-06)
// Question : quels trajets sans détour inutile minimisent le coût ?
// Technique : chemins de longueur variable *1..5, filtre anti-boucle,
//             reduce() pour sommer coût et délai le long du chemin.
// ============================================================
MATCH p = (a:Warehouse {site_id: 'WH-01'})-[:ROUTE_TO*1..5]->(b:Warehouse {site_id: 'WH-06'})
WHERE all(n IN nodes(p) WHERE single(m IN nodes(p) WHERE m = n))
WITH p,
     reduce(c = 0.0, r IN relationships(p) | c + r.cost) AS cout,
     reduce(d = 0.0, r IN relationships(p) | d + r.delay_h) AS delai
RETURN [n IN nodes(p) | n.name] AS itineraire, length(p) AS sauts,
       round(cout, 1) AS cout_mad, round(delai, 1) AS delai_h
ORDER BY cout ASC
LIMIT 5;

// ============================================================
// Q4 : Itinéraires non dominés (front de Pareto coût / délai), WH-01 vers WH-06
// Question : quels trajets ne sont battus à la fois en coût ET en délai par aucun autre ?
// Technique : COLLECT + UNWIND + none() pour comparer chaque chemin à tous les autres.
// ============================================================
MATCH p = (a:Warehouse {site_id: 'WH-01'})-[:ROUTE_TO*1..5]->(b:Warehouse {site_id: 'WH-06'})
WHERE all(n IN nodes(p) WHERE single(m IN nodes(p) WHERE m = n))
WITH collect({
       chemin: [n IN nodes(p) | n.name],
       cout: reduce(c = 0.0, r IN relationships(p) | c + r.cost),
       delai: reduce(d = 0.0, r IN relationships(p) | d + r.delay_h)
     }) AS candidats
UNWIND candidats AS c
WITH c, candidats
WHERE none(o IN candidats WHERE o.cout <= c.cout AND o.delai <= c.delai
                             AND (o.cout < c.cout OR o.delai < c.delai))
RETURN c.chemin AS itineraire, round(c.cout, 1) AS cout_mad, round(c.delai, 1) AS delai_h
ORDER BY cout_mad;

// ============================================================
// Q5 : Plus court chemin en nombre de sauts, Casablanca vers Laâyoune
// Question : combien d'étapes minimum, et pour quel coût et quel délai ?
// Technique : shortestPath() puis reduce() pour sommer les propriétés des routes.
// ============================================================
MATCH (a:Warehouse {site_id: 'WH-01'}), (b:Warehouse {site_id: 'WH-15'})
MATCH p = shortestPath((a)-[:ROUTE_TO*..10]->(b))
RETURN [n IN nodes(p) | n.name] AS itineraire, length(p) AS sauts,
       round(reduce(c = 0.0, r IN relationships(p) | c + r.cost), 1) AS cout_mad,
       round(reduce(d = 0.0, r IN relationships(p) | d + r.delay_h), 1) AS delai_h;

// ============================================================
// Q6 : Activité commerciale par entrepôt (OPTIONAL MATCH + WITH)
// Question : combien de clients, de produits distincts et de quantités par entrepôt ?
// ============================================================
MATCH (w:Warehouse)-[:SERVES]->(c:Customer)
OPTIONAL MATCH (c)-[o:ORDERED]->(p:Product)
WITH w, count(DISTINCT c) AS clients, count(DISTINCT p) AS produits_distincts,
     coalesce(sum(o.qty), 0) AS qte_totale
RETURN w.site_id AS entrepot, w.name AS nom, clients, produits_distincts, qte_totale
ORDER BY qte_totale DESC;

// ============================================================
// Q7 : Produits sous le seuil de stock sans fournisseur direct
// Question : par entrepôt, combien de produits sont à réapprovisionner,
//            et combien n'ont pas leur fournisseur livrant directement cet entrepôt ?
// Technique : motif Warehouse-Product + OPTIONAL MATCH Supplier-Warehouse.
// ============================================================
MATCH (w:Warehouse)-[st:STORES]->(p:Product)
WHERE st.quantity < st.reorder_level
OPTIONAL MATCH (s:Supplier {supplier_id: p.supplier_id})-[:SUPPLIES]->(w)
RETURN w.name AS entrepot, count(*) AS produits_sous_seuil,
       sum(CASE WHEN s IS NULL THEN 1 ELSE 0 END) AS sans_fournisseur_direct
ORDER BY produits_sous_seuil DESC;

// ============================================================
// Q8 : Profil d'approvisionnement par entrepôt (COLLECT + agrégations)
// Question : combien de fournisseurs, de pays et quel délai moyen par entrepôt ?
// ============================================================
MATCH (s:Supplier)-[:SUPPLIES]->(w:Warehouse)
WITH w, count(s) AS nb_fournisseurs, collect(DISTINCT s.country) AS pays,
     avg(s.lead_time_days) AS delai_moyen
RETURN w.name AS entrepot, nb_fournisseurs, size(pays) AS nb_pays, pays,
       round(delai_moyen, 1) AS delai_moyen_jours
ORDER BY delai_moyen_jours DESC;

// ============================================================
// Q9 : Produits souvent commandés ensemble (motif en étoile, similarité)
// Question : quels couples de produits ont au moins 3 clients en commun ?
// Technique : (p1)<-[:ORDERED]-(c)-[:ORDERED]->(p2), p1.sku < p2.sku évite les doublons.
// ============================================================
MATCH (p1:Product)<-[:ORDERED]-(c:Customer)-[:ORDERED]->(p2:Product)
WHERE p1.sku < p2.sku
WITH p1, p2, count(DISTINCT c) AS clients_communs
WHERE clients_communs >= 3
RETURN p1.sku AS produit_1, p1.name AS nom_1, p2.sku AS produit_2, p2.name AS nom_2, clients_communs
ORDER BY clients_communs DESC
LIMIT 10;

// ============================================================
// Q10 : Sites les plus traversés par les plus courts chemins (criticité)
// Question : quels sites intermédiaires portent le plus de trajets entre entrepôts ?
// Technique : shortestPath sur toutes les paires d'entrepôts, UNWIND des nœuds
//             intermédiaires nodes(p)[1..-1], comptage. Approximation de la betweenness.
// ============================================================
MATCH (a:Warehouse), (b:Warehouse) WHERE a.site_id < b.site_id
MATCH p = shortestPath((a)-[:ROUTE_TO*..8]->(b))
UNWIND nodes(p)[1..-1] AS intermediaire
WITH intermediaire, count(*) AS nb_chemins
RETURN labels(intermediaire)[0] AS type, intermediaire.site_id AS site,
       intermediaire.name AS nom, nb_chemins
ORDER BY nb_chemins DESC
LIMIT 10;