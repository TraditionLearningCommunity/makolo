# M29 — Mutualisation conservatoire des qualifications Scanner, Operations, Analytics et billetterie

Référence applicative `33ed412e93724214c41d568c156608c4b4acae3c` (#522), candidat de documentation préalable `49fb524c9667bd79d15f0f6f5e56e9d483c22def`. Suite du [référentiel qualification M29](M29-CI-QUALIFICATION.md) et de la [preuve Subscriptions](M29-SUBSCRIPTIONS-CATALOG-RUNTIME.md). Le workflow CI général reste indispensable ; ne pas le remplacer par les voies spécialisées.

## Coût effectivement observé

[Run CI du SHA 85ee1e7, 53035333465](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333465), [job postgresql-ops-product 164221463103](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333465/job/164221463103). Ce job a conclu success avec 4 créations/destructions de DB, aucun échec. Le workflow `.github/workflows/ci.yml` est identique entre 85ee1e7 et 33ed412e (OID b912af0785ad418c5d94a10927af9af559d958e0) ; le job nouveau 164251252076 était encore en cours au moment de l'étude et n'est pas déclaré vert.

| Groupe historique | Création DB → résultat | Résultat/temps corps tests |
|---|---:|---:|
| CRM, audiences, Promotions et concurrence | 20:50:47.321→20:54:12.127Z, 204,806 s | 17/17, 11,328 s |
| Scanner canonique, Operations, Analytics | 20:54:14.269→20:57:32.391Z, 198,122 s | 17/17, 3,999 s |
| Readiness opérationnelle (incluant sauvegarde) | 20:57:34.576→21:01:00.443Z, 205,867 s | 22 nominaux, 20 exécutés, 2 ignorés, 0,770 s |
| Scanner, billets et sécurité billetterie | 21:01:02.783→21:04:58.185Z, 235,402 s | 36/36, 15,979 s |

Le coût observable entre création DB et fin tests ordinaires, hors corps annoncé, est 194,123 s et 219,423 s pour les groupes Scanner/Operations/Analytics et Scanner/Tickets respectivement. Fusionner leurs invocations pourrait éviter une reconstruction et donc environ 3 min 14 à 3 min 39 dans des conditions comparables ; ce n'est pas un gain déjà mesuré du candidat.

## Choix minimal et limites d'isolation

Conserver **séparés** le groupe CRM/Promotions avec ses deux TransactionTestCase de concurrence et le groupe readiness avec ses tests de sauvegarde (TransactionTestCase, réservés SQLite par leur contrat). Ne pas les mélanger aux autres tests en l'absence de nouvelle preuve d'isolation PostgreSQL. Mutualiser seulement les deux groupes ordinaires de lecture/actes propriétaires Scanner-Operations-Analytics et Scanner-Tickets, composés exclusivement de TestCase/APITestCase (transactions Django). Le groupe ordinaire combiné reste à la position du premier groupe qu'il remplace ; readiness est ensuite toujours une invocation indépendante et une DB fraîche. Les étapes avaient originellement des DB distinctes ; il n'existe pas de dépendance de données inter-groupes. L'étude des six modules constate des fixtures locales par test, aucun TransactionTestCase, flush global, modification durable de configuration, subprocess, écriture de fichier explicite ou appel externe des tests. Les services éventuellement producteurs de notifications restent sous la configuration synthétique et le même runner test ; aucune remise externe ou traitement worker ajouté. Le groupe readiness manipule des paramètres et des sauvegardes synthétiques dans ses propres tests/TemporaryDirectory ; maintenir l'isolation de son invocation. Le changement de position de la billetterie par rapport à readiness doit néanmoins être qualifié par le prochain vrai job, pas présumé sans risque de contamination de processus.

Aucune suppression de tests, aucun changement de matrice/triggers, permissions, environnement, durée 30 min, migrations, contrôle sécurité, autres workflows ou déploiement. Pas de keepdb, de test skip supplémentaire ni de réduction de couverture. Les deux autres groupes gardent leurs commandes exactes et leur ordre relatif. Si la qualification révèle un effet d'état global, diagnostiquer la cause avant intégration définitive.

## Vérification de l'inventaire et préparation du test

Les 13 fichiers de tests des quatre groupes ont exactement les mêmes blobs sur 85ee1e7 et 33ed412e ; les 13 OID de la copie locale de découverte sont identiques à 33ed412e. Le reste du backend local est la référence précédente 85ee1e7 : il ne s'agit donc pas d'une exécution du runtime exact actuel. Collecte de tests via `DiscoverRunner.build_suite`, Django 5.2.20/Python 3.12 en configuration SQLite synthétique sans lancement de la suite, aucun accès à une base réelle :

- Groupe 1 : 17 IDs (15 TestCase, 2 TransactionTestCase-only).
- Groupe 2 : 17 IDs TestCase.
- Groupe 3 : 22 IDs (10 TestCase, 10 SimpleTestCase, 2 TransactionTestCase-only).
- Groupe 4 : 36 IDs TestCase.
- Candidat combiné 2+4 : **53 IDs TestCase, même ordre exact** que l'ancienne concaténation. Multiset global avant/après : **92 IDs distincts identiques**, 13 labels. Le nombre d'ignorés en PostgreSQL doit être comparé au runner réel (les deux tests de sauvegarde SQLite sont historiquement ignorés sur PG).

PyYAML 6.0.5 SafeLoader et BaseLoader : parse réussi ; hors remplacement des 4 étapes de tests par 3 dans le seul job postgresql-ops-product, structure intégralement identique. Les commandes CRM+concurrence et readiness sont préservées à l'identique. Nouveau groupe : 

```sh
python manage.py test scanner.test_canonical_scope operations.test_canonical_scope analytics_app.test_canonical_metrics scanner.tests tickets.tests tickets.test_security
```

Critère de sortie : nouvelle CI sur SHA exact, 53/53 tests ordinaires réunis et les 17 + 22 nominaux des autres étapes, motifs d'ignorance conservés, 3 créations DB au lieu de 4, migrations historiques et timeout 30 conservés. Mesurer temps runner avant/après sans attribuer ce gain à un run ancien. **Aucun test PG ni nouvelle CI exécuté pour ce candidat** ; seules l'analyse des logs, la collecte d'IDs, le contrôle YAML et la lecture des tests ont été réalisés. Aucune référence distante modifiée, aucune production ni distribution.
