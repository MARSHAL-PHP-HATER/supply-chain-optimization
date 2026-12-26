# Optimisation d'une chaîne logistique (MongoDB + Neo4j)

**Problématique :** comment optimiser les itinéraires et repérer les points de fragilité d'un réseau logistique ?

Projet réalisé par : NAJI Adam et BOUNSSIR Achraf
Cours / encadrant : Mr.AHAJJAM Tarik

## Architecture

| Base | Rôle | Contenu |
|---|---|---|
| **MongoDB** | Données métier | Commandes (lignes imbriquées), stocks, fiches clients, fournisseurs, produits, sites, routes |
| **Neo4j** | Réseau logistique | Entrepôts, plateformes, routes pondérées (coût, délai), clients, produits, fournisseurs |

MongoDB est la source de vérité. Le script `src/sync_mongo_to_neo4j.py` copie dans Neo4j ce qui sert aux parcours de graphe, avec `MERGE` (rejouable, sans doublon).

```
supply-chain-optimization/
├── app/                      # Tableau de bord Streamlit
│   ├── dashboard.py          #   point d'entrée et menu
│   ├── home.py               #   page d'accueil
│   ├── utils.py              #   style, carte, chargement du graphe
│   └── pages/                #   Itinéraires, Simulation de rupture
├── data/
│   ├── generate_data.py      # génération synthétique (seed fixe)
│   └── raw/                  # jeux de données JSON générés
├── docs/                     # modèles, performance, évaluation
├── mongo/                    # schemas.js, indexes.js, queries.js
├── neo4j/                    # constraints.cypher, queries.cypher, gds.cypher
├── src/                      # import, synchronisation, algorithmes, résilience
├── docker-compose.yml        # MongoDB 7 + Neo4j 5.26 (plugin GDS)
├── requirements.txt
└── .env.example
```

## Prérequis

- Docker Desktop
- Python 3.10 ou plus
- MongoDB Compass (ou `mongosh`) pour appliquer les schémas
- Un navigateur (Neo4j Browser sur `http://localhost:7474`)

## Installation et exécution

Toutes les commandes se lancent depuis la racine du projet (PowerShell sous Windows).

### 1. Configuration

```powershell
copy .env.example .env
```

Ouvrez `.env` et remplacez les deux mots de passe par les vôtres (sans caractères spéciaux pour MongoDB).
Le mot de passe MongoDB apparaît deux fois : dans `MONGO_ROOT_PASSWORD` et dans `MONGO_URI`.
Le mot de passe Neo4j doit contenir au moins 8 caractères. Ne commitez jamais `.env`.

### 2. Démarrer les bases

```powershell
docker compose up -d
docker compose ps
```

Les conteneurs `sc-mongo` et `sc-neo4j` doivent être en `running`. Neo4j met environ 30 secondes à être prêt.

### 3. Installer les dépendances Python

```powershell
pip install -r requirements.txt
```

### 4. Générer les données et les importer dans MongoDB

```powershell
python data/generate_data.py
python src/import_mongo.py
```

Résultat : 2 551 documents répartis en 7 collections. Le générateur est reproductible (seed 42).

### 5. Appliquer les schémas de validation et les index

Dans MongoDB Compass, connectez-vous avec `MONGO_URI`, ouvrez le terminal `>_MONGOSH`, puis :

```
use supply_chain
```

Collez ensuite le contenu de `mongo/schemas.js`, puis celui de `mongo/indexes.js`.
Avec `mongosh` installé en local, on peut aussi lancer : `mongosh "<MONGO_URI avec /supply_chain>" --file mongo/schemas.js`.

> `import_mongo.py` recrée les collections : après chaque réimport, il faut rejouer `schemas.js` et `indexes.js`.

### 6. Synchroniser MongoDB vers Neo4j

```powershell
python src/sync_mongo_to_neo4j.py
```

Bilan attendu : **515 nœuds et 4 189 relations**. Le relancer donne exactement le même bilan (pas de doublon).

### 7. Algorithmes et simulation de rupture (ligne de commande)

```powershell
python src/algorithms.py
python src/resilience.py
```

### 8. Tableau de bord

```powershell
python -m streamlit run app/dashboard.py
```

Ouvrez `http://localhost:8501`. Pour arrêter : fermer l'onglet du navigateur puis `Ctrl+C`.

### Gestion des données (CRUD)

La page **Gestion des données** permet de rechercher et consulter des documents, puis de créer, modifier et supprimer des enregistrements dans les sept collections MongoDB. Les champs de saisie sont présentés avec des libellés adaptés ; les lecteurs consultent les fiches et les comptes `admin` peuvent aussi les modifier.

Créez un compte depuis la racine du projet avec `python src/create_users.py`, puis connectez-vous au tableau de bord. MongoDB applique les validateurs et index définis dans `mongo/schemas.js` et `mongo/indexes.js` ; appliquez-les avant d'utiliser le CRUD si ce n'est pas déjà fait. Après une modification des données métier, exécutez `python src/sync_mongo_to_neo4j.py` pour actualiser l'instantané graphe.

### 9. Arrêt

```powershell
docker compose stop
```

N'utilisez jamais `docker compose down -v` : l'option `-v` supprime les volumes, donc toutes les données.

## Modèles de données

### MongoDB : 7 collections, 2 551 documents

| Collection | Documents | Identifiant unique | Choix de modélisation |
|---|---|---|---|
| `orders` | 1 000 | `order_id` | Lignes de commande **imbriquées** (lues avec la commande, cardinalité bornée), références vers client et entrepôt |
| `customers` | 300 | `customer_id` | Point GeoJSON (index 2dsphere) |
| `suppliers` | 40 | `supplier_id` | Contacts et certifications **imbriqués** |
| `inventory` | 900 | `warehouse_id` + `sku` | Index unique composé |
| `products` | 150 | `sku` | Référence vers le fournisseur |
| `sites` | 25 | `site_id` | Entrepôts et plateformes |
| `routes` | 136 | `route_id` | Coût, délai, distance, mode |

Validation par `$jsonSchema` sur `customers`, `suppliers`, `orders` et `inventory`. Détail : `docs/modele_mongo.md`.

### Neo4j : 5 labels, 5 types de relations

- **Nœuds (515)** : `Supplier` 40, `Warehouse` 15, `Platform` 10, `Customer` 300, `Product` 150
- **Relations (4 189)** : `SUPPLIES` 121, `ROUTE_TO` 136, `STORES` 900, `SERVES` 300, `ORDERED` 2 732
- Contraintes d'unicité sur chaque identifiant métier, index sur `Warehouse.region`, `Customer.city`, `Product.category`

Détail et justification du modèle graphe : `docs/modele_neo4j.md`.

## Correspondance avec les exigences

| Exigence | Où la trouver |
|---|---|
| Choix des modèles (relationnel, documents, graphe) | `docs/choix_modeles.md`, tableau dans `docs/modele_neo4j.md` |
| Modélisation MongoDB, `$jsonSchema`, index uniques | `mongo/schemas.js`, `docs/modele_mongo.md` |
| Modélisation Neo4j, contraintes et index | `neo4j/constraints.cypher`, `docs/modele_neo4j.md` |
| Volumes (1 000 documents, 500 nœuds, 1 500 relations) | 2 551 documents, 515 nœuds, 4 189 relations |
| Données synthétiques, import JSON | `data/generate_data.py`, `src/import_mongo.py` |
| Synchronisation rejouable avec `MERGE` | `src/sync_mongo_to_neo4j.py` |
| 8 requêtes MongoDB dont 3 pipelines (`$group`, `$lookup`, `$unwind`, `$facet`) | `mongo/queries.js` (Q5 à Q8 sont des pipelines) |
| 10 requêtes Cypher documentées (longueur variable, `OPTIONAL MATCH`, `COLLECT`, `UNWIND`) | `neo4j/queries.cypher` |
| 2 algorithmes de graphes comparés | `src/algorithms.py` (Dijkstra et Yen, betweenness et degré), `neo4j/gds.cypher` (comparaison GDS) |
| Performance `explain` et `PROFILE` avant et après index | `docs/performance.md`, `mongo/indexes.js` |
| Application Python connectée aux deux bases | `src/`, `app/` |
| Interface interactive | `app/` (Streamlit) |
| Validation et limites | `docs/evaluation.md` |

## Résultats principaux

- **Itinéraires** : de Casablanca à Agadir, le trajet le moins cher (1 217,8 MAD, 21,7 h) n'est pas le plus rapide (1 229,2 MAD, 15,7 h). Les résultats de Dijkstra (NetworkX) concordent avec la requête Cypher.
- **Sites critiques** : Kénitra et Settat arrivent en tête de la betweenness, avec les deux méthodes (NetworkX pondérée par le délai, GDS non pondérée). Kénitra est aussi le site dont la perte provoque le plus de détours (+27 % de coût en moyenne sur les paires touchées).
- **Résilience** : aucun site seul ne coupe le réseau. Six couples de sites le coupent, le plus grave étant Rabat + Kénitra (84 paires d'entrepôts perdues, 111 clients déconnectés).
- **Index** : MongoDB passe de 1 000 à 1 ou 7 documents examinés, Neo4j de 301 à 8 accès (clients par ville).

## Limites

- Données synthétiques : les résultats illustrent la méthode, pas un réseau réel.
- Réseau de 25 sites : les différences entre classements de centralité sont peu significatives statistiquement.
- Capacités des routes non utilisées dans les calculs, trafic supposé uniforme entre entrepôts.
- Avec 1 000 documents et 515 nœuds, les temps sont négligeables : seuls les documents examinés et les accès (db hits) sont significatifs.
- Le graphe Neo4j est un instantané : relancer la synchronisation après toute modification de MongoDB.

## Dépannage

| Problème | Solution |
|---|---|
| `port is already allocated` sur 27017 | Un MongoDB Windows occupe le port : l'arrêter (`net stop MongoDB` en administrateur) ou changer le port dans `docker-compose.yml` et `.env` |
| `Authentication failed` (MongoDB) | Le mot de passe de `MONGO_URI` diffère de `MONGO_ROOT_PASSWORD`. Corriger, puis `docker compose down -v` et `docker compose up -d` (les données sont recréées) |
| `KeyError: 'MONGO_URI'` | Le fichier `.env` est absent ou n'est pas à la racine |
| Neo4j inaccessible juste après le démarrage | Attendre 30 secondes |
| `streamlit` non reconnu | Utiliser `python -m streamlit run app/dashboard.py` |
| Streamlit bloqué sur « Stopping... » | Fermer l'onglet du navigateur, puis `Ctrl+C` une seconde fois |
