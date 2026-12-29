# M10 — Qualification backend ciblée : Services PostgreSQL et résiduels historiques

Direction scientifique/technique : Gilbert BEMWIZ. Date 30 décembre 2026, CAT. Source examinée : PR #522, `59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0` (pré-P48 ; P48 modifie uniquement tests Flutter et preuves). Périmètre : qualification fonctionnelle existante M10, complément M29.3/M29.5, aucun nouveau fournisseur ou fonctionnalité IA, aucun arbitrage Q07, aucun déploiement, aucune base réelle. Le code modifié relève exclusivement des tests historiques sauf indication expresse dans le verdict final.

## 1. CI constatée

Le [workflow CI 52620513835](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620513835) s'est terminé avec la suite Django à 4 498 tests, 86 ignores existants, 2 échecs et 1 erreur, soit 4 409 réussites. Le [job Django 162833600230](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620513835/job/162833600230) reproduit les trois anomalies identiques au P47. Le [job PostgreSQL Services 162833600444](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620513835/job/162833600444) a affiché **22 + 32 + 42 tests OK** avant annulation au plafond de 18 minutes ; il ne s'agit donc pas d'un échec d'assertion mais d'une qualification globale inachevée. Les trois invocations ont chacune créé et migré leur base test, approximativement quatre minutes à froid. Les autres voies PG identity/commerce/ops, E2E et pr-fast sont vertes pour cette référence, sans en déduire la réussite du futur SHA.

## 2. PostgreSQL Services : une seule initialisation, même couverture

La collecte réelle par `django.test.runner.DiscoverRunner.build_suite` des trois commandes historiques est reproduite dans [services-collection.json](services-collection.json). La concaténation de leurs 14 labels conserve exactement les **96 IDs uniques**, multiset identique, sans doublon ni test supprimé. **L'ordre global diffère** car Django regroupe les catégories `TestCase` / `TransactionTestCase` / autres : 73 `TestCase`, 10 `TransactionTestCase` non-`TestCase`, 13 autres ; l'ordre relatif des `TestCase` est conservé. Les interactions supplémentaires dues au regroupement ont donc été réellement testées. La commande unique exécutée :

```sh
python manage.py test -v2 \
  journeys.test_task31_services_core journeys.test_task31_concurrency services.tests services.test_task31_concurrency \
  requirements opportunities.test_task34a_requirements_kernel_consumer services.test_task34a_requirements services.test_task34a_concurrency \
  opportunities.tests opportunities.test_public_source_knowledge services.test_task32_opportunities services.test_task32_concurrency services.test_owner_relations services.test_native_start_api
```

Venv isolé, requirements.txt épinglé, Python 3.12.16/Django 5.2.20. Paquets officiels PostgreSQL 16.16 Debian extraits en environnement local, cluster synthétique UTF8 dédié, accès TCP loopback uniquement, base distincte et détruite par Django ; `manage.py check` sans problème. Toutes les 273 migrations appliquées, une seule création de base test ; la série est **96/96 PASS, 0 erreur/échec/skip**, 83.345 s dans le runner, 399 s wall de la commande incluant migration. Les 96 identifiants réellement vus dans le journal `-v2` correspondent exactement, ordre compris, à la collecte combinée ([preuve](pg-services-extrait.txt)). Exit 0 et arrêt de l'instance confirmés. On évite deux reconstructions du schéma, mais la durée CI à froid et les gains relatifs sur GitHub seront mesurés après publication ; pas de comparaison temporelle prétendument contrôlée entre deux machines. La réorganisation du workflow relève de M29 ; aucun changement des assertions Services.

## 3. Les trois résiduels exacts, reproduits localement

```sh
python manage.py test -v2 \
  intelligence.test_connection_management_api.ConnectionManagementAPITests.test_missing_server_encryption_config_never_stores_plain_key \
  intelligence.test_i2_provider_registry.IntelligenceProviderRegistryTests.test_provider_timeout_is_controlled_unavailability \
  core.test_operational_readiness.BackupDatabaseTests.test_backup_database_creates_integrity_checked_database \
  intelligence.test_c8_platform_creation_concurrency.PlatformConcurrentConnectionTests.test_distinct_platform_operators_cannot_create_duplicate_provider
```

SQLite en mémoire, base migrée et isolée. Résultat exact : **4 tests, 1 PASS, 2 FAIL, 1 ERROR**, témoin `BackupDatabaseTests` qui passe puis démonstration de la disparition du rôle migration-seeded dans le `TransactionTestCase` suivant ; les mêmes noms et causes que le full CI. Voir [extrait du journal](sqlite-baseline-extrait.txt).

| Test | Cause constatée | Correction et contrôle conservateur |
|---|---|---|
| `test_missing_server_encryption_config_never_stores_plain_key` | Catalogue ancien ne distinguant pas les 4 offres externes et les 50 simulations locales désactivées apparues dans le contrat de démonstration. Toutes les offres étaient à tort attendues inconnectables sans clé de chiffrement. | Les 4 offres externes reconnues restent inconnectables et un POST Tavily renvoie 503, aucun canal réel ni credential. Une simulation `demo-*` exige un consentement (refus 400 sinon) ; créée uniquement en tant que simulation, elle reste `enabled=false`, `usable=false`, `external_execution=false`, sans route active, sans credential, sans provider dans le registre runtime, inaccessible à un autre Profil (404). Aucun vrai fournisseur. |
| `test_provider_timeout_is_controlled_unavailability` | Attente historique du nom d'exception Python `ProviderUnavailable` ; le contrat C5/C8 rend la catégorie publique `network_unavailable`. Le transport mocké renvoie TimeoutError. | Vérifier `available=false` et `network_unavailable`, absence de résultat/provider et une seule invocation du transport mocké. Pas d'exception brute ni retry induit. |
| `test_distinct_platform_operators_cannot_create_duplicate_provider` | `TransactionTestCase` exécute `setUp` même avant le skip SQLite de la méthode ; après un autre flush non sérialisé, catalogue Authorization de migration vidé. | Préparer le catalogue exact via migration existante `authorization.migrations.0002_seed_roles_and_backfill.seed_and_backfill` comme les fixtures historiques subscriptions/loyalty. Les grants, l'autorité Platform et la course réelle PostgreSQL d'un succès/un doublon restent inchangés, sans mock. Pas de `serialized_rollback` collision-prone ni skip nouveau. |

Sources exactes à la référence de travail : [contrat C5](https://github.com/TraditionLearningCommunity/makolo/blob/59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0/docs/architecture/c5-intelligence-consumption-discovery-actions-web-flutter-2026-11-02.md#L32), [contrat C8](https://github.com/TraditionLearningCommunity/makolo/blob/59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0/docs/architecture/c8-interoperability-operational-closure-2026-11-02.md#L101), [contrat des simulations](https://github.com/TraditionLearningCommunity/makolo/blob/59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0/docs/testing/makolo-demo-dataset.md#L428), [fixture subscriptions de référence](https://github.com/TraditionLearningCommunity/makolo/blob/59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0/subscriptions/test_lot5_team_concurrency.py#L25). Aucune modification du contrat.

## 4. Contre-épreuve PostgreSQL et défaut de verrouillage distinct

Le candidat de correction des fixtures seul a été exécuté avec les suites adjacentes, sous PostgreSQL 16.16 synthétique distinct (UTF8) :

```sh
python manage.py test -v2 \
  intelligence.test_connection_management_api \
  intelligence.test_i2_provider_registry \
  intelligence.test_m9b_provider_resilience \
  core.test_domain_event_concurrency.DomainEventProcessorConcurrencyTests.test_two_processors_do_not_deliver_same_event_twice \
  intelligence.test_c8_platform_creation_concurrency.PlatformConcurrentConnectionTests.test_distinct_platform_operators_cannot_create_duplicate_provider
```

**20 PASS, 3 ERROR, 0 skip, 23 tests en 9.424 s**, wall 325 s avec migration, exit 1. Les trois résiduels historiques passent réellement, y compris la concurrence Platform après un `TransactionTestCase` non sérialisé qui vide le catalogue (et le test de consommation d'événement précédent passe). Mais les tests adjacents `test_catalog_and_profile_lifecycle_are_real_but_secret_free`, `test_owner_scoped_connection_is_consumable_by_existing_runtime_registry`, `test_reactivation_and_rotation_invalidate_stale_health_checks` révèlent le même défaut réel de PostgreSQL, `FOR UPDATE cannot be applied to the nullable side of an outer join`. Voir [preuve négative distincte](pg-intelligence-verrou-rouge.txt).

Dans `intelligence/connection_management.py`, `update_connection` exécute `select_related("profile", "space").select_for_update()` ; ces deux FK ont une nullabilité imposée par les trois scopes propriétaires. `disconnect_connection` utilise la requête identique ; il n'est pas atteint dans la suite rouge à cause de la mutation antérieure, ce qui est distingué de la reproduction effective sur `update_connection`. La correction déterministe, isolée de la correction des fixtures, consiste exclusivement à utiliser `select_for_update(of=("self",))` dans ces deux opérations atomiques. Le verrou porte sur la ligne `ProviderConnection` propriétaire et l'accès aux objets de scope est maintenu. `_assert_management` est inchangé et reste vérifié après le verrou ; aucun droit, route, comportement externe, statut fournisseur, secret, migration ou nouveauté IA. Le contrat C4/C8 des connexions existantes et du retrait local est préservé. Les tests supplémentaires dans les mêmes méthodes vérifient : refus d'activation/ajout de clé sur simulation, retrait d'une simulation strictement par son propriétaire, refus d'un membre non mandaté sur Space et d'un propriétaire d'Espace sur Platform (PATCH/DELETE), mutation et retrait par les propriétaires autorisés des trois scopes et conservation de l'autorité. La course PostgreSQL de création Platform et le refus de doublon sont inchangés.

## 5. Reprise SQLite des trois résiduels

La même commande exacte de la section 3 a été rejouée après réconciliation des fixtures, avant correction du verrou PostgreSQL et extension des assertions mutation. Résultat **3 PASS, 1 skip conditionnel historique PostgreSQL, 0 fail/error** sur les 4 méthodes, 273 migrations, runner 1.246 s, wall 312 s, exit 0. Le skip était déjà présent dans la méthode C8 ; il devient enfin atteignable sur SQLite après réparation du `setUp` et ne représente pas une nouvelle exclusion. La vraie course a déjà passé PostgreSQL dans la contre-épreuve précédente. Voir [preuve SQLite](sqlite-fixtures-vert.txt). Aucune prétention à une réexécution locale du full Django de 4 498 méthodes.

## 6. Requalification du candidat final et verdict

La même commande PostgreSQL de la section 4 a été rejouée après la modification, sur une nouvelle base synthétique, **23/23 PASS, 0 échec/erreur/skip**, 273 migrations, 9.114 s runner, wall 347 s, exit 0. Les 23 IDs effectivement vus dans les deux journaux correspondent exactement, dans le même ordre ([preuve finale](pg-intelligence-verrou-vert.txt)). Les refus et mutations des trois scopes, la rotation des clés synthétiques, l'état de santé invalidé, le retrait des seules connexions autorisées, la non-divulgation des credentials et la véritable course concurrente de création Platform après flush sont tous réellement exercés. Le refus d'activation et de clé externe sur une simulation, et le retrait via le seul propriétaire, sont vérifiés. Aucun fournisseur réel ni service IA n'est appelé ; les quelques passerelles historiques sont exercées avec des transports mockés uniquement. Validation `manage.py check` : OK ; `manage.py makemigrations --check --dry-run` : `No changes detected`; `git diff --check` : OK. Les bases temporaires sont détruites et les instances arrêtées.

Le candidat modifie quatre fichiers, pas de changement des workflows dans ce delta :

- `intelligence/test_c8_platform_creation_concurrency.py` : fixture canonique après flush (`a50ddbdedcd1586530284a3039081e9497682c68`).
- `intelligence/test_connection_management_api.py` : distinction simulation/externe et assertions négatives renforcées sur les trois scopes (`ad0019fa4c06d157e2cb62681b5aa09fc3ad8679`).
- `intelligence/test_i2_provider_registry.py` : catégorie publique de timeout et garanties renforcées (`39e67fce02905a16ff94e0f70a35b388274cf16d`).
- `intelligence/connection_management.py` : verrou propriétaire sur la ligne seule, rechecks et autorité inchangés (`ec003266654893dd1ee862b19059ccad66344b49`).

Les blobs de base de ces quatre fichiers ont été revérifiés identiques sur le HEAD P48 publié `81b747d6535cb51a33ec955d71ac184334cd84c5`, main inchangé par ce travail. Le correctif runtime de verrou est distinct du correctif fixtures ; aucune mise en production, publication de branche ou modification de protection ne découle de ces preuves. Pour reproductibilité : paquets PostgreSQL téléchargés depuis le dépôt HTTPS officiel `apt.postgresql.org`, `16.16-1.pgdg13+1`, SHA256 des octets de server `0919e9b48eec8c0fad263ffc9443a2d5ae85a304df1bf06acbede67ad2260067`, client `67f09aad40784836121a9d5ddf21d3153bd62104b209176db01924015b2510b9` ; pas de revendication de signature vérifiée. Python 3.12 local n'est pas le 3.13 du runner GitHub.

La qualification ciblée est défendable ; aucun total artificiel ne mélange les 96 Services, les 4 SQLite et les 23 PG. Le full Django (4 498 tests à la référence), les gates CI exactes après intégration, les tests matériels, les intégrations externes et la sécurité supply chain Pillow restent des qualifications distinctes. Aucune suppression ni neutralisation de test et aucune nouvelle exemption. Le skip SQLite historique C8 devient atteignable plutôt que d'échouer au setup ; il faut conserver son exécution réelle PostgreSQL dans les futures qualifications sélectives. Le regroupement Services relève de M29 avec ses preuves ci-dessus.
