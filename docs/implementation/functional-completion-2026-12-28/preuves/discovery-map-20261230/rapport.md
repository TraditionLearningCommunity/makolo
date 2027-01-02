# Carte Discovery — qualification des interactions réelles et du secours Guest

Référence : `5ef95cfbd95fab069ed0dd5142520cc40c909f20`, PR #522. Suivi du contrôle adjacent échoué lors de M26. Contrats : [UX Discover §§41–42](../../../../architecture/ux-discover.md) (la carte projette les faits spatiaux du champ courant ; un point n'est pas nécessairement une possibilité) ; [audit Z3](../../../../architecture/z3-discovery-projection-audit.md) (même recherche, mêmes contraintes viewer, aucune donnée privée). Aucun changement métier.

## 1. Deux assertions statiques obsolètes, pas deux fonctionnalités perdues

- Au SHA intact, `discovery_shell_contract_test.dart` échoue sur l'assertion de présence textuelle de `onCircleTapped` dans `discovery_mature_view.dart`. La callback des annotations est désormais possédée par `DiscoveryMapController.onPinTapped` ; la carte principale utilise les couches GeoJSON natives et `MakoloMapView.featureTapsTriggersMapClick`.
- Une fois cette assertion de placement remplacée par la preuve comportementale, une deuxième assertion textuelle du même test est apparue : `: widget.query;` dans `public_discovery_map_screen.dart`. La carte publique requiert désormais le vrai index compact global : root de la requête (page 1, continuation retirée), tous les critères sont conservés, le retour transporte la requête originale. Cette évolution est conforme au champ complet et non à la page N1 seule.

Les deux assertions lexicales précises sont retirées, sans remplacer les chaînes par d'autres chaînes. Leur intention est vérifiée par des assertions comportementales à la frontière du SDK et du routeur. Les autres assertions du test restent inchangées.

## 2. Carte personnelle : comportement éprouvé sans modification runtime

Le vrai `DiscoverySpatialView`, `ConfiguredMakoloMapView`, `MakoloMapView`, widget et contrôleur **MapLibre Dart 0.27.1**, gestionnaires d'annotations et picker exécutent leur code normal. Seule la couche native `MapLibrePlatform` est remplacée par une fixture enregistrant les opérations ; les événements natifs simulés empruntent les callbacks du SDK.

- Le paramètre natif de remontée des clics de feature est réellement transmis.
- Un cluster retourne son niveau d'expansion (fixture id 17, zoom 14) ; le SDK reçoit le mouvement de caméra dans les bonnes coordonnées ; ni sélection ni navigation owner ne sont inventées.
- Un lieu isolé sélectionne précisément la possibilité admise et ouvre son N2. La seule sélection du lieu ne crée pas une permission d'enregistrement. Un lieu co-localisé (deux possibilités) ouvre le picker réel ; l'action explicite sélectionne la possibilité choisie, pas la première par défaut. Une clé inconnue ne sélectionne rien.
- Après refus synthétique du style cluster, le vrai SDK crée des annotations Circle. L'événement `onFeatureTappedPlatform` résout le cercle dans le SDK, puis appelle la callback existante. L'émission supplémentaire du clic générique n'entraîne pas de double sélection.

Le routeur Guest réel, avec transport fictif, a également vérifié un index compact complet qui contient une possibilité absente des résultats N1 : un seul GET public sans Authorization avec critères (texte, lieu, verticalité, prix, dates, GPS/rayon publics de fixture), page 1 et aucun curseur d'exploration antérieur. Retour à la requête originale page 2 et curseur opaque conservé. La preuve porte sur ces comportements, pas sur le seul nom de callback.

## 3. Défaut public de la véritable annotation de secours

Le diagnostic a mis au jour un défaut distinct de la carte personnelle : `PublicDiscoveryPointsMap` ignorait les Circle retournés par `renderPins` après refus du style cluster. Sur une véritable route Guest (deux possibilités co-localisées admises), l'événement de l'annotation de secours et le clic générique ont été livrés au SDK. **0 picker au lieu de 1 sur le runtime intact**.

Correction limitée à ce propriétaire de présentation. Elle réutilise `DiscoveryMapController.onPinTapped` et lie chaque objet Circle retourné en ordre au seul `locationKey` du champ public admis. Le mapping est retiré lors d'un nouveau rendu, du remplacement du contrôleur ou du démontage ; une génération de rendu interdit à un résultat obsolète de rétablir d'anciennes correspondances. Aucun nouveau droit, aucun nouveau domaine ni API. Le mode cluster principal reste inchangé.

Rejeu : un seul picker de deux possibilités admises, aucun N2 avant la décision explicite, sélection de B, vrai `PublicPossibilityDetailScreen` B et **un seul GET public sans Authorization**, aucune connexion exigée ni action privilégiée. Les callbacks GoRouter sont vérifiés depuis le widget réellement poussé et la requête HTTP, non depuis l'URL de base qui ne reflète pas nécessairement un push impératif. Une troisième expérience Map remplace réellement le champ de A par B : l'ancien événement d'annotation ne choisit rien ; le cercle courant donne uniquement la clé B. Un clic générique supplémentaire est sans effet sur le secours.

[Preuve indépendante rouge/verte du défaut Guest](public-fallback-red-green.txt). La qualification des assertions statiques est distincte : [journal Map et routeur](qualification.txt).

## 4. Résultat sur toutes les sources finales

Flutter 3.47.3 / Dart 3.13.3, moteur 06a2e2a110, lockfile inchangé, checkout isolé, uniquement données/coordonnées synthétiques. Formatter canonique write/check : **688 fichiers, 0 changement final**. Analyse ciblée : **5 fichiers, No issues found** (import redondant initial corrigé). `git diff --check` réussi. **54/54 tests Flutter** dans huit suites (3 tests d'interaction Map, 4 Discovery Shell, 4 Map clusters, 2 pin counts, 2 map runtime, 4 compact spatial, 2 map place search, 33 Guest Router), 28 s dans le reporter, aucun échec ni test ignoré signalé.

```sh
cd mobile
export CI=true BOT=true FLUTTER_SUPPRESS_ANALYTICS=true
flutter pub get
dart run build_runner build --delete-conflicting-outputs
bash tool/dart_format.sh write
bash tool/dart_format.sh check
flutter analyze --no-pub lib/platform/maps/public_discovery_points_map.dart test/discovery_map_interaction_test.dart test/discovery_shell_contract_test.dart test/guest_router_test.dart test/support/maplibre_platform_fixture.dart
flutter test --no-pub --concurrency=1 --reporter expanded test/discovery_map_interaction_test.dart test/discovery_shell_contract_test.dart test/discovery_map_clusters_test.dart test/discovery_map_pin_counts_test.dart test/map_runtime_test.dart test/discovery_compact_spatial_test.dart test/discovery_map_place_search_test.dart test/guest_router_test.dart
```

Manifest exact des cinq sources :

- `mobile/lib/platform/maps/public_discovery_points_map.dart` : `992a51167abe3b2dbcc0320ce0af0dd483294214`
- `mobile/test/discovery_shell_contract_test.dart` : `86a2429eeb5f23258ec43481d3c2e8ddf5a647c7`
- `mobile/test/discovery_map_interaction_test.dart` : `4b369000769b916a29eee9910a4c0e2569349d82`
- `mobile/test/guest_router_test.dart` : `e4729482df59ad928143c67770991a7434e255cf`
- `mobile/test/support/maplibre_platform_fixture.dart` : `a19f74ff9201bbc0d5e535c6223ecd5d2dc604cf`

## 5. Limites

Tests de widget et de la chaîne Dart réelle jusqu'à la frontière `MapLibrePlatform`. Le renderer natif GPU, les tuiles, le comportement du plugin Android/iOS et la combinaison effective des événements des appareils ne sont pas certifiés. Prévoir recette Samsung Carte personnelle/Guest, cluster, lieux multiples, changement de champ et style dégradé. Aucune donnée privée, requête réseau métier réelle, CI distante, distribution ou mise en production. Aucun affaiblissement des critères d'autorité, aucune clôture globale de M26/M10.

