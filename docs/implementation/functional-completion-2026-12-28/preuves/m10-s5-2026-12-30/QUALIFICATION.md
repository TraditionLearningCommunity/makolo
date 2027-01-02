# M10 — Qualification du shard Subscriptions S5 après transaction-flush

Date : 30 décembre 2026. Objet candidat détaché : 47d173ac3894272146149f3e0985c49ba90886e9. Aucun déploiement ni donnée réelle.

## Référence et causalité

Le workflow Subscriptions à la référence CI 2136f6e0d0b31df3549294ab3a2c0078864af80e, run 52713239472, job 163140392469, a signalé une erreur dans CanonicalBetaSeedTests.test_beta_seed_is_scenario_valid_and_idempotent : absence de BASE Profile publié. Comparaison des arbres GitHub 2136f6e et 761ca679 : fichiers subscriptions/notifications/automation/domain_events/authorization et workflow identiques ; seules différences Q07 accounts/trust/template/docs. En local, 2469/2469 blobs Python, requirements et workflows vérifiés à chacune des copies 761ca679 et 70acec0. Le workflow est blob 829ff98ec89a31628b9a4e824cf16e8cdb7ab319.

Django TransactionTestCase._fixture_teardown inhibe l'émission post_migrate lorsque serialized_rollback et données de sérialisation sont présents. Le test PushLogoutGenerationConcurrencyTests utilisait ce mécanisme alors que ses propres fixtures suffisent. L'ordre S5 fait suivre ses deux tests de concurrence par le seed beta. Après flush inhibé, le signal propriétaire subscriptions.restore.default.catalog n'est pas exécuté, donc création Profile échoue légitimement. Le correctif 70acec0 supprime cette sérialisation des tests Push et porte le skip PostgreSQL réel au niveau classe, sans supprimer test ni changer assertion. Une seconde dépendance indépendante est révélée : un flush normal restaure BASE via post_migrate, mais pas les données de migration des rôles/permissions authorization, requises pour le seed beta. Le produit refuse légitimement un mandat sans rôle système.

Le candidat 47d173a extrait les 17 appels de restauration déjà présents dans prepare_e2e vers test_support/authorization_catalog.py, sans changer leur ordre ni contenu; prepare_e2e réutilise la fonction après flush; CanonicalBetaSeedTests.setUp la sollicite si le catalogue Role est vide. La fonction exige IS_TEST/IS_E2E et absence de User et Organization, et exécute une transaction. Aucun rôle inventé, aucune mutation des mécanismes applicatifs de bootstrap, d'identité, autorité ou seed; aucune suppression d'assertion. Les tests conservent TransactionTestCase, les conditions de concurrence et les validations de scénario/idempotence.

## Exécution effective

Python 3.12.16, Django 5.2.20, psycopg 3.3.4, PostgreSQL 16.2 (CI Python 3.13, PostgreSQL 16-alpine). Une copie locale isolée par git archive 761ca679 et application des blobs exacts. Les bases sont synthétiques distinctes, réseau loopback et settings test. Pas de lecture ni mutation production.

Commande S5 inchangée du workflow :

    python manage.py test subscriptions.test_s5_security_events subscriptions.test_s5_authorized_facade notifications automation domain_events authorization --verbosity 2

Les premières deux grappes de qualification initialisées avec locale C sans encoding explicite ont eu SQL_ASCII, non représentatif de CI UTF8 : 6 erreurs JSON Unicode reproductibles dans chaque run, sans rapport avec règles métier. Elles ont été arrêtées et supprimées. Grappes finales locale C, initdb --encoding=UTF8, SHOW server_encoding a retourné UTF8. Les paramètres réseau prennent des valeurs synthétiques locales; pas de secrets réels.

| Référence | Base | Résultat réellement observé |
|---|---|---|
| 761ca679 | SQLite | Test beta scenario isolé 1/1 PASS, 21.947s ; démontre que l'erreur BASE dépend de l'ordre. |
| 761ca679 | PG16.2 SQL_ASCII | 182, 175 PASS, 7 erreurs : la même SubscriptionBootstrapError beta; 6 erreurs d'encodage environnement. |
| 70acec0 | PG16.2 SQL_ASCII | 182, 175 PASS, 7 erreurs : beta atteint désormais get_system_role mais échoue faute de makolo-platform-admin; 6 erreurs d'encodage environnement identiques. Les deux races Push PASS. |
| 70acec0 | SQLite | 182, 178 PASS, 4 skips pour absence support verrouillage PG, 61.067s. Beta PASS. |
| 47d173a | PG16.2 UTF8 | **182/182 PASS, 0 échec, 0 skip, 115.805s**, 277 migrations appliquées, processus code 0, System check no issues, test DB détruite et serveur arrêté proprement. |

Extrait log final (ordre réel) :

    test_registration_and_old_generation_cleanup_serialize (notifications.test_push_logout_generation.PushLogoutGenerationConcurrencyTests.test_registration_and_old_generation_cleanup_serialize) ... ok
    test_two_cleanups_same_generation_are_effectively_idempotent (notifications.test_push_logout_generation.PushLogoutGenerationConcurrencyTests.test_two_cleanups_same_generation_are_effectively_idempotent) ... ok
    test_beta_seed_is_scenario_valid_and_idempotent (automation.test_demo_seed.CanonicalBetaSeedTests.test_beta_seed_is_scenario_valid_and_idempotent) ... ok
    test_beta_seed_requires_explicit_as_of (automation.test_demo_seed.CanonicalBetaSeedTests.test_beta_seed_requires_explicit_as_of) ... ok
    Ran 182 tests in 115.805s
    OK

Empreintes SHA256 des journaux locaux conservés (ce document ne republie pas le log intégral) :

- isolated-base : 03acfc9febefa629c858dff92c540a6876ae0d16dbbb5fdac091d1dd9bd64a16
- pg-base : 307af755f3662dd91f03c782c0c03a2acf64da16faf57dcea4cfc841b843e628
- pg-fix : 920edf2b9886cec57b6d25c04a8e531bcbda87173f851100390ecf933c9a0393
- sqlite-fix : 3f5e52293acfddcb8f4c0870844b34294c578c0fd3e0f1d3f3e32a7df490e
- pg-utf8-encoding : 8692e7acf1d6cacbb180fc364651c9efef7175e33b26d88c00a9f8ddb701b701
- pg-utf8-final : c5933125f87cbeb8265d4fc27a3f9883b76afc5a4f90cb78dd9b8a803704640a

## Limites

Le candidat est localement qualifié pour S5 PostgreSQL UTF8. La preuve SQLite 178+4 concerne son parent 70acec0; aucune exécution SQLite finale de 47d173a revendiquée. Ni l'ensemble des tests Django ni le parcours browser prepare_e2e ni CI GitHub sur SHA intégrée ne sont revendiqués. Le correctif du fixture Platform concurrent indépendant n'est pas intégré à cette preuve. M10, Q07, CI obligatoires et déploiement restent soumis à leurs portes de validation. Aucun test métier désactivé, aucune branche fusionnée par ce candidat.