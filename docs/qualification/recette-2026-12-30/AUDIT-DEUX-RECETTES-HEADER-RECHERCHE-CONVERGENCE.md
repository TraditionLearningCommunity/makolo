# Contre-vérification combinée du header dynamique et de la recherche Découvrir

Base intégrale : [fcf7b2af](https://github.com/TraditionLearningCommunity/makolo/commit/fcf7b2af2f3911815c5b46210073c7c258a6c0f7).

Convergence détachée des changements [a831e35f](https://github.com/TraditionLearningCommunity/makolo/commit/a831e35f6430808e98012370ceb777b6e797d709) (pilote d'en-tête, [rapport](AUDIT-DEUX-RECETTES-HEADER.md)) et [89a77dca](https://github.com/TraditionLearningCommunity/makolo/commit/89a77dca671a8be87fe3b5f96b51317cb898c9d5) (rendu compact Search, [rapport](AUDIT-DEUX-RECETTES-RECHERCHE-DECOUVRIR.md)). Les blobs des deux lots sont repris à l'identique. Seul le scénario de navigation de recherche est renforcé dans ce correctif : retrait de l'élargissement temporaire à 412 × 915, désormais inutile.

**Parcours réel automatisé à 360 × 800 sans redimensionnement :** Now long → défilement → en-tête masqué/retour rapide → Découvrir long → même geste → commande Rechercher → écran secondaire Search réel → retour au même offset → changement d'acteur synthétique → reprise personnelle. Le résultat antérieur d'overflow Search à 360 × 800 n'est plus reproduit dans cette combinaison. L'activation d'un signal d'attention connu conserve les commandes.

**Qualification combinée** (Flutter 3.47.3 / Dart 3.13.3, codegen et verrou existants) : 46/46, aucun ignoré.

| Suite | Nombre |
|---|---:|
| app_shell_test | 20 |
| dynamic_header_navigation_test | 1 |
| discovery_search_layout_test | 2 |
| discovery_search_keyboard_test | 4 |
| space_actor_shell_test | 15 |
| discovery_shell_contract_test | 4 |

Analyse ciblée des quatre fichiers concernés : aucune anomalie. Format canonique 715 fichiers, zéro changement. Aucun changement supplémentaire du code applicatif. Tests sur données synthétiques isolées et transport simulé, aucun contact réel ni effet extérieur.

TR-R01 / TR-R02 / SP-DEC-05 : itinéraire commun renforcé dans la combinaison. Les scénarios physiques Samsung et l'ergonomie réelle sur les autres surfaces restent à qualifier ; SP-NOW-08 ne clôt pas la bannière de contexte collectif par ce seul résultat. Aucune mise à jour de branche, aucun déploiement.
