# Reproduction de la correction Backend Q01/Q02

Base applicative 2683041703637dc749edd0ce3e0a8f563e3ad02f, PR #522 (qualification documentaire ad19cfb84b37e9c06347debcff701cabf4d5a98a). Ne pas modifier les données utilisateurs ni utiliser de secrets de production.

## SQLite
Environnement de recette Python 3.12, Django 5.2.20, SQLite mémoire et fichiers locaux. Variables de services extérieurs absentes, courrier local de test. Depuis un environnement isolé avec les dépendances installées :

```bash
export DJANGO_ENV=test DJANGO_MEDIA_ROOT=/chemin/recette/media DJANGO_LOG_DIR=/chemin/recette/logs
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test commerce.test_native_activity_checkout_api commerce.test_native_checkout_api sharing.test_mark_inbound_bundle organizations.test_z15_workspace_api organizations.test_team_responsibilities accounts.test_passport_visibility_integration accounts.test_privacy_requests sharing.test_passport_reader_api core.test_now_continuation core.test_ongoing_continuation core.test_z4_me_capital_api
python manage.py test sharing.test_passport_pdf_layout
```

## PostgreSQL
La distribution locale PostgreSQL 16.2 était disponible mais incomplète : le démarrage sur socket Unix a été refusé par l'environnement, le démarrage TCP loopback a réussi, et les migrations se sont arrêtées sur `conversations.0011_exchange_search_index` faute du vrai `pg_trgm`. Il ne s'agit pas d'une erreur du modèle Django. Pour ne pas modifier ni ignorer la migration, le module officiel `contrib/pg_trgm` du code source PostgreSQL 16.2 a été compilé et installé uniquement dans une copie privée de l'engin. Le checksum publié du tar.bz2, vérifié avec SHA-256, est `446e88294dbc2c9085ab4b7061a646fa604b4bec03521d5ea671c2e5ad9b2952`. `pg_available_extensions` confirme pg_trgm 1.6. Source : https://ftp.postgresql.org/pub/source/v16.2/.

Utiliser en recette un cluster PostgreSQL jetable avec extension pg_trgm (et un rôle autorisé à l'installer). Dans cet environnement, serveur et tests s'exécutent dans la même invocation, sur 127.0.0.1 port 55441, base jetable `makolotest`, base Django de tests `test_makolotest`. Aucun accès distant. Exécuter les migrations et tests réels sans les remplacer par SQLite :

```bash
DJANGO_ENV=test DJANGO_DATABASE_ENGINE=postgresql DJANGO_DATABASE_NAME=makolotest DJANGO_DATABASE_USER=makolotest DJANGO_DATABASE_HOST=127.0.0.1 DJANGO_DATABASE_PORT=55441 DJANGO_DATABASE_CONN_MAX_AGE=0 \
python manage.py test --keepdb commerce.test_native_activity_checkout_api commerce.test_native_checkout_api organizations.test_z15_workspace_api organizations.test_team_responsibilities accounts.test_google_native accounts.test_passport_visibility_integration accounts.test_privacy_requests accounts.test_g1_profile_foundations accounts.test_g3_public_profile accounts.test_web_profile core.test_mobile_api_contract.MobileMVPAPIContractTests.test_password_forgot_is_non_enumerating_and_reset_uses_secure_token core.test_z4_me_capital_api sharing.test_passport_reader_api sharing.test_g6_passport sharing.test_mark_inbound_bundle.MarkInboundBundleTests
```

## Dépendances vérifiées

- pypdf 6.21.4 concerné par CVE-2026-150312 (https://github.com/py-pdf/pypdf/security/advisories/GHSA-vxwm-8m4v-3m2w, corrigé >=7.2.0) ; d'autres correctifs sont intervenus depuis : https://github.com/py-pdf/pypdf/security/advisories/GHSA-q6rc-4jr6-xr5p (>=7.3.1) et https://github.com/py-pdf/pypdf/security/advisories/GHSA-rv89-cpj4-746j (>=7.4.2). Version 7.4.2 publiée sur PyPI le 19 décembre 2026, Python >=3.10, roue installée séparément via JSON officiel https://pypi.org/pypi/pypdf/7.4.2/json (SHA-256 `50c057d2928b337757944aff50d9da4f72666381f9f94f3684f490f1380bd3f7`). Régression PDF exécutée avec cette version effectivement installée, sans modifier le venv partagé. Aucun avis de sécurité ignoré.
- Pillow 13.0.0 concerné par CVE-2026-137940, correctif 13.1.0 annoncé (https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9). La version corrigée n'est pas publiée au 28/12/2026 ; ticket amont de publication au 02/01/2027 : https://github.com/python-pillow/Pillow/issues/10276. Les sources Python du dépôt ne font aucun appel direct à ImageMath, vecteur indiqué par l'avis. Cette recherche statique ne suffit pas à déclarer l'ensemble du graphe transitif indemne. Ne pas épingler une version inexistante, ni neutraliser l'audit : réévaluer dès qu'une version corrigée officielle est réellement disponible, puis exécuter les tests image/PDF et pip-audit.
- Audit npm : `npm audit --omit=dev --audit-level=high --package-lock-only --json` du lockfile d'origine. Résultat serveur enregistré : 31 dépendances de production, aucune vulnérabilité rapportée (0 dans toutes les catégories). Cela ne prouve pas l'absence de toute vulnérabilité et ne qualifie pas les modifications frontend indépendantes.

Contrôle direct des métadonnées PyPI le 28/12 : tableau `vulnerabilities` vide pour pypdf 7.4.2 ; Pillow 13.0.0 expose GHSA-rr9w-vmjp-9cg9 avec `fixed_in=[]`. Cela confirme la disponibilité du correctif pypdf et l'absence de version Pillow corrigée signalée par l'index ; le contrôle complet pip-audit du graphe reste nécessaire.
