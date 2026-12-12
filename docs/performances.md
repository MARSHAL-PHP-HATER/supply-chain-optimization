# Performance MongoDB : explain avant / après index

| Requête                               | Index créé                                  | Plan avant      | Docs examinés avant | Plan après     | Docs examinés après |
| ------------------------------------- | ------------------------------------------- | --------------- | ------------------- | -------------- | ------------------- |
| Commandes d'un client triées par date | `{customer_id:1, order_date:-1}`            | SORT > COLLSCAN | 1000                | FETCH > IXSCAN | 1                   |
| Commandes en retard d'un entrepôt     | `{status:1, warehouse_id:1, order_date:-1}` | SORT > COLLSCAN | 1000                | FETCH > IXSCAN | 7                   |

## Analyse

- Sans index, MongoDB lit les 1 000 commandes (COLLSCAN) puis les trie en mémoire (SORT)
  pour n'en retourner que 1 ou 7.
- Avec l'index composé, il ne lit que les documents utiles : 1 000 → 1 (÷1000) et 1 000 → 7 (÷143).
  Le ratio docs examinés / docs retournés passe à 1, ce qui est l'optimum.
- L'étape SORT a disparu du plan : l'index est déjà trié par date, car les champs filtrés
  par égalité (customer_id, ou status et warehouse_id) précèdent le champ de tri (order_date).
- Limite : avec 1 000 documents, les temps (2 ms → 0 ou 1 ms) sont trop faibles pour être
  significatifs. Le gain réel se verrait sur des millions de documents, où un COLLSCAN
  coûterait plusieurs secondes.
- Coût des index : chaque index ralentit légèrement les écritures et occupe de l'espace disque.

# Performance Neo4j : PROFILE avant / après index

| Requête                              | Sans index (opérateur)   | DB hits sans index | Avec index (opérateur) | DB hits avec index |
| ------------------------------------ | ------------------------ | ------------------ | ---------------------- | ------------------ |
| Clients de la ville de Casablanca    | NodeByLabelScan + Filter | 301                | NodeIndexSeek          | 8               |
| Produits de la catégorie Alimentaire | NodeByLabelScan + Filter | 151                  | NodeIndexSeek          | 23                  |

## Analyse

- Sans index, Neo4j lit tous les nœuds du label (300 clients, 150 produits) puis filtre :
  301 et 151 db hits.
- Avec index, il accède directement aux nœuds concernés : les db hits passent de 301 à 8
  (÷ 38) pour les clients, et de 151 à 23 (÷ 6,5) pour les produits.
- Le gain dépend de la sélectivité de l'index : la ville de Casablanca ne correspond qu'à
  quelques clients (index très efficace), alors que la catégorie Alimentaire regroupe une
  part importante des produits (index moins discriminant).
- Les db hits avec index incluent aussi le parcours des relations vers les entrepôts,
  pas seulement la recherche dans l'index.
- Les contraintes d'unicité créent un index automatique (NodeUniqueIndexSeek), ce qui rend
  le point d'entrée d'un parcours en graphe immédiat.
- Limite : avec 515 nœuds, les temps sont négligeables. Le gain se mesure surtout en db hits
  et deviendrait déterminant sur des millions de nœuds.