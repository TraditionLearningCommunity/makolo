# Qualification cumulée M26 + Discovery Map — 30 décembre 2026

Base exacte : 5ef95cfbd95fab069ed0dd5142520cc40c909f20.
Montage sans modification supplémentaire des candidats ca244ec57a775222e28b9d956f495d181c300ff0 (M26) et 9a9d1f8789068f3c7539c2932baa6fcd0a8e1099 (Map). 12 chemins distincts. Les sept chemins Dart ont les SHA de blob identiques aux deux candidats après test. Aucun chemin commun avec les 33 chemins du montage a816074b5d2505df7bbfd7838fd2818cec6ee713 (M21.2, M24, P51), comparaison GitHub depuis la même base ; cela ne constitue pas une qualification fonctionnelle de leur union.

Corrections conservées : débordement RenderFlex 222 px en petit écran avec texte x2 et clavier global ; repli carte publique si style cluster rejeté avec réception des annotations et rejet des clés d'une génération ancienne. Le contrôle lexical obsolète de onCircleTapped est remplacé par qualification de comportement avec SDK Dart MapLibre réel et plateforme native simulée, sans affaiblissement des droits. Le rapport M26 précédent conserve honnêtement son résultat initial 13/14 ; ce montage résout la cause lexicale, et qualifie indépendamment le correctif Guest. Les preuves red/green originales restent intactes.

Flutter 3.47.3, Dart 3.13.3; exécution locale isolée, CI=true, dépendances déjà résolues.
Commandes depuis mobile :
```sh
dart format --output=none --set-exit-if-changed lib test
flutter analyze --no-pub lib/platform/maps/public_discovery_points_map.dart lib/presentation/fields/search_filter_bar.dart test/discovery_search_keyboard_test.dart test/guest_router_test.dart test/discovery_shell_contract_test.dart test/discovery_map_interaction_test.dart test/support/maplibre_platform_fixture.dart
flutter test --no-pub --concurrency=1 --reporter=expanded test/discovery_search_keyboard_test.dart test/geo_autocomplete_field_test.dart test/discovery_map_interaction_test.dart test/discovery_shell_contract_test.dart test/discovery_map_clusters_test.dart test/discovery_map_pin_counts_test.dart test/map_runtime_test.dart test/discovery_compact_spatial_test.dart test/discovery_map_place_search_test.dart test/guest_router_test.dart
```

64/64 tests distincts, aucune erreur ni saut signalé (les quatre tests de shell sont comptés une seule fois). 688 fichiers à format inchangé, 7 fichiers ciblés analysés sans défaut, git diff --check 0. Rien dans main, aucun déploiement, aucune donnée réelle, aucune recette Samsung/TalkBack/native renderer/CI déclarée. Qualification R1 intégrale non acquise.

Extrait de sortie, chemins du checkout local normalisés :
```text
992a51167abe3b2dbcc0320ce0af0dd483294214
f14383d8a9b5d7343cbb632c43796d4d477ceb93
919383aaf0a216330bbcf1d630e5fa6fe2518756
4b369000769b916a29eee9910a4c0e2569349d82
86a2429eeb5f23258ec43481d3c2e8ddf5a647c7
e4729482df59ad928143c67770991a7434e255cf
a19f74ff9201bbc0d5e535c6223ecd5d2dc604cf
Formatted 688 files (0 changed) in 10.29 seconds.
Analyzing 7 items...                                            
No issues found! (ran in 47.0s)
00:00 +0: loading mobile/test/discovery_search_keyboard_test.dart
00:02 +1: mobile/test/discovery_search_keyboard_test.dart: 320.0dp text x2.0 Discovery filters keep focus under global keyboard insets
00:03 +2: mobile/test/discovery_search_keyboard_test.dart: 360.0dp text x1.0 Discovery filters keep focus under global keyboard insets
00:03 +3: mobile/test/discovery_search_keyboard_test.dart: 412.0dp text x1.0 Discovery filters keep focus under global keyboard insets
00:04 +4: loading mobile/test/geo_autocomplete_field_test.dart
00:07 +7: mobile/test/geo_autocomplete_field_test.dart: provider error leaves entry editable with honest fallback
00:08 +10: loading mobile/test/discovery_map_interaction_test.dart
00:09 +10: mobile/test/discovery_map_interaction_test.dart: clustered map clicks zoom, select one admitted point or offer real co-located choices
00:11 +11: mobile/test/discovery_map_interaction_test.dart: annotation circle tap survives native clustered-style refusal and does not double-select
00:12 +12: mobile/test/discovery_map_interaction_test.dart: public fallback annotations are bounded to the current admitted field
00:12 +13: loading mobile/test/discovery_shell_contract_test.dart
00:12 +17: loading mobile/test/discovery_map_clusters_test.dart
00:14 +21: loading mobile/test/discovery_map_pin_counts_test.dart
00:15 +23: loading mobile/test/map_runtime_test.dart
00:16 +23: mobile/test/map_runtime_test.dart: disabled maps expose an explicit fallback state
00:16 +25: loading mobile/test/discovery_compact_spatial_test.dart
00:17 +29: loading mobile/test/discovery_map_place_search_test.dart
00:21 +31: loading mobile/test/guest_router_test.dart
00:23 +31: mobile/test/guest_router_test.dart: public guest map fallback circles open only an explicit admitted co-located choice
00:38 +64: All tests passed!
```
