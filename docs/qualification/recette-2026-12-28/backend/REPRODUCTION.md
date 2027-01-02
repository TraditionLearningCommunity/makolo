# Reproduction backend — tests sélectifs, sans production

Le fichier BACKEND-TESTS.csv est la liste des méthodes réellement exécutées.
Depuis une copie locale du SHA d'origine PR #522, installer les dépendances du
dépôt. Lancer chaque lot isolément, sans variable de service réel ni fichier
.env; le propre mode test utilise SQLite mémoire et mail locmem. Définir
DJANGO_DB_PATH, DJANGO_LOG_DIR et DJANGO_MEDIA_ROOT dans un répertoire isolé,
inscriptible; adapter le chemin de Python au venv. Les tests avec mocks
n'appellent pas les fournisseurs. Les branches natives et PostgreSQL restent
des preuves distinctes.

Les labels exacts d'une exécution identique (regroupements d'origine) :

**B1** (`python manage.py test --verbosity=2 <labels>`)

```
core.test_z7_mark_api
sharing.test_mark_inbound_bundle
core.test_mark_audio_transcription
core.test_z15_orphan_scopes
organizations.test_z15_workspace_api
recognition.test_z4_api
loyalty.test_appuis_program_api
partners.test_api_management
crm.test_canonical_crm
automation.test_crm_workflows
funding.test_z15_api
interoperability.test_z16_api
interoperability.test_c7_live_authority
space_assets.tests
organizations.test_space_work_mt3
organizations.test_space_work_mt4
organizations.test_space_work_mt5
organizations.test_space_work_mt6
organizations.test_space_work_mt7
operations.test_o4_occurrence_live_api
scanner.test_access_bridge
access.test_manual_grants
commerce.test_native_activity_checkout_api
commerce.test_native_checkout_api
payments.test_generic_commerce
subscriptions.test_native_api
subscriptions.test_space_native_api
subscriptions.test_funded_coverage_native_api
accounts.test_account_merge_consents
accounts.test_account_merge_inventory
accounts.test_email_verification
accounts.test_privacy_requests
core.test_z2_personal_projections
core.test_now_continuation
core.test_z4_me_capital_api
core.test_journey_n3_lot_a
core.test_journey_n3_lot_b
core.test_m8c_journey_occurrence_action
journeys.test_task31_services_core
requirements.test_q4_trusted_reuse_policy
sharing.test_journey_reuse
objectives.test_d4_readiness
discovery.test_c1_correctness
discovery.test_n2_presentation
discovery.test_unified_discovery
discovery.test_watches
opportunities.test_task34a_requirements_kernel_consumer
conversations.test_exchange_continuity
conversations.test_j7_privacy
notifications.test_m9b_delivery_resilience
```

**B2**

```
accounts.test_passport_visibility_integration
sharing.test_passport_reader_api
sharing.test_passport_stage4_withdrawal
scanner.test_occurrence_control_l5
scanner.test_pre_m7_security
core.test_z6_access_api
discovery.api.test_c5_owner_actions
discovery.api.test_c8_interop_journey
discovery.api.test_c8_operational_events
discovery.api.test_c8_recovery_remainders
interoperability.test_c8_owner_response_privacy
intelligence.test_c8_health_consistency
discovery.api.test_space_context_acquisition
discovery.api.test_stage08_http_privacy
discovery.api.test_personal_primary_actions
```

B1 et B2 sont les sorties brutes du runner non corrigé. Ne pas traiter leur
échec comme une réussite après une modification de tests. Pour examiner C8
santé, une nouvelle exécution à part avec une clé maître synthétique est
justifiée (aucune clé réelle, aucun appel externe); conserver les deux sorties.
Pour reproduire l'inventaire de fusion, utiliser
`python manage.py audit_account_merge --format=json --require-classified`;
code de sortie 1 attendu tant que toutes les références directes n'ont pas
été qualifiées. Ce dernier audit ne lit aucune donnée utilisateur et ne
procède à aucune fusion.

Les journaux bruts de pytest/Django contenant du HTML synthétique volumineux
ne sont pas nécessaires à la publication. Le script extract_execution.py
extrait seulement les identifiants de test, SHA, état et nombre de sous-échecs.
