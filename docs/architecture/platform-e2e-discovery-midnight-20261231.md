# #539 — Qualification E2E Discovery au changement de jour local

Base exacte `a662791b3962badb77e7a7c8a87cc832e964564f`. [Run CI 53043990776, job 164250028248](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53043990776/job/164250028248). Le test Chromium desktop « discovery finds Event and Transport by place and date » démarre à 21:55:45 UTC et réussit ; Firefox démarre à 22:00:23 UTC et échoue à 22:00:32 sur absence de Discovery Event E2E pour `when=tomorrow`. Le passage 22:00 UTC correspond au changement de date à Lubumbashi, timezone du navigateur, du lieu et de la fixture. Le code runtime du moteur de recherche n'est pas modifié dans cette tranche.

## Cause reproduite et correction

`prepare_discovery_e2e` est une commande réservée à IS_E2E. Elle créait auparavant les Occurrences du jour suivant **au moment du seed**. Le serveur interprète correctement « demain » à l'instant de chaque demande. Si le seed et les derniers scénarios de navigateur sont séparés par minuit, les données de la fixture ne couvrent plus le lendemain demandé.

Le nouveau test `discovery/test_e2e_midnight_fixture.py` appelle réellement `prepare_transport_e2e` et `prepare_discovery_e2e` dans une base synthétique et place l'horloge de seed au 31 décembre 2026, 23:55 Africa/Lubumbashi. Il interroge le vrai moteur `search_occurrences` avant ce minuit puis au 1er janvier, 00:05, avec le même filtre place+tomorrow et la même base. Sur l'ancien code, le premier instant réussit, le second ne retrouve aucun résultat : **1 test, 1 sous-échec (0,414 s)**. C'est le comportement précis observé dans le job Firefox ; pas un défaut d'interprétation de la date serveur ou du navigateur.

La fixture couvre désormais deux jours successifs, distincts, sous la même Activity Event et le même TransportService, avec vrais horaires, offres/capacités et départs canoniques. Elle fixe explicitement la timezone Lubumbashi. Les références opérationnelles de Transport sont distinctes ; les Occurrences Unlisted et Private sont aussi présentes les deux jours afin que les contrôles négatifs restent significatifs à chaque instant. Aucun contenu n'est dupliqué en Activity séparée, aucune date/autorité n'est inventée par la Presentation, aucun changement de contrat métier ou de modèle. La durée maximale du parcours E2E est très inférieure à un jour ; il ne s'agit pas de générer des dates indéfiniment. Les assertions Playwright existantes `when=tomorrow`, type, date, visibilité, réservation et retour restent inchangées, aucun retry ni timeout ajouté.

Le test vérifie maintenant que chaque recherche retrouve une seule occurrence correspondante par Activity, à la date locale effectivement demandée, avec `matching_count=1`, PK exact de l'Occurrence du jour, Event et Transport présents, Unlisted et Private absents. Les deux dates distinctes des fixtures cachées et Event sont également vérifiées en base.

## Qualification

Le contexte runtime local provient de a662 ; 2586 blobs non documentaires/non mobiles de ce tree présents. Hors fixture candidate, seule une spec E2E Platform Subscription en travail parallèle différait dans la copie (non impliquée/exécutée par la présente qualification et non incluse dans ce commit). Les deux fichiers du candidat correspondent aux blobs réellement testés.

- GREEN : `manage.py test discovery.test_e2e_midnight_fixture discovery.tests`, **13/13 réussis**, 1,142 s hors migrations, aucun ignoré, échec ou erreur, contrôle système sans anomalie.
- Base SQLite de test isolée, migrations historiques appliquées puis DB détruite ; dates synthétiques et aucun compte réel, navigateur ou opération réseau.
- Firefox/Chromium réels et CI restent à rejouer sur le candidat agrégé ; aucun succès de navigateur ni CI n'est revendiqué. Le défaut Scanner et les défauts de mise en page Platform Subscription sont distincts et ne sont ni corrigés ni masqués ici. Aucune modification de ref, workflow ou déploiement.
