# Convergence backend PP08 / Q07 / M29 — 31 décembre 2026

Référence de départ #522 : `85ee1e74fddcbe68aad78d9a2641d7192aec98c6`. Candidat de convergence détaché, sans mise à jour de référence.

## Réconciliation

| Chaîne | Références exactes | Périmètre et preuve |
|---|---|---|
| PP08 | `0a72e4f5d3496fdc11a5ee284b9c43f5160ccd47` → `dc2a3e085f2c9ea9a70d2ee61964abb1d20a7786` | [Révocation, délivrance manuelle et confidentialité personnelles](PP08-LECTURE-ACCES-OPERATEUR.md). Confirmations strictement owner/actor, sélection privacy-safe sans e-mail obligatoire, Access/Credential/Use distincts, capacité canonique. Qualification partielle uniquement. |
| Q07 | `7365f3d69bd7be3b245aea71c2bca85d1cc93ed9` → `3864d58fd4ee320cb4263d170d7b591af36c6935` | [File de validation indépendante](../../implementation/functional-completion-2026-12-28/Q07/RELATION-REVIEW-QUEUE-20261231.md), [qualification des cinq portes](../../implementation/functional-completion-2026-12-28/Q07/QUALIFICATION-CINQ-PORTES-20261231.md). Les décisions owner accessibles ne constituent ni preuve d'identité commune ni fusion autorisée ; les cinq portes demeurent non levées. |
| M29 | `6fc2e06a54295450ddf85f095348fe94e71eac0a` | [Mutualisation des initialisations du shard catalogue Subscriptions](../../ux/makolo-2027/implementation/M29-SUBSCRIPTIONS-CATALOG-RUNTIME.md). Aucune classe de test ou qualification retirée. |

Les 24 chemins finaux de ces trois chaînes correspondent aux OIDs GitHub des candidats respectifs ; seuls les recouvrements internes à PP08 sont les évolutions successives prévues. Aucun chevauchement d'écriture entre chaînes PP08, Q07 et M29. Les 3 262 blobs backend non documentaires/non Flutter du socle, avec les substitutions attendues, ont été comparés dans la copie de qualification sans écart. Les preuves des chaînes et toutes les autres entrées de la [matrice PP01–40](MATRICE-SUIVI-PP01-40.md) sont conservées ; seule la ligne PP08 est actualisée. Deux chemins documentaires supplémentaires : cette preuve et cette matrice.

## Qualification effectivement exécutée sur l'union

Base SQLite synthétique fraîche, migrations historiques de test, aucun accès à une base réelle. Une seule invocation :

```sh
python manage.py test access.test_personal_grants access.test_personal_managed_accesses access.test_manual_grants activities.test_personal_activity accounts.test_q07_relation_review
```

**37 nominaux, 36/36 exécutés réussis, un ignoré explicitement réservé aux verrous PostgreSQL**, en 6,969 s hors initialisation. Le cas ignorant est la concurrence de deux décisions de validateur pour une même révision ; il n'est pas déclaré testé. Django check sans anomalie, `makemigrations --check --dry-run` sans dérive.

M29 : PyYAML BaseLoader compare le workflow entier, identique hors les trois étapes regroupées en une. Les dix labels et leur ordre restent identiques. Découverte locale avec `DiscoverRunner.build_suite` pour les trois groupes puis leur regroupement : **96 IDs distincts, même multiset et même ordre**. Aucun test de ce shard exécuté dans cette vérification, aucun rerun CI. Le gain de durée, l'isolation runtime et PostgreSQL du regroupement restent à mesurer sur le candidat effectif.

## Limites et suite

Les résultats historiques restent attribués à leurs SHAs ; la convergence ne les convertit pas en certification de la CI complète. Pas de PostgreSQL, Flutter, Samsung ni recette navigateur indépendante sur ce candidat. PP08 reste partiel pour les autres chemins légitimes de délivrance, les refus distincts selon contrat et la concurrence physique. Q07 reste une préparation sans exécution de fusion. Aucun test affaibli, aucun changement de données réelles, aucune nouvelle publication ou déploiement.

## Extension Flutter et preuve CI du socle exact

Le workflow général du socle `85ee1e74fddcbe68aad78d9a2641d7192aec98c6` est [terminé avec succès](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333465) : 4 736 tests Django nominaux, 101 ignorés, aucune erreur ni échec (2 954,076 s), six partitions PostgreSQL réussies et 179 scénarios Web réussis, 2 ignorés. Le [workflow Mobile CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333452) a validé le format, l'analyse statique, 13 tests ciblés puis la suite de 1 784 tests. Ces volumes ne sont pas additionnés. Bilan des 19 workflows : 17 réussis, [Subscriptions annulé](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333408) après environ 18 minutes (cause compatible avec le délai du shard catalogue), et [Security supply chain](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333364) rouge sur Pillow. Aucune recette physique ni acceptation de release n'en découle.

L'union backend initiale est `378770b4433ed1a9e678511982b47520a02a2b48` (qualification ci-dessus). Elle a reçu deux extensions successives PP08, sans réécriture des propriétaires : `f4a5938690d936e72a2a733e0ee3a12c6efd71e8` (lecture/révocation Flutter ; 14 tests ciblés et 50 de régression, 18 SQLite) puis `48481e94d490b34cf16f4a8ed5b58250e8e7e4fb` (délivrance Flutter ; 23 tests ciblés, dont 9 délivrance, 8 lecture/révocation et 6 activité, et 19 SQLite). Les derniers tests incluent les premiers parcours ; ne pas sommer ces suites. Le candidat final est vérifié à 5 027 blobs Git, analyse Flutter 7 fichiers sans anomalie, format 733 fichiers sans changement, contrôle Django et absence de dérive des migrations. L'accès au contenu owner et les conséquences métier restent contrôlés par le serveur ; le client ne prétend pas avoir réussi si l'accusé de réception est incertain. Aucune transaction réelle ni nouvelle autorité.

Les nouveaux tests PostgreSQL, les programmes CI sur le candidat et la recette Samsung ne sont pas exécutés à cette date. La qualification du regroupement M29 reste attendue sur le shard catalogue réel, et plusieurs voies d'accès admissibles PP08 restent à examiner. L'exécuteur transversal Q07 ne devient pas autorisé par cette convergence. Le candidat constitue du travail de #522, pas une version finale ni un déploiement.

## Convergence suivante — référence CI et travaux PP11–20 / M29 / MC-3

Référence distante #522 effectivement qualifiée par CI : `33ed412e93724214c41d568c156608c4b4acae3c` (résultats consultés le 31 décembre 2026 / nuit du 1er janvier 2027). Les résultats ci-après ne sont **pas** attribués au candidat ultérieur.

- [CI générale](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53044364955) : 10 jobs réussis, 1 ignoré car réservé à l'agrégation main. Django **4 754 tests nominaux**, 101 ignorés, aucun échec/erreur (2 563,104 s). E2E Web **179 réussis, 2 ignorés**. Six partitions PostgreSQL terminées avec succès : identity 247 ; services 96 ; commerce 24 et 85 ; ops-events 30 et 8 ; ops-commerce 25 et 40 ; ops-product 17, 17, 22 (dont 2 ignorés), 36. Les volumes sont des exécutions, pas un total de tests uniques.
- [Conversation PostgreSQL](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53044365052) : **227/227**, aucun ignoré/échec. [Subscriptions](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53044364839) : trois partitions réussies (catalog-runtime 96, transitions-security 25 et 186, ux-concurrency 49 et 9). Le regroupement catalogue introduit précédemment a effectivement terminé sur cette référence.
- [Mobile CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53044364957) : analyse sans anomalie, 13 tests ciblés et suite de 1 801 tests réussie (ne pas additionner les suites). [APK DEV](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53044364821) : build et upload d'artefacts réussis, rafraîchissement public Vercel ignoré. Cette preuve ne vaut ni recette Samsung ni version commerciale.
- **18/19 workflows réussis**. [Security supply chain](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53044364982) rouge sur Pillow (audits Python runtime et agents), les autres contrôles de ce workflow réussis. Anomalie toujours ouverte ; pas d'affaiblissement de contrôle, pas d'acceptation de release ni fusion main.

Le candidat d'union `cc67141810c2b398cfcb5722b3b4e1abcfd40ac6` (arbre `5df2781d05e54f4293a9af97ed934615c9c1ac61`, 5 032 blobs) est un descendant de 33ed, 12 commits d'avance et aucun retard au dernier contrôle, 19 chemins changés. Travaux et preuves : [PP11/14](PP11-14-RACCORDEMENTS-FLUTTER.md), [PP18–20](PP18-20-ACCES-DEMARCHES-OBJECTIFS.md), [M29 ops-product](../../ux/makolo-2027/implementation/M29-OPS-PRODUCT-DATABASE-REUSE.md), [MC-3](../../ux/makolo-2027/implementation/REGISTRE-CLOTURE-PRODUIT.md) et [matrice](MATRICE-SUIVI-PP01-40.md). Les 19/19 tests d'interaction Flutter et le rejeu historique Django 1/1 avec statiques E2E sont attribués à l'union antérieure 78c8295, pas à une CI complète du candidat. La preuve MC-3 SQLite/médias reste partielle. L'intégration de travail sur #522 ne signifie ni fusion dans main, ni déploiement, ni validation des recettes physiques, ni levée des gates produit. La CI de la prochaine référence devra être observée séparément.
