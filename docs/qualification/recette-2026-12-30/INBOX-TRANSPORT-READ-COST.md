# Optimisation du coût de lecture de l'inbox Notification

Base exacte de travail : `2125bacc7b6d1827df86275a9047352e50bae06a`. Tranche indépendante d'optimisation accès données, propriétaire Notifications. Aucun schéma, contrat de réponse, droit, traitement d'envoi ou configuration externe modifié.

## Cause et intervention

Le selector `get_notifications_for_user` filtre par destinataire et préchargeait `deliveries` pour chaque Notification. La recherche de tous ses usages dans les sources Python et des consultations de deliveries dans les templates/serializer a vérifié qu'aucun des consommateurs de cette collection inbox ne consomme la relation. Le transport possède ses propres modèles et selectors, en particulier `get_due_deliveries` qui reste inchangé. La liste et le détail utilisent les faits Notification (lecture, catégorie, visuel, navigation) et les liens owner-domain, pas l'historique technique. Le préchargement matérialisait aussi un objet hors page dans la projection cursor (son témoin +1 légitime).

Suppression du préchargement par défaut **uniquement**, préservation du filtrage propriétaire. Les relations Activity/Journey nécessaires au visuel sont conservées. La collection continue de retourner un QuerySet exploitable normalement, y compris sa relation Delivery si un consommateur futur l'exige explicitement. Aucun nouveau cache ni suppression de données.

## Mesure avant/après sur vraies requêtes HTTP de test

25 notifications du destinataire, 1 notification d'un autre compte synthétique ; chaque notification possède 3 Delivery factices déjà SKIPPED. Aucun envoi, aucun appel fournisseur. Signal post_init local au test et déconnecté avec finally pour compter les objets matérialisés ; requêtes SQL capturées au terme de chaque appel, hors préparation/assertions.

| Entrée | Résultat | SQL RED→GREEN | Delivery matérialisées RED→GREEN |
|---|---|---:|---:|
| API première page | 15 résultats + continuation, 25/25 compteurs | 6→5 | 48→0 |
| API continuation | 10 résultats restants | 6→5 | 30→0 |
| API détail | 1 fait Notification | 4→3 | 3→0 |
| API marquer lu | état enregistré ; 24 non lues | 5→4 | 3→0 |
| Web inbox | 15 résultats et compteurs 25/25 | 7→6 | 45→0 |

Dans chaque appel, une requête sur la table Delivery devient zéro ; aucun chargement Delivery caché. Gain mesuré sur ces fixtures uniquement, pas estimation de latence production. Les tests vérifient d'abord statut HTTP, IDs, pagination sans pertes ni doublons, compteurs, visuel, isolation destinataire, no-store API et absence de destination technique du payload/rendu. Le test mark-read compare exhaustivement les 78 Delivery (id, notification_id, statut, destination, updated_at), inchangées après mutation ordinaire de lecture.

## Validation

Source selector, vues, modèles, serializer, pagination, template, tests de régression vérifiés hash Git exact sur la base. Exécution sur deux copies séparées de base SQLite de test synthétique (285 migrations enregistrées, aucun compte ni donnée réelle). Settings temporaire dérivé des settings du dépôt, seul TEST.NAME pointe fichier privé de test. Migrations ordinaires via runner keepdb ; pas d'attestation de migration depuis zéro.

- RED : 3 tests, 5 échecs de sous-cas attendus sur coût après toutes les assertions métier (0,905 s).
- GREEN : 22/22 (3 nouveaux, `notifications.tests`, `notifications.test_inbox_flow`), 3,400 s. Ces suites couvrent aussi l'envoi synthétique, la déduplication, les compteurs, deep links et refus normaux. System check sans erreur.
- SHA-256 journaux RED `dcae40068b63096f9d728b4b73e60404dfc922127d0df82f5fbd2d8ce036fe38`, GREEN `226176cc00644945c076f82f2190f9eb015779b2fc765e6b54534e3f57c0272e`.
- PostgreSQL, navigateur réel, appareil et transport fournisseur non exécutés. Le changement ne modifie ni décision métier ni chemin de traitement du transport.

Commandes :
```sh
python manage.py test notifications.test_inbox_read_cost --settings=qualification_settings --keepdb
python manage.py test notifications.test_inbox_read_cost notifications.tests notifications.test_inbox_flow --settings=qualification_settings --keepdb
```
