# Modèle Neo4j

## Schéma du graphe

```mermaid
flowchart LR
  S[Supplier] -->|SUPPLIES| W[Warehouse]
  W -->|ROUTE_TO| P[Platform]
  P -->|ROUTE_TO| W
  W -->|ROUTE_TO| W2[Warehouse]
  W -->|STORES| PR[Product]
  W -->|SERVES| C[Customer]
  C -->|ORDERED| PR
```

## Nœuds (5 catégories, 515 nœuds)

| Label | Identifiant unique | Propriétés principales | Nombre |
|---|---|---|---|
| Supplier | `supplier_id` | name, country, rating, lead_time_days, category | 40 |
| Warehouse | `site_id` | name, city, region, lat, lon, capacity_m3 | 15 |
| Platform | `site_id` | name, city, region, lat, lon, capacity_m3 | 10 |
| Customer | `customer_id` | name, segment, city, region, credit_limit | 300 |
| Product | `sku` | name, category, unit_price, weight_kg, supplier_id | 150 |

## Relations (5 types, 4 189 relations)

| Type | Sens | Propriétés | Nombre |
|---|---|---|---|
| SUPPLIES | Supplier → Warehouse | aucune | 121 |
| ROUTE_TO | Warehouse ou Platform → Warehouse ou Platform | route_id, cost, delay_h, distance_km, mode, capacity_tons, active | 136 |
| STORES | Warehouse → Product | quantity, reorder_level | 900 |
| SERVES | Warehouse → Customer | aucune | 300 |
| ORDERED | Customer → Product | qty, nb_orders, last_order | 2 732 |

Les routes existent dans les deux sens (une relation par sens) : le réseau est orienté,
ce qui permet de désactiver un sens indépendamment de l'autre.

## Intégrité

- Contraintes d'unicité : `supplier_id`, `site_id` (Warehouse et Platform), `customer_id`,
  `sku`, et `route_id` sur les relations ROUTE_TO.
- Index sur les propriétés filtrées : `Warehouse.region`, `Customer.city`, `Product.category`.
- Les contraintes créent automatiquement un index, ce qui rend le point d'entrée d'un
  parcours immédiat (NodeUniqueIndexSeek).

## Synchronisation depuis MongoDB

`src/sync_mongo_to_neo4j.py` lit MongoDB et écrit dans Neo4j avec `MERGE` (nœuds, puis relations).
Le script est rejouable : deux exécutions successives donnent exactement le même bilan, sans doublon.
Les relations ORDERED sont calculées par un pipeline d'agrégation MongoDB (`$unwind` puis `$group`)
avant l'écriture : une relation par couple client / produit, au lieu d'une par ligne de commande.

## Ce qui reste uniquement dans MongoDB

Le détail des commandes (lignes, dates, statuts), les contacts et certifications des
fournisseurs et l'historique ne sont pas dupliqués dans Neo4j. Le graphe ne garde que
ce qui sert aux parcours et aux calculs de réseau.

## Pourquoi un graphe pour ce besoin

| Besoin | Relationnel | Documents (MongoDB) | Graphe (Neo4j) |
|---|---|---|---|
| Itinéraires de 1 à 5 sauts entre sites | Auto-jointures répétées ou requête récursive, lourdes à écrire et à optimiser | `$graphLookup` possible mais limité, sans poids de chemin | `-[:ROUTE_TO*1..5]->` en une ligne, coût et délai cumulés avec `reduce` |
| Plus court chemin multicritère | Algorithme à coder à part | Idem | `shortestPath`, GDS, ou export vers NetworkX |
| Simulation de rupture (retirer un site) | Réécrire les jointures avec exclusion | Idem | Filtre `none(n IN nodes(p) WHERE ...)` sur le même motif |
| Sites critiques (centralité) | Pas de support natif | Pas de support natif | Betweenness et degré (GDS) |
| Détail d'une commande, contacts, certifications | Plusieurs tables à joindre | Un seul document imbriqué : choix retenu | Peu adapté |

Conclusion : MongoDB porte les données transactionnelles (commandes, stocks, fiches),
Neo4j porte le réseau, car la valeur du réseau est dans les connexions, pas dans les fiches.

## Limites du modèle

- Le lien produit / fournisseur est une propriété (`Product.supplier_id`) et non une relation.
- Les capacités des routes sont stockées mais ne sont pas utilisées dans les calculs de chemin.
- Le graphe est un instantané : il faut relancer la synchronisation après une modification de MongoDB.
- Données synthétiques : les résultats illustrent la méthode, pas un réseau réel.