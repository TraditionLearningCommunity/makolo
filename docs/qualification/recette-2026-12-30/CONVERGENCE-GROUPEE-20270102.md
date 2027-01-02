# Convergence technique groupée — Makolo, 2 janvier 2027

Base exacte #522 `5f9098c01b16fba9f6e326faf8e11b8135e1efde`, branche vérifiée identique à ce SHA par comparaison GitHub (+0/−0). Le programme de qualification indépendant précède le présent regroupement. Les tests par candidat ne sont pas des résultats du SHA groupé, et leurs effectifs ne sont pas additionnés.

## Origines immuables

| Lot | Candidat exact | Écart de fichiers depuis la base |
|---|---|---:|
| Métier | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` | 11 |
| Now | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` | 14 |
| Découvrir | `28075bc1325c946345720245d964be4f6350ff70` | 18 |
| Mark | `35028a23f7e652683c35707c5ceda035ac86a6f8` | 5 |
| Piloter | `f42ca04f8b25228f0470416006a0e088db2fb912` | 10 |
| Identité HTTP | `f308372caab15f83505ec13a5036b5fb72b0e75f` | 4 |
| Conversations | `f2065c3ab25d815d66e38a00ebc9843644802e87` | 8 |

70 occurrences de chemins ; 69 chemins distincts, aucun supprimé. Les six premiers candidats sont indépendants de la base, Découvrir et Mark incluent leurs commits de préparation intermédiaires : ces deltas sont comparés à la base, non au seul dernier commit de rapport. Conversations est ajouté à la même base, sans chevauchement. Les 68 blobs non partagés sont sélectionnés exactement depuis la tête de chaque lot.

### Recollement du seul chemin commun

`organizations/space_web_views.py` : base blob `91f0c6e8df5d9e146545428b6569a2763f79970c` ; Now `3360fd80d8ad53bd38051ac89ada4e81f8ffefc7` ; Piloter `1725f06949bc2fe590fad851c67b494433f1afab`. Diff LCS ligne par ligne : 6 hunks Now sur les lignes de base 196–229 (indices 0-based exacts 195–196, 202–206, 207–208, 209–211, insertion 217, insertion 228) et 1 hunk Piloter 479–486 (indices 478–486). Les intervalles sont disjoints et les deux ensembles sont appliqués sur la même base, sans nouveau changement. Blob combiné `33f67e58cb2e613e6f8515c3a368891815cc8340`, 517 lignes (base 505 ; Now 514 ; Piloter 508). Les critères/cursors et actions owner de Now et les sources/handoffs d'événement Piloter restent distincts. Aucun overlap Métier sur ce fichier ; aucune édition des autres fichiers d'agents.

CI exacte de la base observée : **18/19 workflows terminés SUCCESS**, CI centrale run 53301079433 encore active, aucun résultat ne vaut pour le candidat groupé. Les nouvelles corrections de programmation en cours sur Moi/Nous/Ressources restent indépendantes et ne sont pas incluses par anticipation.

## Qualification groupée à exécuter

Utiliser uniquement le SHA exact groupé, une copie isolée, DB synthétiques fraîches et settings test/E2E. Garder la vraie chaîne de migrations, les permissions, assertions et scopes ; ne pas lancer de provider réel ni envoyer de notification, utiliser des fixtures/sandbox. Un seul passage backend par moteur, sans répéter séparément les intersections de modules.

**Django, SQLite puis PostgreSQL local natif**, même liste de modules (migrations historiques réelles ; reporter les skips légitimes, vérifier concurrency par ses workflows existants sur PG, pas assimilation SQLite à PG). Les classes sont choisies d'après les preuves de lots et leurs dépendances communes :

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test \
  core.test_now_web_targeted_search core.test_now_web_acquisition_presentation \
  core.test_now_targeted_search core.test_now_shared_composition_web \
  organizations.test_ws2_space_now_discover_web \
  discovery.test_display_text discovery.test_m8b_mature_discover discovery.test_n2_presentation \
  discovery.api.test_space_context_acquisition discovery.test_product_ux discovery.test_intent \
  discovery.api.test_mature_discovery \
  core.test_z7_mark_api core.test_mark_mature_contract organizations.test_mark_mature_contract \
  organizations.test_ws5_space_day_of_live_scanner_mark_web \
  organizations.test_zs3_space_work_api organizations.test_ws3_space_work_web organizations.test_space_work_mt3 \
  analytics_app.tests organizations.test_zs4_space_projections organizations.test_ws4_space_web \
  conversations.test_pending_contact_web conversations.test_start_web conversations.test_contact_start_api \
  conversations.test_j5_contact_routes conversations.test_participation_inbox \
  accounts.test_private_account_responses \
  core.test_mobile_api_contract.MobileMVPAPIContractTests.test_jwt_refresh_logout_and_password_change_invalidate_old_credentials
```

Pour une régression RED propre de la correction cache (unique manifestation cache déclarée et non encore exécutée), exécuter le seul nouveau fichier test sur un arbre parent de test isolé, puis inclure GREEN ci-dessus. Un RED ne doit pas être confondu avec l'échec du produit sur le SHA groupé.

**Web, scripts puis navigateur local headless** (vraies fixtures E2E et service local, pas de site de production). Lancer frontend tests et build officiel du dépôt, puis les deux specs déclarées, sans modifier baseline ni seuil de réussite :

```sh
node --test frontend/test/now-owner-search.test.mjs
python scripts/check_group1_interactions.py
# Depuis le dossier e2e, avec la préparation et configuration habituelles du dépôt :
npx playwright test specs/now-owner-search.spec.mjs specs/conversations-messaging.spec.mjs
```

Préserver la CI E2E globale existante et contrôler les parcours Web owner MT/Pilot/Discovery/Mark lors de cette CI. Ne pas prétendre recette graphique si Chromium indisponible.

**Flutter, depuis mobile/** (SDK et versions verrouillées par le dépôt, aucune installation/appareil de travail touché sans isolation). Tests de tous fichiers modifiés et des suites d'interdépendance Mark/acteur/client API, formatage en vérification seulement et analyze. Un seul passage par fichier :

```sh
flutter analyze
flutter test --no-pub \
  test/space_work_surface_test.dart test/space_retrieval_work_navigation_test.dart \
  test/space_mature_composition_test.dart \
  test/discovery_account_scope_test.dart test/discovery_search_layout_test.dart \
  test/discovery_compact_spatial_test.dart test/discovery_c5_connected_actions_test.dart \
  test/api_client_test.dart test/mark_*test.dart test/makolo_mark_test.dart \
  test/actor_context_test.dart test/actor_context_stabilization_test.dart test/local_database_test.dart
```

Le choix des jobs mobiles/PG et CI doit rester celui des gates existantes. Aucun test supprimé ou rendu non bloquant. Les essais APK et physiques (Samsung, réseau, vraie continuité, accessibility) ne se déduisent pas de cette matrice.

## État avant qualification combinée

Métier/Piloter : code et tests préparés, Piloter 10 contrôles isolés de fonctions, pas preuve Django/Flutter runtime ; Now 24/24 exact SQLite historique +4 Node (browser non exécuté) ; Découvrir 47/47 dernière suite API exacte SQLite, 4/4 texte, gain brut synthétique −45,7% (gzip −3,7%), SDK mobile à vérifier ; Mark 50/50 ciblés SQLite overlay, réserve provenance ; Conversations 35/35 SQLite migrations réelles et 35/35 PostgreSQL schéma courant, même groupe de tests sur deux moteurs ; Identité HTTP garde contractuelle statique, RED/GREEN à exécuter. Les rapports spécifiques conservent logs et limites. Le regroupement n'atteste ni l'exécution de ces tests groupés ni la résolution de toutes les anomalies. Aucun test, fusion main, ref, déploiement ou donnée réelle modifiés par le coordinateur d'intégration.

## Manifeste des blobs groupés (hors présent document)

| Fichier | SHA du blob | Provenance |
|---|---|---|
| `accounts/api/urls.py` | `60c1b3c846de7602737966070c569967ba868fe1` | `f308372caab15f83505ec13a5036b5fb72b0e75f` |
| `accounts/api/views.py` | `b6aa06c96ff333eaed2581a14f58121553ba201a` | `f308372caab15f83505ec13a5036b5fb72b0e75f` |
| `accounts/test_private_account_responses.py` | `db8cf67ecb37287dcafa4d7886664d90b9dee73a` | `f308372caab15f83505ec13a5036b5fb72b0e75f` |
| `analytics_app/services.py` | `d12d8c34de2467e1b93738d9bd04b598dc0452dd` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `conversations/api_views.py` | `befc5cf5865bff86e60f1909c5f7be066c3c02cd` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `conversations/contact_start.py` | `c35ab5611bc2ee700d50ca2cb1fad4d4cbcd7792` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `conversations/test_pending_contact_web.py` | `57cae5ccb57d29af29594ad318a802f45297ebe5` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `conversations/views.py` | `fd1c6f13913fbad425e44a7cc7415d90f86a386d` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `core/home_views.py` | `a0f85638eb1936d1e72506fe1a193376760ab1a5` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `core/mark_orchestration.py` | `d0c3e12ce32269b18efda08321b1c4b37ae9dd41` | `35028a23f7e652683c35707c5ceda035ac86a6f8` |
| `core/test_now_web_targeted_search.py` | `e5949bf404896589fd1de4f165d0bc4e283bd827` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `core/test_z7_mark_api.py` | `4ba37cdd4512bb597b26df38902123f1c42036fa` | `35028a23f7e652683c35707c5ceda035ac86a6f8` |
| `discovery/api/composition.py` | `8a1d6d5fadb5e68c070f4ec5392e1cd657179ace` | `28075bc1325c946345720245d964be4f6350ff70` |
| `discovery/api/test_mature_discovery.py` | `8d34f8c89e1efa69adda0580d2f378aa059ab4b1` | `28075bc1325c946345720245d964be4f6350ff70` |
| `discovery/api/test_space_context_acquisition.py` | `67691b4ff4b2bcb9197385ec7acb2bb91ac8a327` | `28075bc1325c946345720245d964be4f6350ff70` |
| `discovery/api/views.py` | `29af3c15ef382fb139ff4c93f9f9532c4e62f587` | `28075bc1325c946345720245d964be4f6350ff70` |
| `discovery/display_text.py` | `6c30a4c3ccfceda843f4a524542a62f0d7f166ca` | `28075bc1325c946345720245d964be4f6350ff70` |
| `discovery/test_display_text.py` | `ed4249e827ac5225803708426e13b9bc78116d40` | `28075bc1325c946345720245d964be4f6350ff70` |
| `discovery/views.py` | `d858688fa6342f3fdf1c9e8fdb57b310cbc0719c` | `28075bc1325c946345720245d964be4f6350ff70` |
| `docs/qualification/recette-2026-12-30/CONV-B-R01-DEMARRAGE-PERSONNEL-MOBILE.md` | `74505db0d2ae626998a5f0e35b2248de88df8fa0` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `docs/qualification/recette-2026-12-30/DECOUVRIR-BASES-COMMUNES-20270102.md` | `b74700a413465a6f8392ec96818e2464452e8916` | `28075bc1325c946345720245d964be4f6350ff70` |
| `docs/qualification/recette-2026-12-30/LOT-METIER-CONTINUITE-WORKFLOW-ET-DESTINATION.md` | `39f618832bfb21f4ae54a396e292ecfbefbeca3a` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `docs/qualification/recette-2026-12-30/LOT-PILOTER-COUVERTURE-ET-INSPECTION.md` | `4362618944e35a96e130d5270bcc51ef954049ec` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `docs/qualification/recette-2026-12-30/MARK-AUDIT-DEUX-RECETTES.md` | `b16031fb4bb523f8891e6fa80830983c78238410` | `35028a23f7e652683c35707c5ceda035ac86a6f8` |
| `docs/qualification/recette-2026-12-30/NOW-WEB-RECHERCHE-CONTEXTUELLE-20270102.md` | `620a5484aaaec018d4e29d8c1ed7f50756847712` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `docs/ux/makolo-2027/implementation/PP30-36-39-PRIVATE-ACCOUNT-RESPONSES.md` | `2eed073c0a29d510a10bedc90b2179c9e80f6cc2` | `f308372caab15f83505ec13a5036b5fb72b0e75f` |
| `e2e/specs/conversations-messaging.spec.mjs` | `b3b3940183646508ffe31e84421a5f65630b0373` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `e2e/specs/now-owner-search.spec.mjs` | `27ddca0c6d26f0cf37b8c312a264b0ba4c8614e2` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `frontend/test/now-owner-search.test.mjs` | `d9f0fd9051929884d743b09a0318039005afa58c` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `mobile/lib/features/continuity/space_retrieval_owner_screen.dart` | `6fca4aa25061e11d0751f2fa873c8d051186978b` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `mobile/lib/features/discovery/discovery_repository.dart` | `a6e1150f447e333853ec2b187ffd4e66c04c5f1c` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/lib/features/discovery/discovery_screens.dart` | `da1932dc1510e8d9f1e7c601b9858a3b1fa37a12` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/lib/features/space/space_insight_surfaces.dart` | `9e602b1610e6657be1163754faa150f253f6da38` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `mobile/lib/features/space/space_work_surface.dart` | `dd0f5d87ccbdd8f1cb3980705ec2c9dc36385f34` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `mobile/lib/network/makolo_api_client.dart` | `a1ee339d37bfa9cd019128032d00b959c803916f` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/lib/presentation/contracts/space_presentation.dart` | `8c84c33c67939ad68b2f8dd9389ce5b0eaa76b14` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `mobile/lib/presentation/possibilities/discovery_possibility_unit.dart` | `6ee1015bb96aa9b6c298f0327b4a059f598ed296` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/test/discovery_account_scope_test.dart` | `4c8ac763f5f243d19968cf7cec5d379ee3481837` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/test/discovery_c5_connected_actions_test.dart` | `e909db27b5716a2059970ffa6abed6b2088c4bf7` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/test/discovery_compact_spatial_test.dart` | `cfd22ad09ba41b7bd17287d3ab5219efbe0ce00d` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/test/discovery_search_layout_test.dart` | `1c6c2245a57b9b529dca0b42183be42cc7226945` | `28075bc1325c946345720245d964be4f6350ff70` |
| `mobile/test/space_mature_composition_test.dart` | `969d8d98a92c034ca5505c37d9d0b6610570b170` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `mobile/test/space_retrieval_work_navigation_test.dart` | `01b418904afe13a810ec3f9bbf87abb9d8c521be` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `mobile/test/space_work_surface_test.dart` | `d5c5ea6be82b70dcc2ab9688c5fb0c52d0e6d92c` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `organizations/api/space_mark_projection.py` | `d2ee7d064f70ed62f8a1098e0c7f12bd077b739a` | `35028a23f7e652683c35707c5ceda035ac86a6f8` |
| `organizations/api/space_pilot_projection.py` | `4393ae002998a4b0abf02e60c587b97f3f10862b` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `organizations/api/space_work_g2.py` | `53d36695c39a3ce16091282c733baeb14290b281` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `organizations/space_web_views.py` | `33f67e58cb2e613e6f8515c3a368891815cc8340` | reconciled Now+Pilot |
| `organizations/space_work_g1_web.py` | `4108f7aacb9ad67ab6ee4db666285f44388ee81d` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `organizations/space_work_web.py` | `220849da833ce28c4655e4e7ca4e89d3d062fe1c` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `organizations/test_mark_mature_contract.py` | `015dde5fa00ea25a19a8bc8dc64888a9beeeac4c` | `35028a23f7e652683c35707c5ceda035ac86a6f8` |
| `organizations/test_space_work_mt3.py` | `1f61f24c984d4a7e23aa63a896f1ba708efcdf00` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |
| `organizations/test_ws4_space_web.py` | `42383225185505f3f4aa62181c0d11e1ee648f68` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `organizations/test_zs4_space_projections.py` | `47e4aecdf06179b3cc20c53af5c6ba3e1e70ba4c` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `static/css/mature-experience.css` | `90c541b69015216c7c058a5b4cf81c00eee83ab0` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `static/js/now-composition.js` | `670e247164fe77cecad29fba91c5814e76965cac` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `static/js/now-continuation.js` | `65fda7b29688f69f663f995a86651fa214dccde7` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `templates/conversations/list.html` | `0edb019f7e3d76a7b527a67fd6129cc66069a00c` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `templates/conversations/start.html` | `77c1f3a6e81a7c0ea6dca56a5ecdfad14c59545e` | `f2065c3ab25d815d66e38a00ebc9843644802e87` |
| `templates/core/_now_continuation_footer.html` | `6d4bef7891e51feea6ba36bbc9a42046b317ece8` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `templates/core/_now_page_fragment.html` | `f98e7af1f49c22902175d523dfac387104cacc9f` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `templates/core/_now_tools.html` | `a47ace17b1f5c785c2f5b0b4149ce1870cd05c42` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `templates/core/participant_home.html` | `4cf2b43564701fa89f861935ea99099eaa78ef45` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `templates/discovery/_action_bar.html` | `1beba66c5336dd8df2f38bd8a43762c61cd7a042` | `28075bc1325c946345720245d964be4f6350ff70` |
| `templates/discovery/_universal_card.html` | `8024db08a82d45577012ad1efc97e10672dee9a7` | `28075bc1325c946345720245d964be4f6350ff70` |
| `templates/organizations/space/_pilot_event_coverage.html` | `652412cadc14d517bda13958e824664995b5906c` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `templates/organizations/space/now.html` | `75afe96c3c48b2b2819c2c5fd3b8c49c71424c21` | `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` |
| `templates/organizations/space/pilot.html` | `f695d79bb4e2f8ead9ce8e0998c008bfac7737e3` | `f42ca04f8b25228f0470416006a0e088db2fb912` |
| `templates/organizations/space/work_depth.html` | `888ddb18225e3a100c869705dab3ad0189a81cb4` | `88fc33ac4f6d6b0f031d23d8522bef779c8365cd` |

## Addendum — cutoff complémentaire, candidat de code intermédiaire

Sur le premier regroupement `fb6bf684764116a855746ea53b82e10e1f7fc53b`, ajout du lot Documents/Titres reçu Resources (code `40c0993e79fdf85990848b2adae8d572db7139f3`, descendant de 825f771), et correction E2E Subscription issue de la CI de base (voir [rapport](SUBSCRIPTION-WEB-CONVERGENCE-20270102.md)). Le premier test Resources a trouvé absence de private/no-store dans le détail document ; le correctif owner est inclus et son rejeu est en cours. Ne pas attribuer de PASS à ce SHA dans cet addendum. Aucun autre nouveau lot inclus. La CI centrale de base contient 183 E2E réussis, 2 skips et 3 échecs ; deux causes Subscription corrigées ici, le contrôle visuel distinct reste ouvert (aucune baseline modifiée).

Deux hunks Resources sur le même SpaceWebViews base (indices 273–274 et insertion 281) sont disjoints des 6 Now +1 Piloter. Blob final de ce fichier `f776b39ce3c4cc56c37873472cb987a508c34f34`, 530 lignes. Ligne 6 du document Piloter : une espace terminale retirée, aucun mot ni contenu scientifique/fonctionnel changé. Le manifeste initial de 69 chemins est conservé comme trace du premier regroupement ; le tableau ci-dessous précise les remplacements et ajouts sur ce parent.

| Fichier | Blob exact | Origine |
|---|---|---|
| `organizations/api/space_us_resources_projection.py` | `94e91325eecfff6df678e11856b0a44652a08060` | Resources 40c0993 |
| `organizations/api/space_zs4_views.py` | `96df3aa3e05f0e99878b368a583fecdabe5000aa` | Resources 40c0993 |
| `organizations/test_space_us_resources.py` | `76b33e8ea1af2d3ff4df2a478c04264399a8adac` | Resources 40c0993 |
| `space_assets/web_views.py` | `6219ccfbcbc452065eeaffeacd9c72f4b9a1476b` | Resources 40c0993 |
| `templates/organizations/space/us_resources.html` | `d754b6f4875fda4be236b953599dbe56cced2f5a` | Resources 40c0993 |
| `templates/space_assets/detail.html` | `7b61ba5b2d28964fdea1e01971f608dca754a74c` | Resources 40c0993 |
| `organizations/space_web_views.py` | `f776b39ce3c4cc56c37873472cb987a508c34f34` | Now + Piloter + Resources, hunks disjoints |
| `templates/subscriptions/_product_content.html` | `2300b33b17e5e281d063d862bb04ad80476063c3` | Correctif CI Subscription |
| `subscriptions/test_s6_product_ux.py` | `7f394028ed1675055813da5c9a6a4a28e45793d3` | Correctif CI Subscription |
| `docs/qualification/recette-2026-12-30/SUBSCRIPTION-WEB-CONVERGENCE-20270102.md` | `f572fb74d4f8e6840f91f4180cebcba57793ee21` | Correctif CI Subscription |
| `docs/qualification/recette-2026-12-30/LOT-PILOTER-COUVERTURE-ET-INSPECTION.md` | `e966a000fb7c1d33de6ba74cf054515d327a5be4` | Trim whitespace uniquement |

Compléter la liste Django précédente par `organizations.test_space_us_resources` et `subscriptions.test_s6_product_ux` (SQLite frais puis PG, owner permissions et refus). Compléter la recette navigateur par `specs/subscriptions-v1.spec.mjs` et les comparaisons visuelles strictes existantes sans mise à jour automatique. Le lot Resources n'a pas de changement Flutter. Une qualification groupée sur ce code reste à exécuter ; l'intermédiaire permet ce travail pendant la réception finale des preuves documentaires. Aucun mouvement de ref.

## Réception du cutoff et consolidation finale

Ressources : candidat final `1fc9f1bb16d254a350e25ea76710d6dcc94b05ed` (rapport ajouté, mêmes sept fichiers code que 40c0993). Rejeu réel **8/8 SQLite PASS**, zéro skip/échec/erreur, 3,903 s hors migrations, Django check conforme ; après le RED 7/8 qui révélait l'absence de Cache-Control au détail document. Voir [preuve et limites](SP-RES-CONTINUATION-CANDIDAT.md) : overlays exacts des sept fichiers, reste de copie non exhaustivement attesté, donc requalification groupée. Le code de cet intermédiaire est inchangé par cette réception de preuve.

Format officiel Dart 3.13.3 par le coordinateur sur le candidat `2e3a9d0b7d93f42e7119067508b869e8b9e10f62` (parent du premier groupe fb6bf68). Dix blobs modifiés exclusivement par le formatter, lockfile intact. Le contrôle analyze et les tests runtime s'effectuent sur ces mêmes octets, ne pas leur attribuer un succès avant résultat réel.

Contrôle visuel Discovery : [rapport de fixture](DISCOVERY-VISUAL-FIXTURE-20270102.md). Images exactes de l'artefact officiel examinées par le coordinateur ; le changement observé de cohortes dates/variantes explique le delta de hauteur. Un mode E2E visuel seul, à date future fixe et une occurrence, est ajouté sans toucher la préparation fonctionnelle relative aux deux dates. Après le spec, reset puis restauration de la préparation canonique E2E complète, ni migrations ni collectstatic répétés. Les baselines et comparateurs restent inchangés jusqu'à revue des nouvelles images. L'exécution ciblée visuelle reste à établir. Ajouter `discovery.test_visual_fixture_schedule` au groupe Django ; les tests ordinaires Discovery gardent leur propre fixture.

| Chemin ajouté/remplacé après l'intermédiaire | Blob exact | Provenance |
|---|---|---|
| `mobile/lib/features/continuity/space_retrieval_owner_screen.dart` | `d03ba753581dd0989dd16d025fdad3c5c010ee1e` | Dart formatter root 2e3a9d0 |
| `mobile/lib/features/discovery/discovery_repository.dart` | `6415df6b24890ca861b46ea2e43a4201adfa4667` | Dart formatter root 2e3a9d0 |
| `mobile/lib/features/space/space_insight_surfaces.dart` | `03035cd5b1bd3989ec46d5c367d2962c87157dd3` | Dart formatter root 2e3a9d0 |
| `mobile/lib/presentation/contracts/space_presentation.dart` | `8f2ec27234b51cb0541d51b0c34441b1c4acad3d` | Dart formatter root 2e3a9d0 |
| `mobile/lib/presentation/possibilities/discovery_possibility_unit.dart` | `7d96cb2b66ef5acb96e00952d21fd0fb8554181c` | Dart formatter root 2e3a9d0 |
| `mobile/test/discovery_account_scope_test.dart` | `3ee390a0ce6bfa9582d4ddf853dbe822c779205b` | Dart formatter root 2e3a9d0 |
| `mobile/test/discovery_c5_connected_actions_test.dart` | `e5ea9bd0a2d8d10457cb1343ae5a466ae679c9cd` | Dart formatter root 2e3a9d0 |
| `mobile/test/discovery_search_layout_test.dart` | `91f37e63b8daf924bda42b0096cf32c6181e8e83` | Dart formatter root 2e3a9d0 |
| `mobile/test/space_mature_composition_test.dart` | `09a0f60ca02af4f0b403ff3739f7ca31430457f1` | Dart formatter root 2e3a9d0 |
| `mobile/test/space_work_surface_test.dart` | `88fad584ee1bda49d4fd2627184500592b55127a` | Dart formatter root 2e3a9d0 |
| `discovery/management/commands/prepare_discovery_e2e.py` | `6877ff7cf750ec3d19369ef8c78f7eee05f71d1c` | Correction fixture visuelle |
| `e2e/specs/visual.spec.mjs` | `7eaaec05100d68349c00fcd09772a5b740ff41ce` | Correction fixture visuelle |
| `discovery/test_visual_fixture_schedule.py` | `b288a4e617575f9e05f0629629dc33a72b25b8f2` | Correction fixture visuelle |
| `docs/qualification/recette-2026-12-30/DISCOVERY-VISUAL-FIXTURE-20270102.md` | `6acf940f0a573f92cf9ed6a3fd5a3c21b465a603` | Correction fixture visuelle |
| `docs/qualification/recette-2026-12-30/SP-RES-CONTINUATION-CANDIDAT.md` | `888dcdfbbe19de0f5908dd024bb1b7f203718627` | Preuve Resources 1fc9f1b |

Ce tableau complète, sans effacer les manifestes historiques du regroupement et de l'intermédiaire, la liste définitive du cutoff. Aucun autre chantier en cours n'est inclus ; pas de test affaibli, pas de nouvelle release. CI du parent 5f9098c : 18 workflows verts ; centrale comporte les trois échecs E2E documentés, correctifs ciblés préparés mais non attestés sur le nouveau groupe.

### Correctif statique Flutter et fin de fichier

Les deux fichiers Discovery sont remplacés par les blobs exacts du correctif `2750333cc227b9b422e2d53f147b2d7309f15419`, enfant du formatage officiel `2e3a9d0b7d93f42e7119067508b869e8b9e10f62`. L'analyse groupée avait signalé huit avertissements `use_build_context_synchronously` ; la requalification est pilotée par la racine. Aucun ajout fonctionnel.

| Fichier | Blob remplacé | Blob final |
| --- | --- | --- |
| `mobile/lib/features/discovery/discovery_screens.dart` | `da1932dc1510e8d9f1e7c601b9858a3b1fa37a12` | `68dbce22e7946447adc764e99bba00b51756512e` |
| `mobile/lib/presentation/possibilities/discovery_possibility_unit.dart` | `7d96cb2b66ef5acb96e00952d21fd0fb8554181c` | `33e009c3b2139db9477a3a076826ddf8dbe72b97` |

Le rapport Resources a perdu uniquement sa ligne vide finale ; son blob corrigé figure dans la table précédente.

## Qualification groupée réelle — preuves par SHA et corrections résiduelles

Base F9 5f9098c : 18/19 workflows autonomes SUCCESS ; CI centrale 53301079433, six partitions PostgreSQL réussies et E2E 183 pass, 2 skip, 3 fail. Les deux écarts Subscription ont été corrigés sans changer le 403 propriétaire ; le troisième correspond aux deux captures de Découvrir. Artefact CI officiel 18467553180, ZIP SHA-256 4334920601b2ad81eae291f7fcf5b325bf0edf873d104e2d6d8eeaa1ce65b3ce, ouvert et inspecté par le coordinateur : transport 4→5 dates, Event 1→2 dates et ligne variantes (+24 pixels), changement de date relatif au jour, pas de régression géométrique de l'en-tête. Même constat dans les deux captures. Fixture visuelle fixe et distincte du contrat relatif au jour ; 3/3 tests SimpleTestCase exécutés sur a2c803c, check propre, syntaxe E2E module vérifiée. Aucune référence PNG modifiée et seuil conservé ; il faudra examiner les artefacts du prochain CI (la disposition Découvrir évolue aussi intentionnellement dans le lot Web).

Django local source exacte 01ee6b0823a11f27774a24a42b4e332c174c7b78, Python 3.13.5, Django 5.2.20, Pillow 13.1.0, exigences verrouillées byte-identical, pip check PASS, DB SQLite de test isolée. Système et dérive migrations conformes ; vraies migrations, 360 tests exécutés (86,839 s hors migrations), 359 réussis, 1 échec, aucun skip ni erreur : organizations.test_space_work_mt3.SpaceWorkG1DepthTests.test_work_preview_preserves_each_journey_workflow, attendu 200 mais 404 pour Reservation. Journal SHA-256 b09698a209955416a23ea0b993da0195099c52843cf66e583fb70b182d53d383. Les suites nouvelles cache privé, Subscription, documents et autres contrats de ce groupe passent. Le test est reformulé sur les deux contrats distincts, sans affaiblir les autorisations : les sept libellés sont vérifiés par le helper, le parcours effectivement pris en charge pour Registration est vérifié en API et Web, les refus tiers demeurent ; le 404 Reservation confirme un **reliquat fonctionnel ouvert**, conformément à Generic §18/26 et au rapport Métier. Il ne valide pas la réservation, et un lot propriétaire de raccordement est engagé séparément. Aucun code applicatif n'est changé par cette clarification de test.

Flutter officiel 3.47.3 / Dart 3.13.3, framework e8113bf, verrouillage pubspec.lock inchangé, génération build_runner réussie. Après formatage officiel 2e3a9d0 et correction des huit diagnostics asynchrones 2750333, analyse sur les onze différences mobiles exactes af328582 : **No issues found** (45,0 s), SHA-256 du journal 590401f2aa4e677fba7999e19ee1ee8dbbf08a74f6545d5ccfae6e60943621b3. Quatre suites Discovery 17/17 PASS sur ces sources, SHA-256 6a1e8854fe26426b6ef389f690173c70a8d9b28fa14ae19cd2eaa7538617ed53. Groupe Métier/Piloter/Mark/API/acteur/SQLite 149/150 sur les sources mobiles 2e3a9d0 ; le seul échec vérifiait l'URL plateforme statique malgré GoRouter.push. Le correctif test-only 72fa093a vérifie le widget de destination réellement rendu, son hit-test, la pile et les quatre paramètres URI, sans modifier le code ou les assertions de droits ; reprise du seul test **1/1 PASS**, SHA-256 b68a0fac95fb3b1730b8f84b6e01d1e192b4665f8d7d51b7055749eca535cfc8. Pas de somme artificielle entre moteurs ni validation Samsung. L'analyse n'est pas répétée pour le changement test-only dont le format et l'exécution sont conformes.

Web local : Node test frontend/test/now-owner-search.test.mjs **4/4 PASS**, contrôle Group1 PASS ; npm ci verrouillé sur cache local, build officiel réussi, fichiers générés dist et lock conformes à l'arbre, aucun diff. Téléchargement officiel binaire Playwright refusé HTTP403, wrapper Chromium système sans binaire installé ; aucune exécution navigateur locale prétendue, aucune baisse du seuil ou remplacement de référence.

### Corrections de traçabilité postérieures

| Chemin | Blob final | Origine |
|---|---|---|
| mobile/test/space_work_surface_test.dart | 4d391132f0829369eb4a83568145b3f80ce7e754 | 72fa093a0e551355a249a43852bfbe7ebe8b21ea (test-only) |
| organizations/test_space_work_mt3.py | 0e40eb850713b4c57314acae81dfbc86faef9cc9 | 57ed95dbcc3a9cc990c5650b374eb970db399bed (test-only; réservation ouverte) |
| docs/qualification/recette-2026-12-30/LOT-METIER-CONTINUITE-WORKFLOW-ET-DESTINATION.md | d8ba84681e74b14bfedcf9e8d222d86c563af563 | 57ed95dbcc3a9cc990c5650b374eb970db399bed (reliquat explicite) |

Ce tableau complète les étapes historiques sans supprimer leurs SHA. Les changements postérieurs à 01ee côté serveur sont le test de métier et la fixture de recette E2E, sans runtime métier modifié. Les huit lots sont réunis dans ce candidat destiné à la branche de travail #522, la qualification CI de convergence complète reste distincte de ces preuves ciblées. Aucune fusion main ni déploiement.

Rejeu unique du test Django résiduel après nouvelles migrations SQLite : **1/1 PASS**, 0 échec/erreur/skip, 0,934 s hors migrations, check système conforme. Test source exact blob 0e40eb850713b4c57314acae81dfbc86faef9cc9 de 57ed95d sur arbre serveur local 01ee6b0. Journal SHA-256 008823cd1fb315318edc6a3995051c11e4275370c30b16fc0b2b0b673d2f2db9. La réservation demeure non raccordée à la lecture de ce parcours ; le lot distinct de raccordement exact via le sélecteur Journey propriétaire reste ouvert. Les 359 réussites précédentes ne sont pas relancées pour ce changement test-only ; cette combinaison de preuves n'est pas une suite entière exécutée d'un seul passage sur le SHA final. Les partitions PG et navigateur du nouveau SHA restent à qualifier.

## Clôture des quatre écarts supplémentaires de la CI de base

Run central 53301079433, job Django 165066833619, SHA 5f9098c : **5 187 tests exécutés, 143 ignorés, 4 échecs, 5 040 réussis**, après 2750,570 s. Les quatre écarts étaient des contrats de qualification hérités incompatibles avec des parcours propriétaires déjà établis, et sont traités sans affaiblir droits ni règles métier. La CI de base a réellement échoué ; ce résultat reste historique, aucune réécriture de preuve. Les trois écarts E2E précédemment identifiés figurent plus haut, et les captures visuelles du nouveau candidat devront être réellement examinées avant une nouvelle référence.

- Notifications F18/F22 : 807711b657c4832e5dd46ef429d1085022d6229b, fixture SYSTEM/SYSTEM volontairement interne et non distribuable en externe ; contrôle négatif SKIPPED/ignored sans appel au fournisseur. Le positif security suit le canal autorisé avec mock. **27/27 SQLite PASS** sur les trois suites owner/Platform/push (vérification exacte des blobs pertinents et overlays documentée). Aucun runtime ni canal réel modifié.
- Reconnaissance F16 : 4714da8c0dd0d83f1231eb6090e1fb3080c5ad2f. Le HTML CI des deux échecs montrait bien la récompense et la consigne de sélection d'un bénéficiaire, avec les crédits disponibles ; il ne devait pas afficher un lien nu de consommation Space avant sélection. Les tests vérifient le bénéficiaire Profile explicitement recherché, la véritable action gift, les refus avant sélection/hors périmètre et au pause, la révocation et l'historique. **3/3 SQLite PASS**, zéro échec/erreur/skip, 1,060 s hors migrations, blobs métier pertinents identiques entre arbre local et cible, test exact. Aucun droit ni runtime ajouté.
- Subscription F2 : 5849bf1d151e87fdb50cb6453c60d537feca846f. READY est un état propriétaire intermédiaire lorsqu'un changement SELF_SERVICE a ses conditions remplies ; paiement encore pending bloque la transition et pas de nouvel item. Le test renforcé exige règlement réellement satisfait, COMPLETED, timestamps ordonnés, exactement un item lié à la transition et invariant de rejeu, ancien POST neutre, droits/support/403 conservés. **6/6 PASS** avec vraies migrations SQLite, Django check sans problème, 3,805 s hors migrations, Python 3.13.5/Django5.2.20/Pillow13.1.0. Test exact fd8df63e3dec52cc31f7e4c9bb40a6cc14cd97ce sur arbre exécution 01ee6b0 (code métier pertinent identique) ; log SHA-256 b54775e04729de7008b819891573557fe981bf84eab1c8931059a4251327f34e. Ce sont des contrôles synthétiques, aucun vrai paiement.

Ces preuves ciblées ne remplacent pas la prochaine CI intégrée du nouveau SHA complet. Aucun test de sécurité, seuil visuel, permission ou transition n'a été retiré. La matrice conserve tous les constats et les reliquats physiques. Seule la branche de travail #522 pourra être avancée ; aucune fusion main ni déploiement. La deuxième tranche e31dbf1 est indépendante et attend un regroupement ultérieur après la qualification utile de cette tranche.
