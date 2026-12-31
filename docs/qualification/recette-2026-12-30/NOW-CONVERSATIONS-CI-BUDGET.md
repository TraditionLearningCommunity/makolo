# M29 — qualification PostgreSQL Conversations : budget du runner

Base examinée : `725e4053ec2f22a376bed7765d5dc75c64023fbb` (#522), 31 décembre 2026, aucune migration ni modification applicative.

- Sur `eae9fc3dc3ae552d86c8964def9ffceafafea9e8`, [job 164051066277](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52984368347/job/164051066277) : démarrage 14:46:03 UTC, lancement de la suite 14:49:37, fin 14:55:41 ; 215 tests, succès, 200,898 s de tests hors création de la base.
- Sur 725e405 : [tentative 1](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52992835010/job/164079513538), démarrage 15:42:57, tests lancés 15:48:02, création de la base de test 15:48:04, annulation 15:55:07. [Tentative 2](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52992835010/job/164097012911) : démarrage du conteneur 16:17:53, tests lancés 16:23:15, création de la base de test 16:23:16, annulation 16:29:58.
- Le workflow fixe explicitement 12 minutes pour le job entier (installation, check, dérive de migrations, migration de la base, puis création de la base de test et suite complète). Les deux arrêts coïncident avec ce budget. Aucun verdict de test complet ni cause applicative constatée ; ne pas déclarer la suite qualifiée.
- Modification : aligner le budget du job sur les 18 minutes des qualifications PostgreSQL core existantes. Conserver chaque commande et tous les tests, sans toucher aux délais réseau, requêtes, transactions ni aux règles métier. Ce n'est ni une correction de performance applicative ni une suppression de couverture. Le temps de création de schéma et toute régression doivent rester mesurés ; un nouvel arrêt exige diagnostic, pas une augmentation répétitive du plafond.

Validation nécessaire : nouveau job exact SHA réussi et lecture de son compte-rendu complet, en conservant la qualification des autres partitions. Aucune fusion, aucun déploiement ni base réelle. Pillow reste un blocage indépendant.
