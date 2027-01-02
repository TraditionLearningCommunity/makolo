# Qualification ciblée du pin Pillow 13.1.0 — 2 janvier 2027

Deux correctifs coordonnés, sans qualification de convergence : parents exacts #522 `914938bda7b1423151703bad52f56c2792456cd4` et #539 `74c4f2007a42905b3bfffd6e0db257c364b59091` (diagnostic F9 documentaire au-dessus de 0b4e213). Chaque `requirements.txt` conserve ses propres dépendances ; seul le double pin Pillow est remplacé par `Pillow==13.1.0`.

## Sources officielles et domaine supporté

- [PyPI 13.1.0](https://pypi.org/project/Pillow/13.1.0/) et [métadonnées JSON](https://pypi.org/pypi/Pillow/13.1.0/json) consultées le 2 janvier : HTTP 200, version 13.1.0, `Requires-Python >=3.11`, 84 fichiers. Wheel `pillow-13.1.0-cp313-cp313-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl` non yanked, SHA256 publié `1c15209a9b4597e39a83f3a125ffc84cb093b616e34ecd219cd42a37b250e626`, téléchargé et SHA256 mesuré identique ; wheel cp312 Linux x86_64 officiel non yanked `0bbe68f2344519f47dcadbe0e607936d6c0ff17296520e9538a0846bb61df7c2` (métadonnée seulement, non installé ici).
- [Advisory officiel GitHub](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) et [API](https://api.github.com/advisories/GHSA-rr9w-vmjp-9cg9) : CVE-2026-137940, plage `<= 13.0.0`. La 13.1.0 est hors de cette plage ; le champ `first_patched_version` de l'API, mise à jour datée du 22 décembre, reste nul au moment de la consultation. Le tag de [release officielle](https://github.com/python-pillow/Pillow/releases/tag/13.1.0) est disponible ; on ne déduit pas d'un champ absent une preuve technique supplémentaire. Aucune reproduction de vulnérabilité réalisée.
- Les deux `.python-version` et README exigent Python 3.13 ; les workflows Python inspectés utilisent 3.13. Les manifests dev/agents incluent `requirements.txt`, aucun autre pin Pillow détecté dans les manifests de dépendances et configurations. Le fallback 12.3.0 pour Python <3.11 est dans la plage affectée ; il est retiré, **pas** déclaré sécurisé. Le pin unique échoue à l'installation sur Python <3.11, hors runtime documentaire, plutôt que conserver un profil vulnérable. Ne pas réintroduire le fallback ni réduire les audits.

## Preuves locales — Python 3.13.5

Deux venvs propres et séparés, pas de modification des environnements existants. Le module ensurepip système est absent : création avec `--without-pip` et bootstrap pip dans un venv indépendant, sans modification du système. Installation de chaque manifest runtime exact avec Pillow13.1.0 et pip-audit ; `pip check` exit0 sur les deux, Pillow chargé 13.1.0 sous Python3.13.5. SHA256 des logs check identiques `c1b4fd1e9cc465a41060024da3d3ee86fc28ad84dc4c0dbb1e313430363fb005`.

Tentatives workflow exactes `python -m pip_audit -r requirements.txt` et `-r requirements-agents.txt` : échec avant audit sur cache HOME non writable ; nouvelles tentatives avec cache explicite dans le workspace, échec de création venv temporaire par ensurepip absent. Ce ne sont pas des résultats de vulnérabilité. Aucun contournement de contrôle, aucune exclusion d'advisory. Puis audit des environnements réellement installés (`python -m pip_audit --local --cache-dir <dossier isolé> --progress-spinner off`) : **exit0 pour chaque environnement**, `No known vulnerabilities found` (deux logs identiques SHA256 `15950a68a7ed99c59779717acefdceb3f69cfd31bde67d2c954f2a3cea4d7955`). Cet audit couvre runtime et outillage installé, pas encore la résolution exacte `-r` du workflow ; les profils optionnels agents et frontend, Bandit, pins/actions, PostgreSQL et CI centrale restent distincts.

Aucune modification du workflow security-supply-chain, aucune exception ni waiver, aucune donnée réelle, aucun service extérieur. Rejouer le workflow de sécurité inchangé et la CI appropriée à chaque branche sur les SHA publiés réels, puis sur le SHA convergé futur. Aucune fusion, production ou déploiement autorisé par cette preuve.

## Médias ordinaires — contrôles locaux effectivement exécutés

Sur chaque archive Git exacte du parent indiqué, seul `requirements.txt` a été remplacé par le pin candidat. Base SQLite de test neuve, media/static isolés, aucun provider/push et aucune entrée externe. Python 3.13.5, Django 5.2.20, Pillow 13.1.0. Tests ciblés identiques :

```sh
python manage.py test core.test_product_branding.ProductBrandingContractTests.test_branded_qr_is_a_valid_png_with_reasonable_size core.test_product_branding.ProductBrandingContractTests.test_unbranded_qr_remains_available core.test_product_branding.ProductBrandingContractTests.test_data_uri_contains_only_png_representation accounts.test_operational_hardening.UploadContentValidationTests.test_avatar_accepts_small_valid_image --noinput -v 1
```

Quatre cas normaux : QR PNG avec et sans marque, URI PNG, avatar image valide. **4/4 PASS sur chacun des deux parents**, zéro skip, zéro erreur ; corps des tests 0,028 s (#522), 0,024 s (#539), hors migrations/init ; `System check identified no issues`, destruction normale de la DB de test. Avertissement DRF `min_value` sur #539 seulement, sans échec. En complément, Pillow seul sur chaque venv : 4/4 transformations decode/redimensionnement de RGB PNG/JPEG/WebP et RGBA PNG de 32×24 synthétiques ; log identique SHA256 `3d0ee8d1aa887c1780940895f42ecf0ecf45be1a2107db6373c91f62b3b7036d`. Aucun test d'exploitation ni reproduction de vulnérabilité.

Log SHA256 #522 : `0a486843edd9692a8f95121ea98be14a6e3ddcad2de6b718d9af7aab4e2d2c2e`.

Log SHA256 #539 : `bdf73a6a46c1d957b7f06bef0fc25a0b4216a0a36fe1ee9f82689d9f82384d2b`.
