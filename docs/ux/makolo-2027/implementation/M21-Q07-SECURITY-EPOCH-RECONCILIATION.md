# Réconciliation M21.2–Q07 : preuves de sécurité et préparation

## Références et périmètre

- Base PR #522 vérifiée : `2136f6e0d0b31df3549294ab3a2c0078864af80e`.
- Deltas Q07 issus de l'objet `b53aeb5433ed79625e405abac3ff6c252385ddcc` sur la première tranche déjà publiée (`0740800`). Les 34 blobs de la tranche initiale concordent sur la base; 31 chemins supplémentaires examinés, 14 modifiés et 17 nouveaux, aucune collision de contenu ni de propriétaire.
- 33 chemins applicatifs/documentaires de candidat et tests (voir manifeste), arbre effectivement qualifié `5a4245d40bb60a5f58909bb72ab515284e013b3a`, objet `69b20d7fdc19d613b7c57a54e6025549acbc5632`. Les modifications postérieures à cet arbre sont uniquement la présente documentation et la preuve des essais.
- L'API M21 de logout, la fixture notifications adaptée à la rollback sérialisée et le test croisé existant sont conservés. Nouveau test `accounts/test_q07_epoch_m21_integration.py`: réception ancienne, registration plus récente, liaison propriétaire synthétique, consentement périmé, preuve nouvelle et révision de plan sans mutation Topics. Aucun test réel externe, aucune fusion, aucune publication de ref ni déploiement.

## Verdict local

| Essai | Résultat |
|---|---|
| PostgreSQL 16.2, nouvelle base de test, migrations complètes, destruction réelle | 47/47 PASS, zéro ignoré, 40,909 s d'exécution des tests, exit 0 |
| SQLite 3.55.0, nouvelle base mémoire, migrations complètes | 41 PASS, 6 tests PostgreSQL-only ignorés, 11,119 s, exit 0 |
| `makemigrations --check --dry-run` | No changes detected (précédent composite, seules quatre lignes de fermeture de fixtures changées depuis) |
| Registre deux gardes | 373 modèles; 317 relations; 97 champs indirects; 0 non classées / obsolètes directs et indirects |
| Migrations accounts0017, accounts0018, notifications0006 | exécutées sur les deux bases fraîches |

Python 3.12.16, Django 5.2.20. PostgreSQL sur loopback, extension pg_trgm compilée depuis source upstream correspondant à 16.2 utilisée dans le runner précédent. Aucune base réelle ni variable DATABASE_URL héritée.

### Négatifs conservés

1. Le premier composite (`7c22bdf`) a obtenu 47/47 assertions PostgreSQL, mais exit 1 à la destruction de la base (4 autres sessions). Quatre `finally` de workers Q07 dans les trois fichiers de tests owner utilisaient `close_old_connections()`, non garanti de fermer une connexion saine réutilisable. Remplacement explicite par `connection.close()` dans chaque worker, aucune assertion ni logique de production modifiée. Le rejeu PostgreSQL complet sur base fraîche démontre les tests et la destruction réussis.
2. SQLite premier composite 41 PASS/6 skip; un second essai `--keepdb` sur le fichier déjà flushé a constaté 2 erreurs de fixtures `group-owner` absent (39 PASS, 6 skip). Le rejeu sans `--keepdb`, sur base mémoire fraîche avec migrations, réussit sans créer de rôle manuellement ou modifier les tests métier. Cela n'est pas une certification de tous les modes de persistance de base de recette.

### Reproductibilité

Les tests ci-dessous ont été exécutés ensemble, sans exclusion. Les variables de connexion doivent pointer uniquement vers un serveur local synthétique; les migrations standards et la destruction du runner ne doivent jamais recevoir une base réelle. Les résultats des assertions, migrations et gardes sont reproduits dans [la preuve locale](M21-Q07-SECURITY-EPOCH-RECONCILIATION-PREUVES.md); les blobs comparés sont dans [le manifeste](M21-Q07-SECURITY-EPOCH-RECONCILIATION-BLOBS.json).

```sh
python manage.py test accounts.test_q07_security_epoch accounts.test_q07_identity_revision accounts.test_account_merge_consents accounts.test_account_merge_interest_choices accounts.test_account_merge_plan accounts.test_m21_q07_integration accounts.test_q07_epoch_m21_integration notifications.test_push_logout_generation --noinput --verbosity 2
python manage.py makemigrations --check --dry-run
python manage.py audit_account_merge --require-classified --require-indirect-classified
```

## Ce que ces essais permettent d'affirmer

Une liaison/déliaison propriétaire qualifiée invalide la preuve Q07 antérieure par epoch monotone; un logout tardif M21 n'invalide pas une registration push plus récente, ne rétablit pas une preuve périmée et ne modifie pas une disposition privée ou un checkpoint. L'ancienne session refresh est refusée, la plus récente reste utilisable dans ce contrat. La nouvelle preuve explicite ne rétablit pas la disposition privée obsolète; un nouveau plan d'observation peut être établi et les originaux ne bougent pas. Six tests réels de concurrence PostgreSQL éprouvent les transactions des propriétaires, non une simulation des verrous.

## Limites et portes ouvertes

La preuve de contrôle de deux comptes n'établit pas une identité commune suffisante pour un mandat. Le plan est advisory/non exécutable. Ni transfert global, ni équivalence identité civile obligatoire, ni fusion de comptes, ni mutation des patrimoines ne sont autorisés. Les règles de propriétaire, les validations tierces, l'identité commune, les flux non encore raccordés à l'epoch (administration et mutations bulk directes, autres mécanismes d'authentification, sessions/appareils, MFA le cas échéant) et l'exécuteur final restent hors qualification de cette tranche. Les classifications candidates ne constituent pas une fermeture. Les recettes Flutter/Samsung, CI cumulées, main et production restent distinctes de cette preuve locale.
