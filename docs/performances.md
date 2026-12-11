# Performance MongoDB : explain avant / après index

| Requête | Index créé | Plan avant | Docs examinés avant | Plan après | Docs examinés après |
|---|---|---|---|---|---|
| Commandes d'un client triées par date | `{customer_id:1, order_date:-1}` | SORT > COLLSCAN | 1000 | FETCH > IXSCAN | 1 |
| Commandes en retard d'un entrepôt | `{status:1, warehouse_id:1, order_date:-1}` | SORT > COLLSCAN | 1000 | FETCH > IXSCAN | 7 |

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