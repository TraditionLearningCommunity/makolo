# Lot BDD 01 — acquisition Conversations Flutter : qualification et limite

Base distante #522 vérifiée : `539aebb1eccc6d5f0703c82e152c4fe26206de65`, arbre `82703f1158481ab26204c55a5d87611653added8`. Main lu sans modification : `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Candidat détaché test-only : `a0a41c0a64296ad83bb201f2b6cd772d7a5c8598`, blob `2404fe41678cef114cdedaa75c424f06e8eb012b`.

## Constat

- `mobile/lib/features/continuity/conversation_screens.dart` : le message de chargement impossible est un état d'acquisition bloquante sans projection exploitable. Il n'identifie pas un échec SQL.
- `conversation_repository.dart` : GET `api/v1/conversations/?limit=50`, parseur exige results (liste) et count (nombre), refuse viewer_profile_id incompatible lorsqu'il est fourni.
- `conversations/api_views.py` : la projection actuelle correspond à ces champs. Le code serveur de lecture n'est pas modifié dans cette tranche.
- `mobile/lib/network/makolo_api_client.dart` : délai de transport par défaut 15 s ; une mesure de 5–6 s ne démontre pas un dépassement, ni une réponse valide sur le téléphone.
- `sync/sync_engine.dart` : erreurs distinctes conservées dans SyncSources, projection locale préservée sur erreur de transport ; retrait sur refus autoritatif. Aucun allongement du timeout, aucune fausse projection vide, aucune exemption de Profile.

## Reproduction synthétique effectivement exécutée

Flutter 3.47.3 / Dart 3.13.3, lock inchangé `78781cdbbde54f08185ccd9d1fbc737596ac269d`. SQLite Drift en mémoire, REST simulé localement, aucun compte réel, aucun appel serveur réel dans les nouvelles sondes.

| Cas | Etat propriétaire constaté |
| --- | --- |
| Dio receiveTimeout simulé | timeout, aucune projection ou succès |
| HTTP 500 JSON top-level | api_error, aucune projection ou succès |
| HTTP 200 count chaîne (contrat invalide) | contract_error, aucune projection |
| HTTP 200 Profile B pour repository A | contract_error ; ni A ni B ne reçoit la projection |
| HTTP 200 valide Profile A après les erreurs | erreur effacée, succès daté, seul A stocke la projection |
| Réponse valide simulée après 6 secondes | chargement sémantique à 3 s, aucune erreur, ligne owner visible après réponse |

La simulation de lenteur utilise l'horloge Flutter de test, pas une mesure de performance matérielle/réseau. Le rejet et la réconciliation sont réels dans le runtime client. Les essais intermédiaires ont corrigé uniquement les attentes/fixtures de la sonde : normalisation du HTTP500 top-level vers api_error, portée lexicale d'un helper, label sémantique de MakoloLoadingState non rendu Text.

Commandes exécutées depuis mobile :

```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/conversation_mature_repository_test.dart
flutter analyze --no-pub test/conversation_mature_repository_test.dart
dart format --output=none --set-exit-if-changed test/conversation_mature_repository_test.dart
git diff --check
```

**27/27 PASS** (25 antérieurs + 2 nouvelles sondes), aucun skip, analyse sans issue, format 1 fichier / 0 changement et diff propre. Cas antérieurs : cache offline, révocation, erreur de première acquisition, indépendance invitations, recherche, permissions et transport privé. Suite globale et appareil Android réel non exécutés.

## Incident réel restant à isoler

L'affichage constaté sur le téléphone n'a pas été reproduit avec ses conditions ni ses données. **Cause réelle inconnue**, aucune correction runtime revendiquée. Les mesures SQL ne suffisent pas à départager délai transport, erreur HTTP, contrat JSON, identité de session, lecture/écriture locale, autre condition. Obtenir, pour la même tentative, heure, variante/SHA APK, type de session (pas d'identifiant), statut/latence serveur agrégés de GET Conversations, et, dans un build debug, uniquement lastErrorCode et présence de lastSuccessAt de `repository.readListSource()`. Le logger debug `makolo.network` expose déjà la phase de timeout, groupe de route et durée lorsque ce cas survient. Ne transmettre ni base locale, ni identifiants, ni token, ni URL complète, ni corps, ni conversation. Si ces observations ne sont pas accessibles, ne pas inventer la cause. Le travail backend indépendant peut continuer.

Aucun mouvement de branche, fusion, déploiement, base de production ou code applicatif modifié.
