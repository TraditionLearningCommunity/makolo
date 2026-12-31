# PP38–40 — Historique, continuité local-first et Web

Référence 0b407b885f04ce41d0560e831d3ab2d5a595f006 ; les descendants documentaires et nouveaux tests depuis convergence 4447aa6 n'ont pas changé les owners runtime ici. Exécution isolée sur code de convergence, SQLite avec semences propriétaires existantes, aucune donnée ni transaction réelle.

## PP38 — mémoire et histoire
`core/api/history_projection.py` et `history_views.py` distinguent terminal/courant, scope du bénéficiaire, dédupliquent Journey/Access comme une expérience sans fusionner les objets, ordre fondé sur timestamp métier plutôt que updated_at, couverture explicitement partial. `mobile/lib/features/continuity/history_repository.dart` et HistoryScreen lisent ces mêmes preuves et destinations propriétaires. Tests complets du contrat History : filtre/recherche/pagination stable, empty privé, activité courante hors histoire, terminal legacy toléré avec timestamp inconnu, autre Profile et acheteur non bénéficiaire exclus, aucun credential et aucune notification sérialisés, conservation de l'identité, lien Moi sans duplication. Les contributions/décisions hors corpus déclaré ne sont pas automatiquement couvertes ; aucun faux événement dérivé d'une date technique.

## PP39 — continuité local-first
`mobile/lib/data/local/profile_store.dart` borne les lectures par Profile ; `mobile/lib/sync/sync_engine.dart` orchestre les sources owner enregistrées par la composition root, sans prétendre qu'un échec de transport est une actualisation réussie. Les stores/outbox et protections de reprise sont déjà testés dans le corpus Flutter (`session_recovery_test.dart`, `history_local_first_test.dart`, `sync_engine_test.dart`, `lf5_sync_reconciliation_test.dart`, `ongoing_continuation_local_first_test.dart`, `resource_resilience_checkpoint4_sync_test.dart`, `mark_multimodal_intake_test.dart`) et les invariants de confidentialité M21/Q07 sont documentés séparément.
Les tests serveur exécutés ici établissent conservation de l'identité Journey Now→Ongoing→History, occurrence/Access→Jour J, accès réel à Dossier/Projet, owner proposal disjoint selon contexte, Recognition même owner de Redemption (aucune nouvelle monnaie), reuse réellement idempotent, handoff Mark/Live sans identité concurrente, absence de fuite d'identifiants étrangers. Credential protégé no-store, pas de QR/historique d'usage au simple acheteur.
**Ne pas extrapoler** : requêtes serveur isolées et tests de widgets déjà existants ≠ appareil avec coupure réseau, arrêt du processus, batterie, stockage saturé, reconnexion, changement Profile et réconciliation de vrai outbox. Les brouillons et médias doivent être réessayés sur Samsung, ainsi que la révocation lorsqu'une donnée auparavant locale devient interdite. Aucun nouveau test Flutter/App/Android exécuté dans cette tranche.

## PP40 — Web
Les templates Now/Ongoing maintiennent propriétaire, curseur, unité complète et distinction privé/public. Un test de shell compare le contexte propriétaire en requête desktop/mobile et une fixture commune vérifie S1–S5. Ce sont des tests de rendu Django et contrat **pas** une navigation Chromium/Firefox réelle, ni un audit visuel responsive, accessibilité ou comportement tactile. Les 40 capacités nécessitent une recette Web desktop et étroite par scénarios autorisés, en comparaison avec Flutter sur même source et même owner, sans refaire le produit par plateforme.

## Exécution
**31/31 SQLite en 4,681 s** :
- core.test_z6_history_api.Z6PersonalHistoryAPIContractTests (15)
- core.test_z10_cross_surface_continuity.Z10CrossSurfaceContinuityTests (10)
- core.test_z6_access_api.Z6PersonalAccessAPIContractTests.test_credential_depth_is_protected_no_store_and_never_in_collection et test_buyer_web_detail_never_contains_beneficiary_qr_or_access_use_history (2)
- core.test_ux2_personal_closure.UX2PersonalNavigationTests.test_personal_shell_keeps_same_owner_on_mobile_and_desktop (1)
- core.test_w1_now_web.NowWebPresentationTests.test_shared_server_fixture_preserves_S1_to_S5_parity (1)
- core.test_now_ongoing_n1_templates.PersonalN1TemplateTests.test_now_fragment_exposes_server_cursor_and_complete_unit et test_private_continuity_does_not_gain_public_share_or_save (2).

Aucun nouveau PostgreSQL, navigateur, Flutter, réseau réel ou Samsung. Les tests indépendants sélectionnés ne font pas une qualification globale. Aucun changement comportemental reproduit nécessitant correction dans cette tranche.
