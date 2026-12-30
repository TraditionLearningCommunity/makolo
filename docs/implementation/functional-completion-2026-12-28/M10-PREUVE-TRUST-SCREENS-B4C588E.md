# M10 — Trust : qualification des widgets de consultation et révocation

Base détachée de réconciliation `b4c588effe039dd231ca8404b301bc41a561f6c0` (arbre `8f321ff19a5790d0f1b830c4e30d5e2bb098cb86`), candidat source `de91623f4cd6cc3d9c5a75d17d264ef34c73b79e`, unique blob `95f76770a1f8ffb1acef186edc8ff65a7a4d229d`.

## Reproduction et correction

Job 163374202475, run 52782272348 : cinq échecs de trust_resources_screen_test.dart. Trois causes initiales de timer Drift pendant le démontage d'un StreamBuilder (dont recherche avec remplacement de stream et détail) ; deux échecs en cascade `!inTest`. Le premier test a été rejoué isolément sur la base exacte : assertions fonctionnelles atteintes, puis `!timersPending` en fin de widget test, pile StreamQueryStore.markAsClosed. Code 1, résultat en 7 s.

Réutilisation du harness propriétaire PresentationHarness.testWithLocalStorage pour les cinq tests. Démontage systématique en finally, puis pump zéro avant les invariants. Ancien addTearDown de démontage exécuté trop tard et démontages manuels redondants remplacés par ce harness. Aucun changement de fixture, d'assertion, de seuil ou de comportement applicatif.

Contrat : [Trust and Quality](../../architecture/trust-quality.md), Proof fait atomique établi par Makolo, Credential attestation d'émetteur distincte ; état révoqué conservé et vérifiable dans ses conditions d'autorisation, sans réécriture historique. Les tests de révocation d'autorité d'accès restent distincts des tests de statut révoqué d'une attestation.

## Qualification exécutée

Flutter 3.47.3 / Dart 3.13.3, lock `78781cdbbde54f08185ccd9d1fbc737596ac269d`.

```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/trust_resources_screen_test.dart test/resource_resilience_checkpoint4_screen_test.dart test/resource_resilience_checkpoint4_sync_test.dart
dart format --output=none --set-exit-if-changed test/trust_resources_screen_test.dart
git diff --check
```

**20/20 PASS** en 34 s : 5 Trust, 7 résilience UI, 8 résilience Sync. Aucun échec, skip ou timeout. Cas préservés : preuves connues silencieuses en dégradation, refus owner retire le contenu, recherche, émetteur/statut/type distincts, partage public via owner, refus de détail retire capacités, réponses tardives ne ressuscitent pas ressources révoquées, pas de fausse collection vide, requêtes évitées sur détail frais. Format 1 fichier / 0 modifié, diff propre. Analyse statique séparée en cours lors de la rédaction, résultat non consigné.

Environnement synthétique, aucune collecte de données réelles ni publication, aucun mouvement de ref, aucune modification SQL ou runtime. Suite globale et qualification réelle Android non exécutées.
