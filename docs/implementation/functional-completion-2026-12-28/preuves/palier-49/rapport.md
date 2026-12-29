# P49 — Connexions Profile et Space : continuité C7 et présentation sans fausse disponibilité

Périmètre : M10, achèvement fonctionnel autorisé. Base exacte [P48 81b747d](https://github.com/TraditionLearningCommunity/makolo/commit/81b747d6535cb51a33ec955d71ac184334cd84c5), PR #522. Main observé au démarrage : c08012ae7684350d9a1e5dec42bd58ffba17f9fc. Aucun lancement de pilote Makolo 2027, aucune nouvelle capacité Intelligence/IA, aucun changement d'autorité, d'API, de domaine, de migration ou de dépendance.

## Diagnostic vérifié

Le [job Mobile 162834512799](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620514524/job/162834512799) du parent documentaire 59f420b a reproduit les groupes C7 et Connexions : catalogue Space non monté lors de l'assertion, détails N3 navigués avant la fin de leur transition, message passif obsolète, faux échec de test de refresh, état absent et détail avec texte agrandi. Ce run a été annulé au plafond de durée ; il ne qualifie pas la suite entière.

La reproduction locale à P48 non modifié donne **0/2** : absent du DOM Flutter pour l'offre synthétique C7 Space à l'instant de l'assertion, puis présence effective du message « Dernier état connu. La gestion sera disponible après vérification. » dans Connexions Profile hors ligne. Ces deux observations correspondent exactement aux résultats CI. Le premier essai local a échoué à la compilation avant toute assertion sous pression mémoire de compilers concurrents ; il est distingué des défauts de tests et n'est pas compté.

Contrats relus : C3 (présentation Web/Flutter), C7 (continuité et autorité), A2 (Z16 et isolation), documentation UX du 11 novembre 2026 sur les messages passifs, AGENTS, runbook et plan directeur. Historique : [031c2e7](https://github.com/TraditionLearningCommunity/makolo/commit/031c2e7e4b9cccb29a1037e3b808a85a3e44af01) prescrit les parcours N2/N3 ; [9a22f3d](https://github.com/TraditionLearningCommunity/makolo/commit/9a22f3dc16209f635e2921f97508a8e904b473f0) interdit les actions quand l'autorité n'est pas confirmée ; [a9cb7f0](https://github.com/TraditionLearningCommunity/makolo/commit/a9cb7f0ffa401dad275b3f4a62f6fd840e1447f5) retire les explications techniques répétées sans masquer les conséquences.

| Défaut / écart | Correction et preuve |
|---|---|
| Fixture C7 Space, offre après acquisition owner | Attendre réellement le montage, scroller jusqu'à la clé N2, ouvrir N3 et vérifier l'absence de formulaire. Exactement deux GET, routes Z16 et catalogue du seul Space alpha ; aucune mutation. L'autre test C7 confirme que la réponse tardive de Space A ne remplace pas Space B. |
| Connexions Profile N3 | Attendre le vrai écran après la transition ; garder la séparation des scopes et secrets, les quatre états (désactivé, dégradé, indisponible, à vérifier), absence de gestion non confirmée et labels humains. Réutiliser PresentationHarness pour démonter les abonnés Drift même si une assertion échoue. |
| Message passif C3/C7 | Supprimer uniquement « Dernier état connu » ; conserver « La gestion de ces connexions nécessite une vérification. » si une capacité de gestion réelle existe mais est suspendue. Aucune promesse que la prochaine lecture accordera un droit ; aucun message de gestion ajouté aux services non gérables. Le détail reste accessible mais interdit la gestion lorsque l'owner n'est pas confirmé. |
| Refresh Z16 | Fixture initiale du test ne transmettait pas l'API à AppRuntime. L'acquisition Z16 initiale, son remplacement et son échec sont maintenant vérifiés avec le véritable transport synthétique, exactement trois lectures Z16 et un catalogue owner permis ; la gestion est réellement disponible après confirmation, puis fermée après échec ; aucune requête de mutation et snapshot inchangé. |
| Projection absente + grand texte | Vérifier l'indisponibilité explicite sans spinner indéfini, ni faux vide. Texte 1,6× et écran 1400×1000 dans le même MediaQuery pour liste et N3, vérifier détail humain et absence de gestion non autorisée et d'exception. |
| Contradiction « usable=true » et aucune capacité active | Un test Flutter de vocabulaire inchangé a exposé le faux badge « Connecté et disponible » malgré le détail « aucun usage ». Le probe Web a reproduit la même contradiction dans `interoperability/presentation.py`. Alignement minimal Web/Flutter sur C3 : en l'absence de capacité active, le libellé ne promet pas d'usage, même si le drapeau owner usable vaut true. Ce drapeau et les autres faits owner restent intacts ; aucune permission ou vérité locale inventée. Test Django étendu sur les deux valeurs de usable ; le test Flutter original n'a pas été modifié. |

## Reproduction et résultats

SDK officiel Flutter 3.47.3, Dart 3.13.3 (révision e8113bf), dépendances verrouillées sans changement du lockfile. `flutter pub get --enforce-lockfile` a réussi. Une première génération locale AOT a été interrompue par la pression mémoire (code 247, zéro sortie source). L'autre checkout isolé P50, au même SHA 81b747d, a exécuté la commande canonique `dart run build_runner build --delete-conflicting-outputs` et obtenu 1 353 sorties en 109 s. Les deux sources annotées étaient octet-identiques ; les deux fichiers générés ignorés reproduits et réutilisés ici ont SHA-256 30d4773a30b7064d06045be456b96033034b0f967398ff48b39a6291c340a800 et dcc5972313364761e18c88d4c4078b0c20381ad6cdf78d7173abfc721f1b2d8e. Le second essai de génération filtrée a été arrêté volontairement pour éviter la duplication. Aucun fichier généré ni cache n'est versionné.

Après la première correction, la suite ciblée a obtenu 11/13, deux échecs conservés : fixture refresh n'utilisant pas son API et contradiction du libellé sans capacité. La suite finale a obtenu **13/13 Flutter dans une seule exécution**, 0 échec, 0 skip dans ce périmètre (2 C7 Space, 9 Connexions Profile, 2 vocabulaire commun). Exécution du runner : 6 secondes. Le test explicitement consacré à la continuation Intelligence→Découvrir est conservé textuellement à l'octet près et n'est pas exécuté dans cette qualification bornée (IA hors mandat). Aucun test ni gate désactivé dans la CI.

```sh
cd mobile
flutter pub get --enforce-lockfile
dart run build_runner build --delete-conflicting-outputs
bash tool/dart_format.sh write
bash tool/dart_format.sh check
flutter test --no-pub --reporter expanded --concurrency 1 --timeout 20s \
  --name '^(?!personal Intelligence shows a real Discovery continuation).*' \
  test/c7_space_owner_continuity_test.dart \
  test/interoperability_screen_test.dart \
  test/space_connections_status_test.dart
flutter analyze --no-pub lib/features/interoperability/intelligence_connection_controls.dart \
  lib/features/interoperability/interoperability_presentation.dart \
  test/c7_space_owner_continuity_test.dart test/interoperability_screen_test.dart
```

Format canonique de 685 fichiers : 0 divergence au check. Analyse ciblée de 4 fichiers : aucun problème. `git diff --check` réussi.

Web : la classe existante `core.test_w8_personal_interoperability.C2InteroperabilityPresentationContractTests` atteint **3/3 PASS**, aucune base de données ouverte (SimpleTestCase), system check réussi. Configuration de test SQLite isolée, sans identifiants ni données réels. Le probe déterministe consomme le source immuable P48 et le source candidat, teste les deux valeurs de usable, montre les quatre observations et vérifie que le drapeau owner n'est jamais réécrit. Voir [transcription des exécutions](executions.txt).

## Périmètre des modifications et réserves

Les six fichiers sources/tests sont strictement disjoints des cinq tests P48, des travaux Q07, des travaux M21/M22 et de M29 :
- `mobile/test/c7_space_owner_continuity_test.dart`
- `mobile/test/interoperability_screen_test.dart`
- `mobile/lib/features/interoperability/intelligence_connection_controls.dart`
- `mobile/lib/features/interoperability/interoperability_presentation.dart`
- `interoperability/presentation.py`
- `core/test_w8_personal_interoperability.py`

Ne pas additionner les tests des différentes exécutions. Les 72 tests P48 ne sont pas rejoués inutilement. L'exécution générale Flutter/Django/PostgreSQL, les résiduels Intelligence hors phase, la sécurité supply chain, la recette Android/Keystore et les autres lots restent ouverts. Aucun service externe réel, credential, appareil physique, déploiement, fusion main ou distribution n'a été effectué. Le candidat doit être réconcilié sur le HEAD réel sans écraser les autres contributions ; il ne constitue pas une qualification générale de la PR.
