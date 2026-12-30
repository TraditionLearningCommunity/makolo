# M24 / P50 — Isolation du Profile dans le Passeport mobile

Référence testée : `5ef95cfbd95fab069ed0dd5142520cc40c909f20` (PR #522), plus les six fichiers ci-dessous. Cette correction couvre P2D04 et les invariants de R1 pour le Passeport, pas l'ensemble du programme M24/M21 ni la porte R1 globale.

## Constats et correction

La tranche précédente P50 préserve les contrôles de confidentialité et le cycle de vie des dialogues. La maturation M24 a reproduit six régressions avec deux Profiles synthétiques A/B : lecture du mauvais compte depuis un éditeur obsolète, sauvegarde et changement d'identifiant sous le jeton du nouveau Profile, retour tardif GET ou PATCH contaminant le nouvel éditeur/contexte, envoi possible de la photo préalablement sélectionnée sous le nouvel acteur. Ce constat provient de l'exécution précédente, pas d'un nouveau rejeu rouge sur cette copie.

L'éditeur utilise un état distinct attaché aux instances propriétaires PersonalRepository/API/SyncEngine/DraftRepository. Les lectures, modifications et uploads Accounts portent l'identifiant du Profile attendu, contrôlé avant transport. Les callbacks tardifs cessent au démontage ou au retrait du propriétaire. Les overlays appartenant à l'éditeur obsolète sont retirés sans fermer les autres routes. Le cache et les brouillons de l'ancien Profile ne sont ni transférés ni artificiellement effacés. La qualification autoritative de ces données demeure du côté Accounts. La lecture hors connexion autorisée, les validations et les actions confirmées sont préservées.

L'option additive `expectedProfileId` sur `MakoloApiClient.upload` réutilise le contrôle de scope existant de `_authorized` ; aucun nouveau service ni changement de métier. Les deux doubles Mark acceptent désormais cette option sans modification des appels ni des comportements qu'ils vérifient. Un test transport supplémentaire vérifie qu'un upload périmé est refusé avant même l'accès au fichier (synthétique inexistant) et avant toute requête, en préservant B. Le test MIME avatar existant exerce aussi le cas positif avec A explicitement attendu.

## Qualification exécutée

- Checkout détaché, SHA exact, aucun déploiement ni accès aux comptes/bases réels. Flutter 3.47.3 (e8113bf456), Dart 3.13.3, moteur 06a2e2a110. Lockfile du dépôt inchangé. `CI=true` prévient la détection automatique du contexte cloud ; aucun accès aux métadonnées d'instance n'a été autorisé.
- `flutter pub get` réussi.
- `dart run build_runner build --delete-conflicting-outputs` terminé en 106 s (l'option historique a été annoncée ignorée par la version du builder ; 1 357 sorties, aucune sortie générée suivie dans Git).
- Formatter canonique `bash tool/dart_format.sh write`, puis `bash tool/dart_format.sh check` : 687 fichiers, 0 changement, chacun après génération.
- 65/65 tests Flutter dans les six suites ci-dessous, aucune erreur ni test ignoré signalé, 24 s dans le reporter. Cela inclut les 26 scénarios Passeport et les 39 contrôles API et Mark. Replay série séparé : 26/26, 19 s, sept nouveaux scénarios et 19 non-régressions P50. Les 26 du replay ne sont pas ajoutés au nombre de tests distincts.
- `flutter analyze --no-pub` des 8 fichiers ciblés : No issues found (38 s).
- `git diff --check` réussi ; aucun fichier hors périmètre modifié.

## Commandes de reproduction

Depuis `mobile/`, avec Flutter 3.47.3 / Dart 3.13.3 :

```sh
export CI=true BOT=true FLUTTER_SUPPRESS_ANALYTICS=true
flutter pub get
dart run build_runner build --delete-conflicting-outputs
bash tool/dart_format.sh write
bash tool/dart_format.sh check
flutter test --reporter expanded test/me_profile_scope_test.dart test/me_profile_privacy_test.dart test/me_secondary_offline_test.dart test/api_client_test.dart test/mark_recorded_audio_transcriber_test.dart test/mark_multimodal_intake_test.dart
flutter test --no-pub --concurrency=1 --reporter expanded test/me_profile_scope_test.dart test/me_profile_privacy_test.dart test/me_secondary_offline_test.dart
flutter analyze --no-pub lib/features/me/me_profile_screen.dart lib/network/makolo_api_client.dart test/me_profile_scope_test.dart test/me_profile_privacy_test.dart test/me_secondary_offline_test.dart test/api_client_test.dart test/mark_recorded_audio_transcriber_test.dart test/mark_multimodal_intake_test.dart
```

Journal : [qualification Flutter M24](preuves/M24/qualification.txt).

### Manifest exact des sources qualifiées

| Fichier | Blob SHA |
|---|---|
| `mobile/lib/features/me/me_profile_screen.dart` | `dc4a93cb2ac18400dbc6b9e93483dfd1598559d0` |
| `mobile/lib/network/makolo_api_client.dart` | `e36455980b9ad610f7a552aa2747739edd11659a` |
| `mobile/test/me_profile_scope_test.dart` | `ea2378eca7524e8af7a51450f930bb678cb15534` |
| `mobile/test/api_client_test.dart` | `55cbdae20b7b5b8531f8de3e2194ee2d71ae6384` |
| `mobile/test/mark_recorded_audio_transcriber_test.dart` | `fb1bcb08974f366f0dfac17911e46d742c2c683c` |
| `mobile/test/mark_multimodal_intake_test.dart` | `d24073857e191f13dbdfac1ef0b64b8e3aa211fd` |

## Limites et intégration

Pas de recette Samsung, d'analyse exhaustive de tous les écrans, de CI distante pour ce candidat ni de fusion/déploiement. Le changement de session de même identité, les recettes de réinstallation et les mécanismes de retrait de PushEndpoint appartiennent aux autres lots. La partie multipart du transport doit être réconciliée avec les travaux M21.2 sur logout et validée ensemble avant clôture R1. Aucun test n'a été désactivé ni affaibli.
