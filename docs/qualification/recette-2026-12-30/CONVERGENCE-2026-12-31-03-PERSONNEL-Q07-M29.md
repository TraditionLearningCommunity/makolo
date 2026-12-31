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
