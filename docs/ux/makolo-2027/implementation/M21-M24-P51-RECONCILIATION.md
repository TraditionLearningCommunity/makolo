# Réconciliation locale M21.2 + M24 + P51

Base PR #522 : `5ef95cfbd95fab069ed0dd5142520cc40c909f20`.

Objets candidats (avant cette qualification) : M21.2 `11b39ca692c7771b92e48288b4d658424146cece`, M24 `c31ae503b4de6996d095cdf521aec31322354b03`, P51 `2c8e63ef242191a92cf2ac93385876f29604a5ff`. Montage exact `28fd8015357e14a51a3ed63cbc09bf3f53e0e0b5`, arbre `5e511768590134593453224ec1ca131cd5a5b51c`, 31 chemins distincts. Aucune modification applicative additionnelle ni adaptation de mocks nécessaire pour fusionner les deltas : seul le fichier API commun a été combiné de manière additive. Le blob `d4d2c6efd31b2641377eb949df894e32ca37c028` conserve le contrat M24 `expectedProfileId` sur upload multipart et le contrat M21.2 de lignée de session et reçu de génération conditionnel. L'intégralité des 31 blobs a été comparée aux fichiers locaux (0 divergence).

## Qualification locale commune

Flutter 3.47.3 / Dart 3.13.3 (SDK existant). Checkout de recette indépendant; données et transport synthétiques. `flutter pub get --offline --enforce-lockfile` réussi, lockfile intact (blob historique `78781cdbbde54f08185ccd9d1fbc737596ac269d`). Codegen incrémental : 38 s, 749 sorties locales. `flutter analyze --no-pub` ciblé 21 fichiers, aucune anomalie (31 s). `dart format --output=none --set-exit-if-changed` 21 fichiers, zéro changement.

Le premier runner unique 13 suites a exécuté 76 tests verts puis s'est figé au chargement de me_secondary_offline_test.dart sans verdict terminal; il a été interrompu (aucun échec comportemental observé, aucune prétention de suite verte). Pour limiter le problème du compilateur résident, mêmes fichiers, mêmes blobs, trois processus séparés ont été utilisés. Le fichier API commun n'est testé qu'une fois dans le total dédupliqué. Aucun test supprimé, contourné ou affaibli.

Commandes, depuis mobile/ (même checkout) :

```sh
export CI=true BOT=true FLUTTER_SUPPRESS_ANALYTICS=true
flutter pub get --offline --enforce-lockfile
dart run build_runner build --delete-conflicting-outputs
flutter test --no-pub --timeout 30s --reporter expanded --concurrency 1 \
 test/account_logout_scope_test.dart test/account_session_test.dart test/api_client_test.dart \
 test/backend_storage_binding_test.dart test/c6_push_device_controls_test.dart test/runtime_replacement_test.dart
flutter test --no-pub --timeout 30s --reporter expanded --concurrency 1 \
 test/me_profile_scope_test.dart test/me_profile_privacy_test.dart test/me_secondary_offline_test.dart \
 test/mark_recorded_audio_transcriber_test.dart test/mark_multimodal_intake_test.dart
flutter test --no-pub --timeout 30s --reporter expanded --concurrency 1 \
 test/discovery_stage08_local_first_test.dart test/resource_sharing_checkpoint3_test.dart
```

La qualification backend M21.2 précédente (26/26 PostgreSQL 16.2, 24 exécutés SQLite +2 skips PG-only) demeure attachée aux **mêmes six blobs backend**; elle n'est pas comptée comme une nouvelle exécution dans ce montage. M24 et P51 ne changent ni les APIs Django ni les migrations.

## Compatibilité statique M21.2 + Q07

Q07 objet `661498c2263598bc562e1cfd774542a3261d2c30`. Les 21 chemins du delta Q07 sont disjoints des 31 chemins de ce montage. La copie de contrôle backend séparée, constituée du commit de référence, des 6 blobs backend M21.2 et des 7 sources Python Q07 exactes, a démarré Django. Réellement vérifiés : `MigrationLoader(None).detect_conflicts() == {}`, comptes feuilles accounts.0016_account_merge_interest_choice et notifications.0006_push_endpoint_registration_generation, `manage.py check` (0 problème), `manage.py makemigrations --check --dry-run --noinput` : No changes detected. Aucune nouvelle migration créée et aucune écriture de données. Ce contrôle du graphe **n'est pas** une migration appliquée ou une réexécution des tests Q07 combinés; les qualifications propres Q07 restent dans son dossier. Q07 n'est pas incorporé à cet arbre M21.2/M24/P51.

## Portée, portes et limites

Cette réconciliation cible les fichiers et parcours autorisés : fermeture locale et génération push, périmètre de l'éditeur Passeport et upload multipart, coalescence Discovery et export Resource. Les contraintes de sécurité, notamment scopes et droits owner, sont conservées. Les possibilités de suppression distante restent conditionnelles à la réception observée et à la disponibilité réseau; voir [limites M21.2](M21-2-LOGOUT-GENERATION.md). Aucune qualification réelle Samsung/Android, Firebase/FCM, serveur de production, CI distante ou suite globale. Pas de modification de main, PR/ref, Vercel, APK, données ou comptes réels. Ne pas assimiler cette preuve à la fermeture R1 ou à une autorisation de merge/déploiement.

**Verdict final : 111/111 tests distincts Flutter PASS (63 + 42 + 6, respectivement 12 s, 16 s et 4 s de reporter), zéro échec ni skip, 21 fichiers analysés sans anomalie et 21 sans changement au formatage.** Les 31 SHA exacts ont été revérifiés après les tests, zéro divergence. Montage local qualifié pour intégration contrôlée sous les autres portes du programme; aucune publication de branche effectuée par cette qualification.
