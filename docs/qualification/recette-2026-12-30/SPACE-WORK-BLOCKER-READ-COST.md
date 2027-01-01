# Space Métier : un seul chargement des blockers actifs par famille G2

Base `b7f0f943718f54cb00f867e1d5281509382c004d`. Périmètre autonome d'optimisation des accès aux données (G2, Q08). Réutilise le propriétaire JourneyBlocker et les sections/handoffs Métier. Aucun changement de modèle, migration, source métier, autorité, transition, droits, politique de service ou contrat de réponse.

## Diagnostic et correction

Les deux collections Journey (inscriptions, dossiers de prestation) de la projection Space Work préchargeaient indistinctement les blockers historiques actifs, résolus et levés. Le classement `_journey_section()` recalculait ensuite `journey.blockers.filter(status=ACTIVE).exists()` pour chaque Journey classé, ce qui annule l'avantage du prefetch Django ; le rendu `_journey_item()` relisait le cache non filtré pour garder seulement les identifiants actifs. Les deux consommateurs sont internes à ce fichier et aux deux collections préchargées. Aucun besoin de charger texte, responsables ou détails historiques pour cette facette.

La correction emploie un prefetch filtré sur le même statut ACTIVE, avec les seules colonnes identifiant et Journey FK, dans un attribut temporaire spécifique à cette projection. Classement et affichage utilisent la même liste de faits actifs. L'ordre propriétaire des blockers (`-detected_at,id`) demeure inchangé. Le manager complet `journey.blockers` et tous les détails métier restent inchangés ; pas de cache transversal. La priorité des demandes SUBMITTED/PENDING_APPROVAL reste identique, y compris si un blocker est actif. Les selectors de visibilité et contrôles d'autorité individuels de service existent toujours et ne sont pas optimisés ici. Les autres sections et leur pagination ne changent pas.

## Mesures sur vrais appels HTTP Django isolés

Fixture : même Space/Activity, 24 inscriptions + 8 dossiers de prestation, 32 blockers actifs (deux par Journey pair), 64 historiques fermés (un resolved et un waived par Journey), comptes synthétiques owner et bénéficiaire. Les résultats attendus sont calculés indépendamment des appels : 2 demandes, 14 bloqués, 16 actifs, identité de chaque Journey, liste et ordre exacts des blocker IDs actifs, pas de PII du bénéficiaire ni libellé technique du blocker. Le signal post_init et la capture SQL sont scellés pendant l'appel.

| Mesure | RED | GREEN |
|---|---:|---:|
| Journeys rendus et classés | 32 | 32 |
| Blockers matérialisés | 96 | 32 |
| SQL touchant table JourneyBlocker | 32 | 2 |
| Total SQL de la projection | 146 | 116 |

Réduction de 93,75 % des requêtes vers les blockers et 66,67 % de leurs matérialisations, 20,55 % des requêtes totales de ce témoin. Les résultats sont en unités SQL et objets ORM, pas mesures de temps ou énergie de production. Le volume des Journey parcourus par la projection n'est pas modifié, et d'autres traitements owner peuvent conserver un coût croissant.

## Validation et limites
Sources runtime exactes vérifiées blob Git sur base (projection, vues, modèles, authorization/selector Services, composition Work, tests ZS3/G2). Copies isolées de base de test SQLite synthétique (285 migrations enregistrées), settings normal sauf chemin TEST.NAME privé ; aucun compte/donnée réelle. Runner keepdb normal, pas d'attestation de migration complète depuis zéro.

- RED : 1 échec attendu du contrôle de coût après toutes les assertions valeur/scope/ordre PASS, 1,250 s.
- GREEN : **45/45** (1 nouvelle régression + `organizations.test_zs3_space_work_api` + `organizations.test_space_work_group2`), 16,798 s. Vrais accès owner, refus ordinaires, dossiers mixtes, choix contexte et classification existante conservés. Aucun test historique affaibli.
- System check sans erreur, compilation Python. SHA256 journal RED `838dda1a2cc68abe28bf8b683ce958add0fb3dfbc9cb8636e4276aba7a72ae2d`, GREEN `c0596000938b703f9b8ecc19761784ad0af3ae70fa605c485ce2a50e85a5a25b`.
- PostgreSQL non exécuté localement (binaire serveur absent). Le même test utilise ORM standard, nombres de requêtes vers table et asserts de résultats, sans syntaxe SQLite spécifique. Préparé pour vraie suite PostgreSQL synthétique ; ne pas pointer vers un cluster contenant des données réelles. Seuls les résultats SQLite sont attestés.

Commandes de reproduction SQLite :
```sh
python manage.py test organizations.test_space_work_blocker_cost --settings=qualification_settings --keepdb
python manage.py test organizations.test_space_work_blocker_cost organizations.test_zs3_space_work_api organizations.test_space_work_group2 --settings=qualification_settings --keepdb
```
Qualification PostgreSQL préparée (sur DB strictement synthétique dédiée, variables locales déjà autorisées, base temporaire unique) :
```sh
DJANGO_ENV=test DJANGO_DATABASE_ENGINE=postgresql python manage.py test organizations.test_space_work_blocker_cost organizations.test_zs3_space_work_api organizations.test_space_work_group2
```
