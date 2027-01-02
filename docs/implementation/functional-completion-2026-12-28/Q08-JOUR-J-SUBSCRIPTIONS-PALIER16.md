# Palier 16 — autorité Jour J, Live et abonnements

Base palier 15 préparée : 8167495be7a56ede46643f85d247836b77d61c1e. CI palier 14, run 52487954983, job E2E 162378607331 : 143 réussites, 30 échecs, 2 ignorés, sur 175. Six voies PostgreSQL, pr-fast et spec-kit réussies. La CI Django globale reste distincte ; aucune certification intégrale ou modification de l'intelligence reportée.

## Défauts fonctionnels réels

- Le sous-type M8C écrasait le lien Jour J établi par la classe propriétaire à partir de l'admission et du calendrier. Une Journey annulée sans accès proposait un lien qui était effectivement refusé au serveur (404). L'override est retiré : le lien est dorénavant celui du propriétaire. Contrôle explicite de non-lien, réponse détail valide et route interdite.
- La projection de placement présentait plan et unité, mais omettait la zone parente déjà fournie par le serveur. La zone est rétablie, sans calcul client.
- Après la fin ou l'annulation de l'occurrence, les instructions de déplacement restaient visibles. La destination historique demeure consultable mais l'impératif périmé n'est plus présenté comme instruction actuelle. Test fin de parcours, absence de l'ancienne instruction et restriction Live.

## Scénarios de qualification

Jour J sans Live demeure un scénario L7 indépendant. La fixture M8C Live fournit une occurrence explicitement activée, distincte de la précédente, sans assouplir les permissions. L'axe accessibilité teste préparation, Live et Jour J. Les assertions vérifient la décision et non seulement la présence d'un écran : placement plan/zone/unité, file appelée, destination conservée, phase finale, refus Live, largeur mobile.

Subscriptions : la consultation de l'Espace viewer utilise une fixture indépendante de la transition de l'owner, évitant une dépendance d'ordre des tests. Le profil peut prévisualiser puis revenir sans mutation, le changement confirmé d'Espace est constaté actif avec historique terminé et limite de membres, le viewer prévisualise sans contrôle de mutation et un vrai POST muni du CSRF est refusé 403. L'appartenance Team seule ne donne pas d'autorité. Les libellés des scénarios sont alignés sur les surfaces effectivement servies, pas de réduction de l'assertion d'autorité. Aucun changement du backend Subscriptions sur ce lot.

## Preuves

Django ciblé : 10/10, puis 1/1 contre-test final renforcé. Playwright Chromium : 7/10 en passe fraîche, puis reprise des trois tests (1/3, puis les deux restant 2/2), avec 1/1 Jour J mobile supplémentaire ; **11 scénarios distincts satisfaits au fil des exécutions**. Les échecs intermédiaires ont été analysés : ciblage de texte ambigu et navigation non stabilisée, sans masque d'erreur global. [Compteurs](preuves/palier-16/compteurs.txt).

Pas de Firefox, de PostgreSQL ni de recette Android dans cette tranche. Le premier échec de connexion mobile P14 n'a pas été reproduit en exécution isolée ; aucun changement d'authentification. Aucune donnée réelle. Le lot n'implique pas une CI globale verte ni la clôture de Q08.
