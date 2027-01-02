# Convergence groupée 04 — Makolo #522

Base exacte : `80a448d1cdd0316c1e06759bfa7f6f2eb093d94d` (groupe 03 publié). Ce commit consolide 21 chemins de quatre candidats indépendants, chacun enfant direct de la base, et 3 traces documentaires. Aucune ref déplacée par la préparation du groupe. Aucune fusion main ni mise en production. Les groupes précédents conservent leurs preuves propres ; cette qualification exacte reste à conduire.

| Tranche | SHA source | Chemins | Réalisation / preuve effective |
|---|---|---:|---|
| F06 | `51d5dda33d9d260ec5372e1df988ca5f7e4e3d2d` | 5 | UUID dossier d'abonnement, filtre owner en intersection, lookup factice AST 10/10 et compilation, quatre tests Django préparés. |
| G4 Creative/Media | `588765a263044257e275c5ca559a8437186e6ef0` | 8 | G4 N2 vers Studio contextualisé à Occurrence, upload/retrait owner et retour ; compilation/AST, test Django MT6 préparé, pas d'ORM exécuté. |
| Access | `a44c97469c55d6db7da4b8e1c92178cfbdae2df7` | 3 | Couverture contiguë propriétaire des deux relations, page manquante et vrai vide terminal, actualisation naturelle ; Flutter tests préparés, aucun SDK après redémarrage. |
| F09/F23 | `9336e055d417d3a6acb4b972cba149c411e09d08` | 5 | Rapprochement curation et sélection exacte/pagination stable, 105 entrées en 5 pages avec faux ORM/pagination, compilation ; trois tests Django préparés. |

## Qualification du lot à exécuter

- F06 : `operations.test_subscription_reference_lookup operations.test_subscription_catalog_usage operations.test_subscription_support_history operations.test_subscription_transition_decision`.
- G4 : `organizations.test_space_work_mt6` et tests Presentation Media concernés.
- F09 : `core.test_platform_curation_merge_continuation core.test_platform_web core.test_platform_curation_source_history`.
- Flutter depuis `mobile/` : `test/access_collection_screen_test.dart test/access_collection_local_first_test.dart test/access_local_first_day_j_test.dart` ; format et analyse.
- PostgreSQL/autorité/transactions et Web/recettes physiques selon périmètre de chaque dossier. Pas de preuve de test Django ou Flutter groupé au moment de cette préparation.

## Traçabilité

513 observations des registres conservées. 9 lignes de matrice enrichies sans changement des constats, indications ou états ; aucune nouvelle ligne, aucune validation physique. SP-MET-16 précise uniquement absence de modification des états/disponibilités, non correction de l'observation globale. F06 et F09/F23 restent dans les checkpoints Platform, pas d'ID Profile/Space artificiel. Les deux registres originaux et les précédents fichiers de preuves demeurent intacts. Aucun changement de workflow dans le groupe ; CI ciblée proposée séparément par l'orchestrateur.
