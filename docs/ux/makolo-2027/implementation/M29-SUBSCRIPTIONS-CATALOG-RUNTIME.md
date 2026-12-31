# M29 — Subscriptions PostgreSQL catalogue/runtime/éligibilité

Base exacte #522 : `85ee1e74fddcbe68aad78d9a2641d7192aec98c6`. Reprise du [plan M29](M29-CI-QUALIFICATION.md), notamment la mutualisation déjà qualifiée des reconstructions DB Services. Le workflow Subscriptions spécialisé et ses autres shards restent indépendants de CI générale, sans suppression de couverture.

## Anomalie observée, pas une erreur métier attestée

[Run Subscriptions 53035333408](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333408), [job catalog-runtime 164221462731](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53035333408/job/164221462731). Run collecté explicitement pour le HEAD 85ee1e7. Jobs transitions-security (164221462596) et ux-concurrency (164221462302) réussis. Catalog-runtime annulé près de sa limite de 18 minutes (runner logs du 31/12 20:45:24 à 21:03:36 UTC, hors file d'attente).

| Exécution historique (UTC) | Création DB de test | Dernier résultat | Durée création → résultat | Durée corps de tests rapportée |
|---|---|---|---:|---:|
| Catalogue | 20:50:43.165 | 20:55:02.780 | 259,615 s | 33/33, 6,587 s |
| S2 runtime | 20:55:05.378 | 20:59:24.329 | 258,951 s | 26/26, 5,901 s |
| S3 eligibility | 20:59:26.896 | 21:03:36.235, opération annulée | 249,339 s jusqu'à annulation | aucun résultat final attesté |

Les deux premiers passages ont chacun créé puis détruit une DB. Les étapes préalables d'installation, Django check, contrôle des migrations et migration du serveur avaient réussi. Temps création → résultat moins corps des tests : 253,028 et 253,050 s, quasiment identiques. La troisième initialisation a consommé presque cette même durée avant l'annulation. Les logs n'établissent aucun échec applicatif S3 ; ils n'établissent pas non plus son succès. Le timeout du job est 18 minutes, conservé.

## Correction minimale et alternatives

Remplacer les trois commandes `python manage.py test` du seul shard catalog-runtime par **une** invocation des dix labels d'origine, dans le même ordre. Elle conserve le PostgreSQL 16-alpine, le runner Python 3.13, les migrations historiques de la DB de test, le check de migrations et les autres shards/workflows (y compris concurrency, sécurité, fast draft et CI générale). Aucune dépendance, règle de merge, timeout, déclencheur, permission, test métier, flag d'ignorance ou configuration de déploiement n'est modifié. La chaîne garde son code de sortie normal : un échec d'un test rend le job rouge. Aucun `--keepdb`, `--no-migrations`, `--failfast` ou contournement.

Le gain attendu est d'éviter deux reconstructions de DB de test, potentiellement environ 2 × 253 s (8 min 26 s), dérivé des logs existants, **pas une mesure du candidat**. L'étape de migration préalable du serveur demeure. Alternatives écartées à ce stade : augmenter timeout (ne supprime pas le coût), multiplier des shards (reproduit installations/migrations), garder DB entre processus (modifie le scénario de création et les garanties de reprise), réduire la couverture ou réutiliser une preuve passée (non admissible). Si une divergence d'isolation réelle apparaît, réexaminer avec le propriétaire et résoudre la cause ; ne pas rendre le test artificiellement vert.

## Preuves avant publication

Fichier historique `.github/workflows/subscriptions.yml` OID `829ff98ec89a31628b9a4e824cf16e8cdb7ab319`, copie exacte comparée. YAML parsé avec PyYAML 6.0.5 SafeLoader et BaseLoader, workflow entier identique une fois mises à part les seules étapes catalog-runtime concernées ; 3 → 1 étape, même matrice, délai 18, dix labels identiques, ordre identique. Aucun autre paramètre changé.

Découverte concrète via Django 5.2.20/Python 3.12 dans configuration SQLite synthétique, `DiscoverRunner.build_suite` sur les trois groupes séparés puis union, sans lancer les tests ni utiliser une DB réelle :

- Catalog : 33 IDs, 33 TestCase ; S2 : 26 IDs, 26 TestCase ; S3 + requirements : 37 IDs, 25 TestCase et 12 SimpleTestCase.
- Union : **96 IDs distincts, même multiset et même ordre**, 84 TestCase, 12 SimpleTestCase, zéro TransactionTestCase-only, zéro indicateur de skip statique détecté. Les exigences utilisent des registres de test locaux ; aucun test TransactionTestCase impliquant flush de graines n'est découvert dans ces groupes. Les modules portent les mêmes fixtures/TestCase transactionnels ; aucun nouveau mélange avec les shards de concurrence. La collecte n'est pas une qualification d'isolation sur PostgreSQL, et la vérification de cache/état global au runtime reste nécessaire.

Commande candidate, prête à exécuter dans l'environnement PostgreSQL synthétique existant de ce shard :

```sh
python manage.py test subscriptions.tests subscriptions.test_funded_coverages subscriptions.test_funded_coverage_native_api subscriptions.test_coverage_native_api subscriptions.test_s2_runtime subscriptions.test_s2_grant_regressions subscriptions.test_lot3_enforcement subscriptions.test_s3_eligibility subscriptions.test_s3_requirement_validation requirements
```

Critère de qualification suivant : le job catalog-runtime exact du nouveau SHA doit terminer dans les 18 minutes, les 96 tests doivent être découverts et leurs résultats/éventuels motifs d'ignorance comparés avec la collecte ; le contrôle de migrations et les autres shards doivent rester actifs. Mesurer la durée réellement observée après changement ; vérifier que la suite regroupée n'a pas de contamination d'état et que les autres contrôles n'ont pas régressé. Les 59 tests du run historique restent attribués à 85ee. **Aucun test PostgreSQL nouvellement exécuté, aucun rerun distant déclenché, aucune CI candidate déclarée verte**, aucune ref ni production modifiée par le présent travail. Le contrôle est prêt pour intégration coordonnée M29.
