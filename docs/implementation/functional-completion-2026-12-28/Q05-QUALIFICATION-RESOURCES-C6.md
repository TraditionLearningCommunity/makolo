# Q05 / R07 — Qualification ciblée des Ressources Space

Base locale `29f18bd918bafe2636c290446d151527fdcb4f0c`, PR #522. Contrat Nous enrichi du 3 novembre, §3.2, et noyau local mobile : documents, médias, modèles, thèmes, titres émis ou reçus restent composés par propriétaires distincts avec leur autorité. Aucun changement des routes, permissions, API, données, renderer ou service métier.

## Causes des échecs de recette

1. Le test du hub exigeait simultanément six widgets `ResourceHubEntry` montés à 800 × 600. Le `ListView` partagé construit les lignes de manière paresseuse : cinq étaient montées, la sixième était accessible par défilement. Le modèle de présentation contenait bien six entrées. L'assertion est remplacée par le contrôle exact des six intitulés ordonnés, des compteurs attendus et des handoffs non nuls, puis un défilement effectif vers chaque widget. Les contrôles de non-affichage des zéros, de non-duplication du Passeport et de présence du geste d'actualisation demeurent.
2. Après franchissement des assertions, un timer zero-duration de `StreamQueryStore.markAsClosed` (Drift) restait actif au moment où Flutter vérifiait la fin du test. Les cinq scénarios démontaient les widgets via `pumpWidget` sans attendre la vidange des abonnements. Ils exécutent désormais `pumpAndSettle` après ce démontage, avant la fermeture de la base mémoire en teardown. Aucune assertion de sécurité, d'intégrité ou de comportement n'est supprimée.

## Exécution effective

SDK Flutter, récupération offline des dépendances réussie, fichiers générés Drift/JSON issus du lot Live sans modification du schéma. Exécution finale séquentielle :

```sh
flutter test --no-pub --concurrency=1 --reporter expanded test/c6_space_documents_composition_test.dart
```

**5/5 réussites, rc=0**, notamment :

- six territoires du hub Nous et contrôle de leur rendu sous défilement ;
- action réelle de consultation de détail dans une famille et information de provenance ;
- version de document et présentation commune sans duplication ;
- conservation de la lecture antérieure en cas de panne, retrait des contenus sur refus 403 ou changement d'acteur ;
- distinction entre liste vide établie et liste ancienne après actualisation échouée.

`dart format` et `git diff --check` réussis. Tests widget/projection/continuité sur SDK réel, pas une recette Android sur appareil ou une qualification de stockage physique. Aucun déploiement, aucune IA.
