# Choix des modèles : relationnel, documents ou graphe

Pour chaque besoin du projet, nous comparons les trois familles de bases, puis nous justifions le choix retenu.
Seuls MongoDB et Neo4j ont été implémentés : la colonne « relationnel » est une analyse théorique, pas une mesure.

## Comparaison besoin par besoin

| # | Besoin | Relationnel (SQL) | Documents (MongoDB) | Graphe (Neo4j) | Choix |
|---|---|---|---|---|---|
| 1 | Lire une commande avec ses lignes | Deux tables (commandes, lignes) et une jointure à chaque lecture | Un seul document, lignes imbriquées : une lecture suffit | Possible mais sans intérêt : la commande n'est pas un parcours | **Documents** |
| 2 | Stocks par entrepôt et produit, mises à jour fréquentes | Très adapté : table à clé composée, contraintes, transactions | Collection avec index unique composé `(warehouse_id, sku)` | Stocker des quantités sur des relations est possible, mais peu pratique à agréger | **Documents** (relationnel aussi légitime) |
| 3 | Fiches fournisseurs et clients (contacts, certifications en nombre variable) | Tables annexes (contacts, certifications) à joindre | Sous-documents et tableaux dans la fiche, schéma souple | Inutilement fragmenté en nœuds | **Documents** |
| 4 | Agrégations analytiques (chiffre d'affaires mensuel, top produits, taux de retard) | `GROUP BY` et jointures : très adapté | Pipelines `$group`, `$unwind`, `$lookup`, `$facet` | Possible mais pas son point fort | **Documents** (relationnel équivalent) |
| 5 | Itinéraires de 1 à 5 sauts entre sites | Auto-jointures répétées ou requête récursive (CTE), lourdes à écrire | `$graphLookup` existe mais ne cumule pas coût et délai le long du chemin | `-[:ROUTE_TO*1..5]->` en une ligne, cumul avec `reduce()` | **Graphe** |
| 6 | Plus court chemin pondéré et itinéraires alternatifs | Algorithme à programmer en dehors de la base | Idem | `shortestPath`, Graph Data Science, ou export vers NetworkX | **Graphe** |
| 7 | Simulation de rupture (retirer un site) | Réécrire les jointures avec exclusion | Idem | Même motif de parcours avec un filtre `none(n IN nodes(p) WHERE ...)` | **Graphe** |
| 8 | Sites critiques (centralité de betweenness) | Aucun support natif | Aucun support natif | Betweenness et degré dans GDS (ou NetworkX) | **Graphe** |
| 9 | Clients proches d'un point (géographie) | Extension spatiale nécessaire (PostGIS) | Index `2dsphere` et `$near` natifs | Types spatiaux limités | **Documents** |
| 10 | Intégrité des identifiants | Clés primaires et étrangères, très stricte | `$jsonSchema` et index uniques, sans clés étrangères | Contraintes d'unicité, sans clés étrangères non plus | Équivalent, plus strict en relationnel |

## Ce que nous avons retenu : deux bases complémentaires

- **MongoDB porte les données transactionnelles** : commandes, stocks, fiches. Ces données sont lues par entité complète et agrégées.
- **Neo4j porte le réseau** : la valeur est dans les connexions (routes, sites), pas dans les fiches. Les itinéraires, alternatives, ruptures et centralités se décrivent directement comme des parcours de graphe.
- Le choix de MongoDB pour les besoins 2 et 4 aurait pu être relationnel : ces données sont très structurées et un SQL les gérerait aussi bien. MongoDB reste cohérent ici parce que les commandes y sont déjà imbriquées et parce qu'une seule base de documents évite d'ajouter un troisième système.

## Coûts de cette architecture à deux bases

- **Duplication** : sites, routes, clients, produits existent dans les deux bases.
- **Synchronisation** : `src/sync_mongo_to_neo4j.py` est à relancer après toute modification de MongoDB. Neo4j est un instantané, pas une copie en temps réel.
- **Deux langages** à maîtriser : l'agrégation MongoDB et Cypher.
- Seuls les éléments utiles aux parcours sont copiés dans Neo4j : le détail des commandes, les contacts et les certifications restent uniquement dans MongoDB.

## Quand ce choix ne serait plus le bon

- Avec une seule base obligatoire, un modèle relationnel avec CTE récursives suffirait pour un petit réseau, au prix de requêtes plus longues pour les itinéraires.
- Avec des écritures très fréquentes sur les stocks et des exigences de transaction multi-tables, le relationnel serait préférable à MongoDB.
- Avec des millions de sites, la betweenness exacte deviendrait trop coûteuse et il faudrait une version approchée.