# Évaluation : validation des résultats et limites

## Validation croisée
| Vérification | Méthode A | Méthode B | Résultat |
|---|---|---|---|
| Itinéraire le moins cher Casablanca → Agadir | NetworkX (Dijkstra) : 1217,8 MAD | Cypher Q3 (chemins *1..5) | Identique |
| Itinéraire Casablanca → Marrakech sans Settat | NetworkX (simulation) : 945,8 MAD | Cypher (filtre none() sur les nœuds) | Même itinéraire (El Jadida, Benguerir) |
| Même trajet avec Settat | Dijkstra : 733,3 MAD | | Hausse de 29 % due à la rupture |
| Synchronisation rejouable | Exécution n°1 | Exécution n°2 | Mêmes nombres : 515 nœuds, 4 189 relations |

## Comparaison des centralités
| Mesure | Top 3 | Sites communs au top 10 |
|---|---|---|
| Betweenness NetworkX (pondérée délai) | Kénitra, Settat, Casablanca | 6 avec GDS |
| Betweenness GDS (non pondérée) | Kénitra, Settat, Casablanca | 6 avec NetworkX |
| Simulation de rupture (paires en surcoût) | Kénitra, Settat, Mohammedia | 6 avec NetworkX, 7 avec GDS |

- Kénitra et Settat sont critiques dans toutes les approches.
- La betweenness prédit l'impact réel de façon partielle (corrélation de rang 0,55).
- L'écart entre 6 et 7 sites communs avec la simulation n'est pas significatif sur 25 sites.

## Fragilités identifiées
- Aucun point d'articulation : la perte d'un site seul ne coupe jamais le réseau.
- Connectivité de 2 : il existe 6 couples de sites dont la perte simultanée coupe le réseau.
  Le plus grave est Rabat + Kénitra (84 paires d'entrepôts perdues, 111 clients déconnectés,
  19 orphelins). Kénitra et Fès figurent chacun dans 3 de ces 6 couples ; Kénitra apparaît dans les deux plus graves. Le couple de plateformes
  Taza + Guercif isole l'est du pays (52 paires, 50 clients déconnectés).
- Scénario régional (Casablanca, Settat, Mohammedia, Nouaceur) : 130 clients déconnectés, 40 orphelins.

## Limites
- Données synthétiques : les résultats illustrent la méthode, pas un réseau réel.
- Réseau de 25 sites : les différences entre classements sont peu significatives statistiquement.
- Capacités des routes non modélisées dans les chemins : un itinéraire de secours est supposé pouvoir absorber tout le trafic.
- Trafic supposé uniforme entre entrepôts : la demande réelle (commandes) n'est pas utilisée comme poids.
- Betweenness GDS non pondérée : elle ne distingue pas une route rapide d'une route lente.
- Mesures de performance sur 1 000 documents et 515 nœuds : les temps sont négligeables, seuls les
  accès (docs examinés, db hits) sont significatifs.
- Le taux de livraisons tardives (62 %) découle du générateur (décalage de −1 à +3 jours
  par rapport à la date promise) et ne reflète pas un comportement réel : il sert à
  valider la requête, pas à tirer une conclusion métier.