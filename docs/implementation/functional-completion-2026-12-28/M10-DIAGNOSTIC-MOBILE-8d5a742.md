# M10 — diagnostic de qualification 8d5a742

Référence : `8d5a7421e8b25890da4c24bc16b4ad25ffbbc265`, 30 décembre 2026, 14 h 44 CAT. Les résultats appartiennent à ce SHA, pas à une version ultérieure.

## CI GitHub

14 succès, 3 échecs et 2 annulations sur 19 workflows PR. [CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52739783299) : Django job 163229805682, 4556 tests, 96 skips, OK (4460 réussites) ; tous les jobs exécutés de ce workflow réussis. [Conversation PostgreSQL](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52739783371) job 163229804873 annulé pendant les contrats et concurrence, aucun succès global revendiqué. [Security](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52739783317) job 163229805431 : audits Python runtime et agents rouges, gate Pillow conservé. [APK DEV](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52739783459) job 163229806693 et [MT1–MT8](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52739783310) job 163229804053 : format Dart 691 fichiers, un seul différent : `test/conversation_person_context_test.dart`. Build Android non exécuté ; owner Django/PG MT1–MT8 réussi.

## Flutter

[Mobile CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52739783376), job 163229970842 : échec format, étape impacted tests poursuivie puis annulée. 1476 lignes de succès et 36 tests uniques en échec journalisés ; 8 occurrences de timeout de dix minutes. La suite n'est pas achevée et son total final est inconnu. Les trois assertions antérieurement rouges (`personal Intelligence shows a real Discovery continuation`, `represented Point names the person and shows Space separately`, `own represented Point remains attributed to a person`) sont désormais explicitement réussies. Cela ne qualifie pas les autres contrats. Le nombre d'échecs n'est pas directement comparable au précédent lot interrompu à un autre point.

## Inventaire des échecs constatés

Les intitulés proviennent du journal CI ; aucune attribution de causalité ou correction n'est présumée.

### `mobile/test/intelligence_connection_controls_test.dart` (2)

- a real provider key goes only to the owner POST, never into a projection.
- stale or offline connection controls cannot start a key upload.

### `mobile/test/conversation_mature_repository_test.dart` (2)

- C2_bus: Point author, time, types and media stay in the conversation.
- C2_bus: narrow Point bubble supports enlarged text and dark theme.

### `mobile/test/connections_n2_n3_layout_test.dart` (1)

- N2/N3 use owner-provided names without overflow at 360dp.

### `mobile/test/journey_n3_composition_test.dart` (1)

- N3 composes goal, date, hour, city and day without repeated cards.

### `mobile/test/me_passport_visibility_compact_test.dart` (1)

- blank public settings are grouped instead of posing as content.

### `mobile/test/conversation_lot7_media_cleanup_test.dart` (2)

- Lot 7: gallery navigation discards stale private downloads.
- Lot 7: closing the private document reader deletes its file.

### `mobile/test/c8_interop_mutation_refresh_test.dart` (1)

- server commit with failed Z16 refresh is never optimistic.

### `mobile/test/passport_editor_field_rules_test.dart` (1)

- PassportEditorFieldRules phone validates punctuation, digits and field bound locally.

### `mobile/test/journey_n3_lot_c_test.dart` (6)

- a terminal Journey has an outcome and no fabricated action.
- Service decision remains distinct from an active Journey.
- a finished Service Journey does not claim external success.
- Service request gives its goal and pinned withdrawn source.
- a Journey switches Profiles without showing old local facts.
- compact and wide layouts show the same owner facts.

### `mobile/test/occurrence_continuity_l6_test.dart` (1)

- L6: both responsibilities stay visible compact and wide with scaling.

### `mobile/test/journey_time_presentation_test.dart` (2)

- Journey day is a civil date, not a Journey status supports distant days, the day itself and unlimited past days.
- Journey day is a civil date, not a Journey status uses Occurrence timezone, not the phone or UTC day boundary.

### `mobile/test/space_actor_shell_test.dart` (7)

- Agir en tant que distinguishes unverified inventory from verified absence.
- Agir en tant que cannot select a Space from unverified offline data.
- validated actor transition switches the shell from personal to Space.
- perspective uses server label without changing authority.
- Personal to Space A to Space B to Personal keeps the semantic Now door.
- Makolo Mark preserves the current actor while Avatar stays human.
- Space shell stays usable at large text on a small phone.

### `mobile/test/space_foundation_stabilization_test.dart` (1)

- Space switch rekeys the rendered projection before B is shown.

### `mobile/test/trust_resources_screen_test.dart` (5)

- cached proofs stay quiet on transport errors and disappear after revocation.
- Mes preuves is a searchable local-first Trust collection.
- Mes titres keeps issuer status and type distinct.
- proof detail is read-only and exposes public verification.
- revoked title detail keeps statement issuer and revocation.

### `mobile/test/me_mature_test.dart` (1)

- saved media requires an owner-backed recognition use.

### `mobile/test/space_repository_test.dart` (2)

- inventory revalidates context safely.
- workspace denial removes only its Space, actor and late responses.

## Reprise ciblée

Le groupe C5 antérieur reste non qualifié (candidat test-only `b53388653410b05a290239289d2b9970f45a8732`, reproduction d'un blocage, probe `runAsync` franchissant les assertions puis timer Drift ; rejeu interrompu avant saturation disque, aucun test exécuté pour ce candidat). Ne pas intégrer avant preuve. Les traces actuelles montrent plusieurs symptômes analogues de cycle de test Drift et `!inTest`, et plusieurs assertions fonctionnelles (autorité/révocation Space, attribution contextuelle, contrôles de connexion, temps civil, etc.). Il faut les reproduire isolément et vérifier leurs propriétaires, en distinguant validité du banc, défaut runtime et régression introduite par une correction locale. Ne jamais modifier une assertion pour masquer un comportement interdit. Les tests Space et Conversation PG annulés, les tests non atteints, recettes physiques et sécurité ne sont pas certifiés.

Aucune fusion main, aucun déploiement, aucune APK distribuée. Les portes et décisions propriétaires restent applicables.

## Contre-épreuve de format et diagnostics indépendants

Le candidat de format `039a5e946a55de0778abbc8b68e15d173b0ef9f9` dérive du SHA de référence. SDK Dart officiel 3.13.3 (empreinte vérifiée), entrée exacte : RED code 1, 1 fichier modifié par le formatteur ; sortie exacte : GREEN code 0. Checkout Git natif shallow du SHA exact, après formatage : `dart format --output=none --set-exit-if-changed lib test`, 689 fichiers source, aucun changement, code 0 ; les deux fichiers générés de la CI ne sont pas inclus. Avertissements lints non résolus faute de pub get, aucune compilation ni test supplémentaire. Seul `mobile/test/conversation_person_context_test.dart` modifié par le formateur (indentation, découpage, virgule terminale, pas d'assertion retirée).

Contre-examen C2_bus : anciennes attentes textuelles de labels Space seuls contre rendu explicite « Dans le cadre de … » et auteur humain séparé, conformément aux tests d'attribution qui passent ; les assertions aval n'ont pas été atteintes dans les tests en échec. Conserver toutes les assertions type, média, accessibilité et absence d'erreur ; si ajustement de fixture/attentes justifié par contrats, tester les deux noms exacts et les attributions humaines distinctes. Aucune correction C2_bus n'est validée par ce diagnostic.

[Diagnostic détaillé Space](DIAGNOSTIC-CI-MOBILE-SPACE-8D5A742.md) : soupçon confirmé statiquement de non-purge de projections occurrence opérationnelles après refus owner 403, via les kinds et clés différentes des filtres actuels. Priorité de sécurité R1 : tester refus/écriture tardive, isolation autre Space et Profile, préservation du personnel. Aucun correctif runtime n'est publié ici ; autres symptômes à reproduire.
