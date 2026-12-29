# Palier 48 — Flutter local : qualification des fixtures de ressources, routes et Conversations

Référence exacte : [c3c33cf](https://github.com/TraditionLearningCommunity/makolo/commit/c3c33cf9f619ae4e61590e455ecfde1544a48d92), PR #522. Code applicatif identique à P47 3a7132a (le delta est exclusivement l'étude documentaire Makolo 2027 II). Le périmètre reste la qualification fonctionnelle déjà autorisée et **aucune réalisation issue des études UX 2027**, aucun changement Flutter runtime/Django/API, dépendance, test ignoré, garde de sécurité, seuil CI, déploiement ou fusion.

## Résultat P47 de référence (GitHub Actions)

- [Django job 162774783588](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52603383814/job/162774783588) : 4 498 tests, 4 409 réussis, 86 ignorés, deux échecs et une erreur identiques du domaine Intelligence hors phase. Aucun test désactivé.
- [Mobile job 162774917403](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52603383660/job/162774917403) : 531 lignes de succès nommées, 527 libellés distincts, 18 groupes d'échec et sept délais de 10 minutes avant annulation (pas une suite complète ; ne pas comparer directement à P46 657 distincts). Les deux tests d'envoi repris en P47 réussissent ; les tests Reader repris ne sont pas observés dans ce log tronqué. 
- Six voies PostgreSQL principales, [Conversation PG](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52603383776), Web E2E, MT8 et APK DEV réussis. Security supply chain reste rouge (Pillow advisory déjà qualifié). La CI automatique attachée au commit documentaire c3c33cf était encore active au moment de la constitution de cette preuve ; ne pas la relancer ou annuler volontairement.

## Reproduction locale réelle (Linux, données synthétiques uniquement)

Installation isolée Flutter **3.47.3** (tag e8113bf45620cbeb8aff64947ee4c93e16adb4cf), Dart **3.13.3**, engine 06a2e2a110089dff50fe635cffd2a61e1b24fbcd, artefacts Linux, cache et HOME de qualification séparés. Aucun accès aux données de production. `flutter pub get --enforce-lockfile` réussi ; codegen canonique `dart run build_runner build --delete-conflicting-outputs` réussi, 1 353 outputs (générés ignorés dans Git, option dépréciée signalée), aucun changement de manifestes. D'abord une tentative de compilation avant codegen a échoué en raison des fichiers générés absents (environnement, non régression produit) ; la suite rouge a ensuite été réellement reproduite après codegen. 

| Référence | Observation réelle | Correction de l'instrument, non du produit |
|---|---|---|
| Resources hub et routes | Appels, compteurs, repères et assertions exécutés avant `!timersPending` Drift StreamQueryStore (fermeture à zéro durée). Après ce défaut, `!inTest` et timeouts en CI. | Réutiliser PresentationHarness déjà présent, démontage + pompe zéro durée. Ne supprimer aucun cas, contrôle ou attente owner. |
| Conversation détails | La tuile « Gérer les demandes d’entrée » n'est pas montée dans le viewport initial du ListView imbriqué ; un utilisateur peut défiler. | Faire réellement défiler la liste Paramètres jusqu'à la tuile et vérifier qu'elle est atteignable (`hitTestable`). |
| Passeport Space | `tester.pageBack()` cherche un bouton AppBar absent alors que le partage est une feuille modale. | Envoyer le vrai geste retour système, confirmer disparition du menu, préserver l'unique fetch propriétaire, puis vérifier changement d'acteur. |
| Documents (après réparation des timers) | Trois assertions historiques : absence locale de résultat ≠ absence owner ; tooltip PDF et sous-titre ont changé dans [c1fafcde](https://github.com/TraditionLearningCommunity/makolo/commit/c1fafcde63c2a169095f5355a22d591a29153206). | Vérifier explicitement les deux cas : cache sans preuve négative, puis nouvelle projection vide confirmée par le propriétaire. Confirmer le type et absence de capacités de téléchargement/partage dans un simple résumé. PDF : contrôler action affichée mais désactivée tant que source inconnue, activée uniquement après état owner atteignable, aucune promesse de rétention hors ligne. Aucune suppression de garde. |
| Conversations C1–C4 | Les préchargements mock HTTP + Drift dans le fake clock bloquent avant assertion. Quatre fixtures historiques avaient également des repères obsolètes, et la suite complète révélait d'autres. | Préparer via `tester.runAsync`, faire avancer le fake clock pour les requêtes déclenchées par geste et attendre la conséquence observable. Utiliser le PageStorageKey de la vraie chronologie. Dédupliquer les Points, vérifier identité tooltip/semantics et icônes de type depuis le commit [123fdd63](https://github.com/TraditionLearningCommunity/makolo/commit/123fdd63d1cfc81ca1906894467020ecdeefb288) (avatars et badges icon-only), vérifier pièce inline rattachée à son Point (nom et clé, pas au poll voisin), maintenir texte agrandi et thème sombre. |
| Conversations C3/C4, nouveau réexamen | Après les préchargements réconciliés, suite mature 20/25 et cinq échecs observés (éditeur Poll/Form dynamiques, action Form owner libellée Répondre, envoi cliqué avant frame/confirmation réelle, pagination Exchange). | Pas de suppression de scénario : deux options et une vraie question indexées, bouton owner « Répondre » ouvre l'ID attendu ; pompe après texte, échec explicite puis retry à même référence ; pagination réelle `before_sequence`, viewer_profile_id et scope dans la réponse, en-tête Profile et stockage exact vérifiés. |

Les réponses sont synthétiques et passent par les véritables composants et dépôts Flutter, pas un substitut de logique métier. Les essais initiaux explicitement interrompus à cause de la panne de timer ne sont pas comptés comme des suites complètes. Voir [diagnostic de baseline](baseline-extrait.txt), [suite intermédiaire négative](mature-intermediaire.txt) et [preuve finale](qualification-72.txt).

## Commandes exactes

Dans un checkout de cette révision avec SDK installé et caches de qualification isolés, depuis `mobile/` :

```sh
flutter pub get --enforce-lockfile
dart run build_runner build --delete-conflicting-outputs
flutter test --no-pub --reporter expanded --concurrency 1 \
  test/resources_screen_test.dart \
  test/resource_resilience_checkpoint4_screen_test.dart \
  test/conversation_details_screen_test.dart \
  test/space_passport_screen_test.dart \
  test/discovery_recognition_offline_test.dart \
  test/lot_3_conversation_feedback_test.dart \
  test/feature_root_routes_test.dart \
  test/conversation_mature_repository_test.dart \
  test/conversation_exchange_stream_test.dart
```

**Une seule exécution finale : 72/72 PASS, 9 fichiers, zéro échec/skip, 28 s rapportées par le runner de tests.** Décompte : Resources 8 ; resilience 7 ; Conversation details 4 ; Space Passport 1 ; Reader/Recognition 9 (dont réexécution des deux P47) ; Conversation feedback 2 (les deux P47) ; feature roots 4 ; Conversations mature 25 ; Exchange stream 12. Les 72 cas ne doivent pas être ajoutés aux compteurs des essais précédents ni à la CI. Les contrôles de révocation, séparation Profile, non-régression média sensible, idempotence/rejeu et absence de confirmation fictive ont été réellement exercés. 

Format des cinq fichiers modifiés et analyse ciblée, `git diff --check` : voir preuve [format-analyse.txt](format-analyse.txt). Aucun nouveau test ignoré, aucun changement des délais de CI ; les timeouts courts utilisés pour les diagnostics rouges étaient uniquement des limites d'exécution locales, pas des modifications de tests.

## Réserves

P47 et le run automatique post-étude restent représentatifs de la qualification générale exacte ; la réussite locale des neuf fichiers ne certifie pas tous les widgets/plateformes, iOS, Android matériel/Keystore, paiement réel, migration legacy, sécurité supply chain ni les résiduels Intelligence. Les groupes C7/Interoperability et tout autre groupe non exercé restent ouverts, sans réactiver l'IA. Publication du candidat sur la branche de travail **après** la clôture de la CI automatique c3c33cf pour éviter d'annuler une exécution déjà en cours. Aucun merge, aucun déploiement, aucun changement du dossier UX 2027.
