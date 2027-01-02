# P46 — Qualification fonctionnelle pré-IA, CI Mobile c150120

Base code immutable `c150120d4f91f98c2f1fde636338512ef2d52aa5` (étude Makolo 2027 docs-only non implémentée). Source exacte GitHub et logs [Mobile job 162685436116](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52577444769/job/162685436116). Pas de nouvel algorithme, déploiement, changement UX d'étude, affaiblissement d'assertion métier, skip, seuil, délai ou sécurité.

## Exécution observée
615 lignes PASS nommées, 611 intitulés distincts; 27 groupes failure, 7 timeouts de dix minutes et 1 de trois minutes, suite interrompue. Format/analyze/architecture/Space Subscription PASS. Runner ouvert 17:48:07 UTC, annulé 18:33:18 UTC; workflow .github/workflows/mobile-ci.yml L66 timeout-minutes:45. Durée et message « The operation was canceled » correspondent au plafond du job; sept délais de 10 min sont attestés mais partiellement parallèles; ne pas sommer les durées. P42: 490 distincts PASS, 22 fails. 11 passent désormais : Objective 2, resource resilience 7, C1 list/detail 2. Sept persistent; quatre autres n'ont pas été observés (Question free text, notification offline, Conversation detail, Space Passport). Vingt nouveaux échecs observés, non nécessairement régressions.

## Deux causes fonctionnelles isolées
1. C1 invitations volontaire : ConversationRepository.refreshInvitations appelle SyncEngine.refreshSource qui enregistre l'erreur puis la masque (hors 401). ConversationScreen attend pourtant erreur sur propagateError; CI montre absence du message après 500. verifyInvitations appelle pullSource, même owner et mécanisme d'enregistrement/invalidation, propagation seulement sur refresh volontaire. Rafraîchissement passif reste silencieux. Test CI existant exige message d'échec, absence de faux vide, liste conservée.
2. Discovery Space route : fromRouteParameters vérifie présence cursor pour page>1; _routeQuery lie Space active par copyWith(spaceId) qui perd continuation (copyWith L181). La CI compare deux fingerprints, actual sans continuation; nouveau bindSpaceId conserve explicitement token opaque seulement pour liaison de ce même Space et interdit rebinding Space différent ou personnel. Route utilise helper; test conserve fingerprint, signe opaque exact, refus liaison différente. Aucune modification du reset critères/pagination ni de l'autorité serveur.

## Corrections d'instrument ciblées
- Invitation doublon : deux CTA Accepter existent parce que modal et arrière-plan sont dans l'arbre; test vérifie l'action du tiroir owner par clé exacte de carte; ne masque pas une erreur de navigation.
- Discovery wire : fixture nested data Map<String,Object> ne supporte pas l'injection null (TypeError avant le contrôle de refus); expliciter Map<String,dynamic>, conserver tests de refus. Assertion source map guard tolère uniquement espaces/nouvelle ligne générée par format et vérifie clés Save/share; ne change aucun runtime.
- Login : titre runtime exact « Connexion », remplacer ancien intitulé uniquement, garder saisie, POST et Now authentifié.
- Now timestamp : test dépend de TZ UTC+2, runner UTC. Utiliser instant ISO exact et composants de sa conversion locale, vérifier l'instant UTC conservé, conserver exigence de date/heure exacte.
- Journey cover et notifications C6 : deux traces Timer(0) Drift StreamQueryStore.markAsClosed pendant dispose StreamBuilder. Utiliser PresentationHarness.testWithLocalStorage existant, unmount avant invariants et drain fake clock. Les assertions de contenu et d'identité responsable inchangées. P45 avait déjà éliminé la même cause sur 7 tests resource et 2 Objective/C1.

## Ledger 27 groupes
| Groupe | Cause trace | Traitement |
|---|---|---|
| post_login_handoff | ancien titre absent | fixture |
| discovery_space_shared_flow (wire) | Null non subtype Object fixture | fixture |
| discovery_space_shared_flow (route actor) | fingerprint sans cursor | correction runtime + régression |
| discovery_space_shared_flow (map) | source substring présuppose même ligne | fixture espace/format seulement |
| C1 invitations failure | erreur 500 absorbée | correction runtime |
| C1 invitations empty | 2 Accepter (sheet + fond) | scope assertion sheet |
| intelligence_connection_controls key upload | 3 TextFields contre 2 | différé IA, aucune suppression |
| intelligence_connection_controls offline | ancien libellé absent | différé IA |
| C1 offline/revocation | timeout 10m | réservé, pas de preuve précise cause |
| journey_cover_practical | Drift Timer(0) | harness |
| now_selector | 18:00 UTC vs 20:00 locale attendue | timezone fixture |
| connections N2/N3 | connection-n3 absent | réservé, distinguer fixture/route propriétaire |
| journey_n3_composition | journey-relative-day absent | réservé, contrat réel et date à qualifier |
| C7 Space offline | Tavily absent | différé IA |
| C2 N1 detail | timeout 10m | réservé, cause exacte non établie |
| C6 notification composition | Drift Timer(0) | harness |
| me_profile_privacy field error | Bad state no element | réservé, vérifier interaction et structure formulaire |
| me_profile_privacy phone/HTTPS | Bad state no element | réservé |
| me_profile_privacy editor | Contact absent | réservé |
| me_profile_privacy identifier | assertion framework + 0 POST | réservé, aucune permission réduite |
| me_profile_privacy gender/birth | assertion framework + no element | réservé |
| resource_sharing_checkpoint3 | 0 export owner | réservé, réel risque transfert; vérifier geste et owner guard |
| discovery_stage08 late 200 | timeout 3m | réservé, garder test anti-réhydratation refus sans affaiblissement |
| C1_bus | timeout 10m | réservé |
| conversation_lot7_media_cleanup | timeout 10m | réservé, confidentialité à tester |
| C2_bus author/time | timeout 10m | réservé |
| C2_bus enlarged | label Confirmation absent | réservé |

Aucun succès de suite Flutter P46 revendiqué. SDK Flutter complet local inaccessible; le coordinateur a toutefois exécuté le SDK Dart canonique sur la classe isolée. Dix fichiers sur base exacte, modifications retirées/ajoutées limitées, manifests d'objets detachés ci-dessous. Les tests owner sensibles existants non modifiés sauf scopes explicitement justifiés. Qualification suivante : exécution ciblée des fichiers touchés et des groupes privacy/resource-sharing/late 200; conserver les checks et le statut final. Pas de publication de ref/merge/déploiement.

## Manifeste
- `mobile/lib/features/continuity/conversation_repository.dart` base d83aea8d38f11b42436604d6b81f2ce6eb7fb08a → blob f131d553b458013e144f37fa7f5c4612e262bf00
- `mobile/lib/features/continuity/conversation_screens.dart` base e8045ffb25c24d26d7896d8fa21576709ef25104 → blob d08a6af9eff26631ebdf154639214782d0f637a8
- `mobile/test/conversation_mature_repository_test.dart` base a9651c60739979b97695f8778dad4f29800994cc → blob 350f30707736e35030410fcfe014e9ead7bf8919
- `mobile/lib/features/discovery/discovery_repository.dart` base 81b623f4555a301d98e2d2c1ac20b5d901d3761e → blob 67812fbe65da00784c67d8610a542317bb36159a
- `mobile/lib/features/discovery/discovery_routes.dart` base 26869049db79a2878216825c6236e62d47597d03 → blob 674ae8e58212cb032a93fe762683c6f1d2acc64c
- `mobile/test/discovery_space_shared_flow_test.dart` base b08e783c502a7881fa1873316340fa30c32ce0ef → blob b8332a9b5bd675b6af187639961788d0a51e42ff
- `mobile/test/post_login_handoff_test.dart` base d0b8b26d88228771261362cc15fb65b6d0835625 → blob b3d0d2ade55fe059330ccc6e5d4ddd859d1dd7be
- `mobile/test/now_selector_test.dart` base 8ab52d05b983a00ee1a845f8e788afde9f6a3be5 → blob 5f0c6b4ba1da6c68b7ccf7838f5a1de930d9dcc4
- `mobile/test/journey_cover_practical_test.dart` base 731bac447a5a596b2b41bb9cc9fb9f827f43bd18 → blob a94be994001a60655965687981ee43e1dfe73368
- `mobile/test/c6_notification_composition_test.dart` base 3bd70dbb2eb693d37d4cae594629f7ed4572e3e4 → blob bf340f4b637c322fc5252e5dd4a6e64acebd0b7d

## Qualification du coordinateur, preuve bornée Dart

Source de base et candidate vérifiées blob par blob au HEAD documentaire e4c90d4 (même application que c150120). Dart 3.13.3 format canonique sur dix fichiers : deux formatés, puis 10/10 sans changement ni erreur. Exécution indépendante de la classe DiscoveryQuery exacte isolée (sans Flutter), accompagnée des deux classes LocationFix et DiscoveryLocationContext exactes ; import uniquement dart:convert et dart:io. Avant : 5 contrôles réussis, 4 échecs réels (perte curseur et fingerprint en retour search/map). Après : 13/13, dont les neuf contrôles initiaux et quatre refus/rejeu de liaison propriétaire. Les classes du runner sont des extraits inchangés des sources base/candidat ; voir les deux scripts et logs dans preuves/palier-46/. Ceci qualifie la transformation déterministe des paramètres, non le routeur Flutter, l'autorité serveur ou la suite widget. La décision C1 repose sur trace CI et inspection, à vérifier en Flutter. Aucun code de l'étude UX Makolo 2027 implémenté. Aucun rerun volontaire ni affaiblissement des tests, main inchangée. Django c150120 : 4498 tests, 4409 réussis, 86 conditionnels ignorés, 2 échecs + 1 erreur intelligence hors phase, conservés. E2E 178 PASS, cinq voies PG réussies et Services interrompue, APK DEV vert, sécurité Pillow rouge.
