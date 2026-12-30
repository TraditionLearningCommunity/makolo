# M26 — Accessibilité de la feuille de filtres Discovery (D11/E08, V29/Q2E08)

Référence : `5ef95cfbd95fab069ed0dd5142520cc40c909f20` (PR #522). Tranche corrective ciblée, sans décision nouvelle de navigation, sans prétendre clôturer M26 ni les portes R1/R2/R3.

## Défaut effectivement reproduit

Le test existant `discovery_search_keyboard_test.dart` vérifiait une taille de clavier simulée dans le `home`, mais pas l'échelle de texte et l'inset du clavier propagés au niveau du Navigator et de la route modale. Avec le nouveau cas 320×568 dp, texte x2 au niveau du Navigator, l'ouverture de la feuille réelle a produit une exception Flutter : **RenderFlex overflow de 222 pixels en bas**. Le diagnostic désigne la Column de `search_filter_bar.dart:53` (hauteur contrainte 442 dp). L'ancien test reste passant. Le champ de recherche et les actions ne peuvent pas être considérés accessibles à cette taille.

## Correction

Conserver la feuille unique et les composants existants, partagés par Discovery personnel, Guest et Public Space. Les propriétaires conservent les critères, les callbacks et la logique métier. Aux contraintes de la petite fenêtre (hauteur totale <= 640 dp) ou à l'échelle utilisateur élevée (texte de référence 16 dp agrandi à au moins 24), replier la feuille en un seul défilement, sans altérer le texte. Le titre, le bouton fermer, les filtres puis les commandes restent dans leur ordre habituel. Les actions Effacer et Voir les résultats sont empilées uniquement pour le texte agrandi, afin d'éviter l'étroitesse et l'enroulement excessif du bouton.

Le choix de cette disposition se fonde sur la fenêtre complète et l'échelle utilisateur, **pas sur la hauteur transitoire après ouverture clavier**, pour conserver le même parent du formulaire et le focus de saisie lors de l'apparition du clavier. Le mode normal conserve l'en-tête et le pied d'action fixes, le panneau défilant. Les clés, libellés, contrôleurs, callbacks et fermeture de la route sont conservés. Aucun nouveau composant métier, API, dépendance, calcul métier ni permission.

Le seuil de petite fenêtre est un choix ergonomique limité à cette feuille, non une nouvelle charte globale. Une mesure sur les appareils physiques permettra d'en apprécier la pertinence hors des fixtures.

## Qualification locale exécutée

Flutter 3.47.3 / Dart 3.13.3, moteur 06a2e2a110, checkout isolé. Lockfile et dépendances non modifiés. Tests synthétiques ; pas de réseau métier, aucun compte réel.

- **4/4** tests de clavier Discovery (l'ancien plus 3 variantes : 320×568, x2, inset 320 ; 360×640, x1, inset 260 ; 412×915, x1, inset 300). Contrôle de l'échelle et inset effectivement vus dans la route, focus maintenu après changement global du clavier, sélection de suggestion, action de résultats visible et touchable au-dessus du clavier, effacement et séquence ouverture/fermeture vérifiés, aucun overflow.
- **6/6** GeoAutocomplete (non-régression des callbacks et recherche conventionnelle).
- **3/4** Discovery Shell contract. L'autre assertion statique, exigeant `onCircleTapped` dans le fichier `discovery_mature_view.dart` non modifié, échoue également sur le SHA intact. Ce défaut préexistant a été reproduit isolément ; aucune correction ni affaiblissement de ce test Map dans le présent lot. Le gate global reste non qualifié.
- Total combiné réel : **13 réussis, 1 échec préexistant**, aucun test ignoré signalé.
- Analyse ciblée des 2 fichiers : No issues found. Formatter canonique write/check, 686 fichiers / 0 changement. `git diff --check` réussi.

[Journal de preuve, extraits ciblés](preuves/M26/discovery-filters-qualification.txt).

## Reproduction

```sh
cd mobile
export CI=true BOT=true FLUTTER_SUPPRESS_ANALYTICS=true
flutter pub get
dart run build_runner build --delete-conflicting-outputs
bash tool/dart_format.sh write
bash tool/dart_format.sh check
flutter analyze --no-pub lib/presentation/fields/search_filter_bar.dart test/discovery_search_keyboard_test.dart
flutter test --no-pub --concurrency=1 --reporter expanded test/discovery_search_keyboard_test.dart test/discovery_shell_contract_test.dart test/geo_autocomplete_field_test.dart
```

Sources qualifiées :

- `mobile/lib/presentation/fields/search_filter_bar.dart` : `f14383d8a9b5d7343cbb632c43796d4d477ceb93`
- `mobile/test/discovery_search_keyboard_test.dart` : `919383aaf0a216330bbcf1d630e5fa6fe2518756`

## Limites et poursuite

La qualification Flutter prouve la correction dans les trois géométries de l'hôte de widgets, pas une certification de TalkBack, VoiceOver, contraste ou i18n. Les recettes Android réelles (grand texte, clavier, lecteur d'écran, thème clair/sombre) restent à effectuer suivant V29/Q2E08, et le défaut statique Map doit être examiné séparément en qualifiant le comportement réel. Aucune modification globale de la navigation, du système de design, du backend ni de la production. Aucun déploiement ni autorisation de fusion déduits.

