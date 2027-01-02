# Historique personnel : sérialisation bornée et relation métier préjointe

Base exacte `2125bacc7b6d1827df86275a9047352e50bae06a`. Optimisation indépendante Z12 des accès aux données, sans changement de schéma, autorisation, source métier, tri, dédoublonnage, pagination, état ou représentation.

## Diagnostic

Le détail de la page personnelle Historique combine deux collections owner (Access et Journey). Le fenêtrage SQL existant charge jusqu'à offset+limit de chaque famille ; l'ordre commun et la déduplication owner sont nécessaires. Le code sérialisait cependant tous ces candidats avant le tri et le slice final. Le vocabulaire métier teste aussi l'existence de `activity.obtention_details`, seule relation verticale 1 à 1 absente des jointures spécifiques de cette projection ; un accès ou une démarche générique induisait donc une requête ReverseOneToOne supplémentaire par candidat.

## Correction

Conserver exactement les selectors, les annotations, les compteurs, l'ordre de chaque famille et les quatre composantes de history_sort_key ; conserver le modèle ORM plutôt que la représentation au cinquième emplacement du tuple, puis appeler les mêmes sérialiseurs pour la fenêtre d'items réellement retournée. Ajouter la jointure de la seule relation `obtention_details` manquante au selector spécifique. Aucun nouveau lookup de relation, autorité ou vocabulaire. Les configurations/modes Obtention véritables restent déterminés par le mécanisme propriétaire existant ; pas de cache, nouvelle prédiction ou simplification de ces états.

Cette tranche borne le coût de **sérialisation** à limit ; elle ne transforme pas le fenêtrage SQL offset+limit en pagination cursor et ne prétend pas une lecture SQL constante en volume à offset arbitraire. Les authentiques modes Obtention peuvent encore générer des lectures dans le vocabulaire des items rendus.

## Mesures réellement exécutées

40 Access utilisés dont les AccessUse acceptés ont des dates métier propres, 40 Journey fulfilled avec dates métier alternées et indépendantes, Activity générique. Les deux pages (limite 10, offsets 0 et 30) restent identiques aux dix identifiants et types attendus d'après la chronologie des faits préparés. Vérifications état d'origine temporelle, représentation générique, couverture existante, total 80, has_more et no-store avant contrôle du coût. Contrôle indépendant avec vraie Obtention en mode BORROW, représentation `{"vertical": "obtention", "label": "Droit d'usage"}` conservée.

| Fenêtre | SQL RED → GREEN | Lire relation Obtention seule | Appels sérialiseurs RED → GREEN |
|---|---:|---:|---:|
| Page initiale 10 | 24→4 | 20→0 | 20→10 |
| Offset 30, limite 10 | 84→4 | 80→0 | 80→10 |

Soit −83,3 % / −95,2 % des requêtes dans les deux cas, −50 % / −87,5 % des sérialisations. Les résultats sont des coûts de requêtes et d'appels Python mesurés, non des estimations de temps/énergie en production. Les valeurs exactes de latence PostgreSQL dépendent du volume, du groupement et du plan SQL.

## Qualification

Sources projection, selectors, modèles liés, tri, vocabulaire et tests Z6 vérifiés hash Git exact sur base. Deux copies privées d'une base SQLite synthétique de tests (285 migrations enregistrées) via keepdb, sans donnée réelle. Le runner garde les migrations ordinaires ; pas d'attestation de migration intégrale depuis zéro.

- RED : 2 tests, contrôle Obtention PASS, 2 sous-échecs attendus du contrôle coût après assertions de résultats PASS ; 1,135 s.
- GREEN : **24/24**, 2 nouveaux + `core.test_z6_history_api` + `core.test_task29_history_boundaries` ; 4,937 s. Les tests Z6 existants contrôlent notamment égalité Web/API, tri à égalité temporelle, filtre/recherche/pagination, participants distincts, droits actuels vs historiques, time quality legacy, Journey+Access dédupliqués et absence de credential. Aucune assertion historique changée.
- System check sans problème. Compilation Python des fichiers touchés.
- SHA256 RED `5e781ea7bd4715ba602095da200bf61b2e7134b1724f5379269ee4f149b91815` ; GREEN `16ed5d8638ce9a7b0689b6c7393f4521c56a52c4b9b58b835fd56026d93c2cf2`.
- PostgreSQL, production, navigateur graphique et appareil non exécutés ; pas de modification du modèle, aucune migration.

```sh
python manage.py test core.test_history_window_cost --settings=qualification_settings --keepdb
python manage.py test core.test_history_window_cost core.test_z6_history_api core.test_task29_history_boundaries --settings=qualification_settings --keepdb
```
`qualification_settings` est dérivé du settings standard, avec exclusivement DATABASES.default.TEST.NAME pointant vers la copie synthétique.
