# F18/F22 — Réconciliation de la qualification de l'observation des notifications

Le test central `core.test_platform_notification_observation.PlatformNotificationObservationTests.test_live_owner_states_and_same_population_route_to_existing_incident` a échoué sur le SHA `5f9098c01b16fba9f6e326faf8e11b8135e1efde` : `dispatch_delivery(accepted.pk)` renvoyait `ignored` au lieu de `sent`.

## Cause

La fixture Platform créait un message ordinaire avec le couple `NotificationKind.SYSTEM / NotificationCategory.SYSTEM`. Le propriétaire Notifications impose toutefois que les informations ordinaires non significatives restent dans le centre interne et ne provoquent pas d'interruption externe. `create_notification` crée donc une livraison `SKIPPED`, et `_claim_delivery` refuse normalement de réclamer autre chose qu'une livraison `QUEUED`. Le résultat `ignored` est correct; il ne s'agit pas d'une panne du transport. Ce comportement est attesté par le test owner historique `notifications.test_push.PushDeliveryTests.test_ordinary_information_does_not_interrupt`. Le contrat C06 (`docs/ux/makolo-2027/10-MATRICE-DECISIONS.csv`) demande de ne pas intervenir si tout se déroule normalement, et `docs/architecture/notifications.md` maintient le centre interne comme vérité et les préférences comme contrôle des canaux externes.

Correction de fixture uniquement, commit détaché `eb8b9a9213222eadafb06045910ab0f44294013f`, parent `32b442afad4d604b2a214521ca6f77f67755f36e` : un signal de sécurité significatif (SYSTEM/SECURITY, scénario déjà utilisé par les tests owner), préférences push/sécurité vraies et heures calmes désactivées explicitement pour le destinataire synthétique; assertion QUEUED avant dispatch. Toutes les assertions de livraison et d'agrégats, confidentialité, autorité, incident et absence de mutation des livraisons par Platform restent présentes.

Ajout d'un test distinct : information ordinaire SYSTEM/SYSTEM créée SKIPPED, dispatch ignoré, transport mock non appelé, notification interne toujours présente, observation de l'agrégat skipped=1. Aucun changement de code applicatif, permissions, consentements, fournisseur, livraison réelle ni migration.

## Qualification effectuée

Django SQLite, environnement test local, commande de labels équivalente :

```bash
python manage.py test core.test_platform_notification_observation notifications.test_push notifications.test_m9b_delivery_resilience --verbosity 2 --noinput
```

Exécutée via un loader temporaire en mémoire pour injecter la fixture corrigée dans la copie de qualification en lecture seule; logging de fichier désactivé pour cette exécution seulement. Les quatre blobs de référence du test et du propriétaire ont été comparés byte à byte avec les SHA exacts 5f9098c et 32b442a :

| Fichier | Blob exact avant modification |
|---|---|
| core/test_platform_notification_observation.py | 47e03da4d4066cd3a0e08f2efbcea8a3d406fcd9 |
| notifications/services.py | 6c837eb31830e62241343cccf7af955f5ec9ca4d |
| notifications/test_push.py | aef21a97f8c103ebae83821673b7d04d390cbe2b |
| accounts/models.py | 0ad1f1da9c7ae890795b5d31024efefa184cf8bd |

Le blob candidat est `dbc37b040ccb851e5268006b9021f6b79d6adafc`, relu sur le commit détaché. La copie de qualification comporte d'autres deltas indépendants (documentation, Flutter, commande de données de recette Discovery, test Work non sélectionné); elle n'est pas présentée comme une qualification intégrale bit-à-bit de 32b. Les migrations SQLite ont été appliquées réellement.

Résultat réel du 2 janvier 2027 : **27/27 PASS**, 0 échec, 0 erreur, 0 ignoré, 3.321 s pour les tests hors migrations; system check 0. Le test rouge central et le nouveau cas négatif passent; livraison réelle jamais effectuée, mocks uniquement. PostgreSQL et CI globale à exécuter sur le SHA intégré définitif; aucune réception physique ou FCM réelle revendiquée.
