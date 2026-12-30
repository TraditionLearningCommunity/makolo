# M25 — preuves ciblées de protection des diagnostics

Arbre qualifié `a6c6807242b139fa182605278e375e57793dbdd8`.

## Contre-exemples antérieurs
- Backend RED : test_500_handler_correlates_without_raw_path_or_query FAIL (raw reset-token path) ; test_configured_filter_does_not_reemit_exception_and_stack_payload FAIL (valeur d'exception et URL/PII dans Formatter) ; test_discovery_observation_does_not_emit_raw_invalid_vertical FAIL (extra du LogRecord) ; test_opt_in_performance_envelope_does_not_log_client_id_method_or_payload FAIL ; test_real_password_reset_route_and_serialized_token_redaction FAIL ; test_disabled_observability_is_noop PASS. 6 tests, 5 FAIL.
- Flutter RED : reporter réel, fake transport, 1 FAIL, 1 PASS no-op. Le payload sérialisé contenait les canaris profil/email, breadcrumb, URL, exception, token, raw stack, note, nom et octets de fichier. Le test vérifie les valeurs sans conserver un payload réaliste ou des identifiants privés dans le dépôt. Toutes les données étaient synthétiques.
- Compilateur d'une version intermédiaire : 3 tests non chargés, syntaxe de cascade de callbacks incorrecte. Les callbacks sont désormais affectés séparément. Aucun affaiblissement d'assertion.

## Backend, replay SQLite fraîche (exit 0)

```text
test_envelope_logs_route_cost_without_payload ... ok
test_product_500_page_exposes_only_correlation_identifier ... ok
test_500_handler_correlates_without_raw_path_or_query ... ok
test_configured_filter_does_not_reemit_exception_and_stack_payload ... ok
test_disabled_observability_is_noop ... ok
test_discovery_observation_does_not_emit_raw_invalid_vertical ... ok
test_opt_in_performance_envelope_does_not_log_client_id_method_or_payload ... ok
test_real_password_reset_route_and_serialized_token_redaction ... ok
test_common_secrets_and_password_reset_tokens_are_redacted ... ok
Ran 9 tests in 0.466s
OK
Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')...
System check identified no issues (0 silenced).
No changes detected
```

## Flutter replay final (exit 0)

```text
reporter exports only bounded diagnostic facts, not private envelope data
no-op reporter and diagnostics never send anything
diagnostic tags discard sensitive and oversized values
disabled Sentry selects Noop without initialization
enabled Sentry selects reporter and runtime environment
initializer failure is no-op and keeps only error category
+6: All tests passed!
```

Le fake transport reçoit exactement un événement autorisé, et aucune enveloppe pour les captures directes, y compris imitation du marqueur. Le test vérifie le schéma exact de l'item, les tags attendus, l'absence des identifiants privés et des attachments. Aucune émission HTTP.

Analyse ciblée des cinq fichiers avant les assertions de forme finales : `No issues found! (ran in 34.4s)`. Les assertions finales supplémentaires compilent et passent.

Le code testé contient les blobs suivants :

| Chemin | SHA |
|---|---|
| `core/error_views.py` | `4c778e6e0c7a72a9a4b67e132dc8f53a260db56c` |
| `core/logging_filters.py` | `547c9bbbcc25893de7549a77d9f071c4eb6111e9` |
| `core/web/performance.py` | `5653b69cac584ef4375968058c1faba165b846fb` |
| `core/web/request_context.py` | `e8b98e8003ce29b88cc33b119f3d9447ca34f9f8` |
| `discovery/telemetry.py` | `0333c7052ec2ddc199e12ba5045dd4b74eca205f` |
| `core/test_observability_privacy.py` | `930490cb141e0b80343400c0e46b808a87327dff` |
| `mobile/lib/observability/observability.dart` | `972704698cec365b593d5f98bd8a4502d4e155c8` |
| `mobile/lib/runtime/observability_bootstrap.dart` | `30d51f979a3953c1bb46d3e46219e7d584892886` |
| `mobile/test/observability_privacy_test.dart` | `f394a3f0b0253083ba039a33f5136c3158b4320e` |
| `mobile/test/observability_runtime_test.dart` | `a124548114a63b9f28bd27e2b79f7b19af0d83e2` |
