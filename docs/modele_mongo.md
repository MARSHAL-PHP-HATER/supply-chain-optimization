# Modèle MongoDB

Base `supply_chain`, 7 collections, 2 551 documents. Données synthétiques générées par `data/generate_data.py` (seed 42).

## Règle de décision : imbriquer ou référencer

- **On imbrique** ce qui est lu avec son parent, appartient à un seul parent et a une cardinalité bornée.
- **On référence** ce qui est partagé entre plusieurs documents, change indépendamment, ou croît sans limite.

## Les collections

| Collection | Documents | Identifiant métier (index unique) | Contenu imbriqué | Références |
|---|---|---|---|---|
| `orders` | 1 000 | `order_id` | `lines[]` (1 à 5 lignes), `shipping{}` | `customer_id`, `warehouse_id`, `lines[].sku` |
| `customers` | 300 | `customer_id` | `location` (GeoJSON) | `warehouse_id` |
| `suppliers` | 40 | `supplier_id` | `contacts[]` (1 à 3), `certifications[]` | `warehouse_ids[]` (2 à 4) |
| `inventory` | 900 | `(warehouse_id, sku)` | aucun | `warehouse_id`, `sku` |
| `products` | 150 | `sku` | aucun | `supplier_id` |
| `sites` | 25 | `site_id` | `location` (GeoJSON) | aucune |
| `routes` | 136 | `route_id` | aucun | `from_site`, `to_site` |

## Exemple de commande

```json
{
  "order_id": "ORD-00011",
  "customer_id": "CUS-0024",
  "warehouse_id": "WH-03",
  "order_date": "2026-07-29T02:00:00Z",
  "status": "delivered",
  "lines": [
    { "sku": "SKU-0040", "name": "Électronique Froid 40", "qty": 2,  "unit_price": 182.31 },
    { "sku": "SKU-0051", "name": "Automobile Cas 51",     "qty": 10, "unit_price": 682.05 }
  ],
  "total_amount": 7185.12,
  "shipping": { "mode": "road", "promised_date": "2026-08-03T02:00:00Z", "delivered_date": "2026-08-06T02:00:00Z" }
}
```

Les dates sont stockées en type `Date` (converties par `src/import_mongo.py`). Le champ `delivered_date` n'existe que pour les commandes livrées.

## Justification des choix

### Imbriqué

- **`orders.lines`** : une ligne n'existe pas sans sa commande, on les lit toujours ensemble, et leur nombre est borné (1 à 5 dans les données, `maxItems: 20` dans le schéma). La ligne copie le prix unitaire et le nom du produit : la commande garde le prix réel de l'époque, même si le catalogue change ensuite.
- **`orders.shipping`** : informations propres à une commande, jamais interrogées seules.
- **`suppliers.contacts` et `certifications`** : appartiennent à un fournisseur, de quantité faible (1 à 3 contacts) et variable, ce qui est le cas typique d'un sous-document.

### Référencé

- **`customer_id` et `warehouse_id` dans `orders`** : un client passe de nombreuses commandes et un entrepôt en reçoit des centaines. Les copier dans chaque commande dupliquerait des données qui évoluent séparément.
- **`inventory` en collection propre** : le stock est mis à jour fréquemment et croît avec le nombre de produits. Imbriqué dans `sites` ou `products`, il produirait des documents qui grossissent sans limite. La clé composée `(warehouse_id, sku)` garantit un seul enregistrement par couple.
- **`products.supplier_id`** : un fournisseur est partagé par de nombreux produits.
- **`suppliers.warehouse_ids`** : tableau de références borné (2 à 4), c'est ce qui devient la relation `SUPPLIES` dans Neo4j.
- **`sites` et `routes`** : séparés car ils sont chargés tels quels dans le graphe (nœuds et relations `ROUTE_TO`).

## Contreparties acceptées

- **Redondance contrôlée** : `total_amount` est calculé à partir des lignes et stocké. La lecture est rapide, mais une modification de ligne obligerait à le recalculer. Les commandes de ce projet ne sont pas modifiées après création.
- **Pas de clé étrangère** : MongoDB ne vérifie pas qu'un `customer_id` existe. Le générateur garantit la cohérence, la base ne le garantit pas.
- **Nom du produit copié dans les lignes** : il peut différer du nom actuel du catalogue, ce qui est voulu pour l'historique.

## Intégrité

- **Validation `$jsonSchema`** (`validationLevel: strict`, `validationAction: error`) sur `customers`, `suppliers`, `orders` et `inventory` : champs obligatoires, formats d'identifiants (`^ORD-[0-9]{5}$`...), valeurs autorisées pour `status` et `segment`, bornes sur les montants et quantités. Un document invalide est refusé à l'insertion.
- **Index uniques** sur tous les identifiants métier, plus l'index composé sur `inventory`.
- Les collections `products`, `sites` et `routes` n'ont pas de schéma de validation : seul leur identifiant unique est contrôlé.

## Index de performance

| Index | Collection | Sert à | Mesure (`docs/performance.md`) |
|---|---|---|---|
| `{ customer_id: 1, order_date: -1 }` | `orders` | Commandes d'un client triées par date | 1 000 → 1 document examiné |
| `{ status: 1, warehouse_id: 1, order_date: -1 }` | `orders` | Commandes en retard d'un entrepôt (Q1) | 1 000 → 7 documents examinés |
| `{ location: "2dsphere" }` | `customers` | Clients proches d'un point (Q4) | Requis par `$near` |

Les index composés suivent la règle « égalité d'abord, tri ensuite », ce qui supprime aussi l'étape de tri en mémoire.

## Sauvegarde du modèle

Les schémas et index sont définis dans `mongo/schemas.js` et `mongo/indexes.js`. `import_mongo.py` recrée les collections : après chaque réimport, il faut rejouer ces deux scripts.