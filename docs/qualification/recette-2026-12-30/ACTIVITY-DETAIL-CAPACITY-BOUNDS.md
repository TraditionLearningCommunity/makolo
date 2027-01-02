# Activity/Occurrence detail: projection SQL bornée

Base : `2125bacc7b6d1827df86275a9047352e50bae06a`. Tranche indépendante de qualification Z12/Q08 et optimisation des accès aux données, sans modification des modèles, migrations, autorisations, réservations ou résultats d'Availability. Contrats : `docs/architecture/z12-projection-performance-stability.md`, `docs/architecture/commerce-capacity.md`. Le code initial des vues, selectors Capacity et tests Z5/Z12 est vérifié par hash Git identique aux blobs de la base. Copie locale de travail isolée, pas de base réelle.

## Cause et correction

Le détail Activity renvoyait déjà une fenêtre de 50 dates avec une date supplémentaire pour has_more. Avant cette seconde lecture bornée, un préchargement sur Activity matérialisait toute la collection Occurrence et ses lieux. La seconde requête chargeait à nouveau les lieux alors que le résumé de date n'en fait pas usage : le détail Occurrence garde sa projection de lieu. L'ensemble des collections Capacity était également matérialisé avant filtrage Python de la fenêtre et des pools inactifs. Enfin, le fallback général d'une Occurrence sans pool propre matérialisait tous les pools de l'Activity.

La correction garde le selector propriétaire Capacity, applique les mêmes prédicats dans le SQL et supprime les jointures ORM non consommées par la forme plate du payload (IDs FK seulement). L'ordre propriétaire des pools reste inchangé. Le préchargement de toutes les dates et des lieux inutilisés est supprimé du détail Activity seulement. Le fallback demeure déclenché par l'absence de **tout** pool propre, y compris inactif : un pool propre inactif ne rend pas le pool général disponible. Calcul des disponibilités, agrégat des réservations, filtres de visibilité et fenêtre 50+1 inchangés. Aucun cache ajouté.

## Exécutions synthétiques

Les deux tests HTTP nouveaux vérifient les résultats métier avant le nombre d'objets ORM matérialisés (signal Django post_init isolé et déconnecté dans finally).

| Entrée | Charge | Payload attendu | RED | GREEN |
|---|---|---|---:|---:|
| Activity | 120 dates, 120 pools actifs, 120 inactifs et 1 général | 50 dates + has_more, 51 pools | 241 pools / 411 objets Occurrence | 51 pools / 51 objets Occurrence |
| Occurrence sans pool propre | 80 dates, 78 pools actifs d'autres dates + 1 inactif + 1 général | 1 général | 80 pools | 1 pool |
| Occurrence avec pool propre inactif | mêmes données | aucun pool, sans fallback | 1 pool propre | 1 pool propre |

Réductions mesurées : 78,8 % des objets CapacityPool et 87,6 % des objets Occurrence dans le premier témoin, 98,75 % des objets CapacityPool sur fallback. Ce sont des volumes matérialisés, pas des mesures de latence en production ni de lectures physiques disque. Le nombre de pools actifs par date/général n'est pas lui-même plafonné : aucune réduction arbitraire de la réponse.

Sur copies indépendantes d'une base SQLite de tests synthétiques conservée, quatre tables métier (Profile, Activity, Occurrence, CapacityPool) vides avant les tests ; 285 migrations enregistrées. Le test runner avec `--keepdb` utilise cette base privée et les migrations ordinaires. Les premières tentatives de migration depuis zéro ont été interrompues, sans résultat ; pas de revendication de validation depuis zéro.

- RED, code initial + nouveaux tests : 2/2 échecs attendus aux contrôles de matérialisation après vérifications de réponse ; 0,208 s pour 2 tests.
- GREEN : 25/25 (2 nouveaux tests + Z12 détail borné + suite Z5 détail). 5,768 s pour 25 tests. Les contrats existants couvrent notamment agrégation sold-out, date-only/lieu, permission, propriétaire et distinction de droit/credential ; aucun test existant changé. System check sans problème.
- Python compilation des 2 fichiers PASS. PostgreSQL, intégration navigateur/Flutter et production non exécutées ; aucun changement de schéma, de droit, d'action ou de décision métier.

Commandes (settings temporaire local dérivé de config.settings, seul DATABASES.default.TEST.NAME vers fichier synthétique) :

```sh
python manage.py test core.test_capacity_projection_bounds --settings=qualification_settings --keepdb
python manage.py test core.test_capacity_projection_bounds core.test_z12_projection_performance.Z12ProjectionPerformanceTests.test_activity_detail_occurrences_are_server_bounded core.test_z5_detail_api --settings=qualification_settings --keepdb
```
