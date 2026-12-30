# M10 — Qualification Journey Lot C : cycle de vie du harness

Base détachée de réconciliation `9cda1904614e383164f3b94c233beab2cd1009be` (arbre `31bdc184ad1f592331ef90cb798c95e66163c423`), candidat source `199cb898459b11e496a08a5fe7be693528a927d2`, unique blob `3d494e8d4cdd65ae225e96cd98655a4e5b20a797`.

## Reproduction et correction

Job 163374202475, run 52782272348 : six échecs du fichier journey_n3_lot_c_test.dart. Trois timeouts après dix minutes avec timer Drift de zéro créé dans StreamQueryStore.markAsClosed au démontage de StreamBuilder ; les trois cas suivants échouent par cascade `!inTest`. Les warnings Drift de bases multiples suivent ce teardown non achevé.

Reproduction isolée sur la base exacte : scénario « a terminal Journey has an outcome and no fabricated action » atteint les assertions puis échoue en fin de widget test, `!timersPending`, même pile Drift ; arrêté manuellement après échec constaté pour ne pas attendre la limite de dix minutes (code 130 de l'arrêt, pas un succès).

Correction uniquement test : les six appels testWidgets réutilisent PresentationHarness.testWithLocalStorage, déjà propriétaire dans support/presentation_harness.dart. Démontage explicite en finally, puis pump(Duration.zero) pour permettre la fermeture du stream avant vérification des invariants. Les trois tests purs sont inchangés. Toutes les assertions et fixtures métier sont conservées ; les différences de lignes supplémentaires résultent du formatage Dart. Aucun changement de Journey runtime ni SQL.

## Qualification exécutée

Flutter 3.47.3 / Dart 3.13.3, lock `78781cdbbde54f08185ccd9d1fbc737596ac269d`.

```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/journey_n3_lot_c_test.dart test/journey_reference_depth_test.dart test/journey_n3_composition_test.dart test/journey_time_presentation_test.dart
dart format --output=none --set-exit-if-changed test/journey_n3_lot_c_test.dart
git diff --check
```

**29/29 PASS** (34 s de suite) : 9 Lot C, 13 Reference/Depth, 1 N3 composition, 6 Time. Aucun échec, skip ou timeout. Cas de refus owner, distinction paiement/tentative, résultat Service externe, changement de Profile, layout compact/grand, sources et capacités owner, fuseaux et jours civils validés dans les conditions synthétiques. Format 1 fichier / 0 modifié, diff propre. Analyse statique séparée en cours au moment de ce document, résultat non consigné.

Les qualifications globales, appareil réel et la CI du composite ne sont pas exécutées ici. Aucun mouvement de ref, aucune donnée réelle, aucun déploiement.
