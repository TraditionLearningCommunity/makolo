# Q06/Q08 — Continuité personnelle et synchronisation, palier 12

Base e5149c9. Le groupe History, Journey historique, Sync, Outbox et Conversation local delivery n'avait pas de preuve d'exécution complète récente dans les manifestes locaux. Les suites Access, Passport, Notification et Conversation Exchange précédemment qualifiées ne sont pas relancées sans cause.

## Correction fonctionnelle et de sécurité

Le `SyncEngine` dispose d'un Profile exact et d'un ProfileStore correspondant. Il demandait pourtant les acquisitions propriétaires via `api.get(source.path)`, sans transmettre ce Profile au contrôle de session déjà implémenté dans MakoloApiClient. Idem pour la recherche directe History. Une opération de l'ancien runtime au moment du changement d'identité pouvait donc utiliser un token du nouveau Profile ; les tombstones et les gardes de génération restent nécessaires mais ne remplacent pas cette vérification de transport.

Les acquisitions Sync et la recherche History transmettent désormais `expectedProfileId: profileId`. Le refus de transport par annulation de scope n'est ni un refus d'autorité propriétaire, ni une panne réseau, et ne modifie pas l'ancien cache. Le repository History vérifie également la cohérence Profile, Store, base et moteur éventuel. Les 403/404 réels gardent leur traitement spécifique et les protections contre la réhydratation de faits révoqués. Deux tests host valident que l'ancien Profile ne déclenche aucune requête avec la session du nouveau Profile, que les données antérieures restent intactes et qu'un repository mal composé est refusé. Pas de nouvelle API, autorité, logique d'intelligence ni donnée réelle.

## Qualification des tests historiques

- History : la fixture widget n'initialisait pas les dates françaises. Elle attendait deux messages techniques de cache retirés par le contrat d'expérience silencieuse. La recette vérifie désormais les faits connus (titre, état, résultat réellement issu du cache de recherche exact), l'absence de message technique redondant, le panneau du fait historique et son ouverture volontaire vers le détail propriétaire exact. Les tests de séparation query/type/Profile et reprise des pages restent inchangés.
- Ressources (régression du moteur commun) : cinq tests attendaient que `refreshDetail` lève une exception HTTP ; le contrat courant enregistre les 403/404 dans l'état source propriétaire et retourne sans prétendre que la donnée est accessible. Les assertions vérifient maintenant l'état `ownerDenied` et le code exact `permission_denied` ou `not_found`. Les assertions substantielles de suppression sélective, de préservation des éléments indépendants, de tombstones et d'anti-résurrection (y compris les préviews Moi) sont conservées et désormais effectivement exécutées. Aucun changement métier Ressources.

## Preuves bornées

Flutter 3.47.3/Dart 3.13.3, packages offline, fichiers générés existants. `flutter test --no-pub --concurrency=1 -r expanded` :

| Fichier | Résultat |
|---|---:|
| history_local_first_test | 4/4 |
| journey_history_projection_test | 3/3 |
| lf5_sync_reconciliation_test | 6/6 |
| outbox_processor_test | 16/16 |
| sync_engine_test | 14/14 |
| conversation_local_delivery_test | 9/9 |
| occurrence_sync_revocation_l6_test | 5/5 |
| resource_resilience_checkpoint4_sync_test | 8/8 |

65 scénarios distincts réussis, sans recompter les reprises. Première série : 49/50. Deuxième : History/Sync/LF5/Occurrence 29/29 et cinq échecs de contrat d'exception des tests Ressources. Dernière exécution Ressources : 8/8. L'analyse ciblée des fichiers modifiés ne révèle pas d'anomalie. Les tests couvrent aussi l'idempotence des mutations Conversation, les reçus incomplets, les médias staged préservés et l'absence de dispatch en mauvais Profile. La réconciliation, les révocations, l'absence d'overwrite de données anciennes et l'isolement des Spaces sont vérifiés avec SQLite/transport synthétiques. Ceci ne valide pas l'ensemble des appels directs de tous les repositories, l'appareil Android, le serveur PostgreSQL réel ou les services externes. Ne pas extrapoler ce groupe de tests à la certification globale.
