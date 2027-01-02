# M10 — Qualification Space : acteur, cumul et inventaire

Base distante PR #522 `c3618a4ca8f3113c306995526efcd4940498daf7`, arbre `b249fcbc93aa85dbfb66a6e723621eb2fef8dabc`. Job CI historique 163374202475, run 52782272348 : 1585 PASS, 25 FAIL dont neuf de cette cohorte. Source candidate détachée `fdc59c0b3cd758c7816319ad7e5360bdd723ab43`.

## Preuves

Les trois fichiers de tests reproduisent exactement les neuf échecs au HEAD ci-dessus : 10 PASS / 9 FAIL constatés avant arrêt du teardown résiduel. Rejeu du premier correctif 19/19 PASS. Renforcement du scénario inventaire confirmé/invalidation : import initial incomplet de l'opérateur Drift, corrigé sans modification runtime ; dernier rejeu 19/19 PASS (19 s), aucun skip.

- Contrat propriétaire : [Recette Space du 09-11-2026](../space-context-cumulative-mandates-recette-2026-11-09.md). La barre de contexte et le filtre global exclusif ont été retirés volontairement, les mandats doivent rester cumulatifs. Quatre familles d'assertions anciennes réconciliées : avatar de l'acteur, changement A → B, grand texte, perspective historique. Le test du filtre démontre maintenant la non-sélection exclusive même par appel legacy du contrôleur ; l'identité demeure inchangée. Aucun changement de contrôle d'autorité.
- Picker acteur : un inventaire vide sans provenance owner ne montrait aucun état, indistinct d'une absence confirmée. Correction de présentation locale dans actor_selector, sans action ni octroi de droits. Le même test vérifie état inconnu → vide confirmé → invalidation, toujours acteur personnel ; le cas de sélection offline sans preuve refuse effectivement. Le texte d'échec correspond à la conséquence métier, et non à une explication réseau.
- Mark / Avatar : la fiche indique séparément l'Espace actif et le compte connecté ; l'avatar n'est pas une nouvelle identité humaine.
- Space Now rekey : le test isolé ne possédait pas de Material parent, contrairement à AppShell. Ajout du Scaffold de composition dans la fixture, sans modification de Now ; les assertions A→B et suppression A restent.
- Avatar : le timer Drift zéro de fermeture du stream était encore pendante après démontage de testWidgets. Pump(Duration.zero) du harness, pas d'augmentation de timeout ni suppression des assertions.

## Qualification

Flutter 3.47.3 / Dart 3.13.3 ; lock inchangé `78781cdbbde54f08185ccd9d1fbc737596ac269d`.

```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/space_actor_shell_test.dart test/space_foundation_stabilization_test.dart test/avatar_actor_context_test.dart
dart format --output=none --set-exit-if-changed lib/navigation/actor_selector.dart test/avatar_actor_context_test.dart test/space_actor_shell_test.dart test/space_foundation_stabilization_test.dart
git diff --check
```

19 PASS, 0 échec, 0 skip ; format 4 fichiers / 0 modifié, diff propre. Analyse statique séparée lancée, résultat non consigné au moment de ce document. Suite globale et qualification réelle Android non exécutées. Les 16 autres échecs du run historique (Journey, Trust et autres) ne sont pas déclarés résolus. Aucun mouvement de ref, aucune donnée réelle ni déploiement.
