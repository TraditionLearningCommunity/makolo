# Disponibilité réelle de la sélection d’image du Scanner Web
Base examinée : a662791b3962badb77e7a7c8a87cc832e964564f (PR #539). Run [53043990776](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53043990776), job 164250028248, artefact de recette synthétique 18363465015. Aucun code ou QR réel reproduit ici.

## Constat
La sélection d'image a commencé avant la fin du téléchargement des scripts Scanner et QR. La trace montre le changement de fichier avant la fin des deux réponses JavaScript. Aucun envoi de contrôle au serveur n'a suivi pendant l'attente; le résultat est resté « Prêt à scanner ». Le script actuel installe son écouteur de changement après chargement. Le diagnostic se situe à l'initialisation de l'interface, non à la validation propriétaire du droit. Cela ne prouve pas que tous les autres échecs de la même CI ont la même cause.

## Correction
Les trois entrées Web exposant un input image attendent désormais l'installation de son écouteur et la présence de la fonction de décodage locale avant son activation. La saisie manuelle reste indépendante. La caméra peut rester indisponible sans empêcher l'image lorsque le décodeur est chargé. Aucun changement des routes, capacités, règles d'accès, données, contrôle serveur ou délais. Les E2E participant et Transport attendent l'état sémantique activé avant chaque upload; leurs assertions métier sont inchangées.

## Qualification
- `MAKOLO_TEST_ROOT=<checkout-a662> node --test frontend/test/scanner-readiness.test.mjs`: RED, 5 échecs attendus et 2 réussites (templates non protégés et source/dist n'activant pas explicitement à la fin du chargement).
- `node --test frontend/test/scanner-readiness.test.mjs`: GREEN, 7/7. Les contrôles DOM synthétiques vérifient présence de l'écouteur avant activation, maintien désactivé sans décodeur et présence de la saisie manuelle.
- Syntaxe JavaScript source et deux specs : PASS. Dist produit par esbuild 0.28.1 (version lock), paramètres exacts du bloc scanner dans frontend/build.mjs. Reconstruction initiale du dist historique identique octet à octet, SHA-256 70c1266921b5453de7a157c05c666b5077142bb79c9858a58134bd7f9ab8b7dd; puis seul dist Scanner reconstruit.
- Le navigateur n'a pas été exécuté ici : binaire indisponible. Les E2E réels Scanner et Transport restent à rejouer sur le candidat réconcilié, pour confirmer le décodage, la décision métier et l'historique. Les tests DOM ne prétendent pas qualifier ces comportements.

## Réconciliation de la campagne Web #539

La référence exacte `a662791b3962badb77e7a7c8a87cc832e964564f` a terminé [sa CI générale](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53043990776) : Django 3 276 tests nominaux, 71 ignorés, aucun échec ni erreur (1 676,174 s), six partitions PostgreSQL réussies. Les autres workflows hors sécurité sont réussis ; bilan global 10/12. Le [job navigateur](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53043990776/job/164250028248) donne 118 réussites, 2 ignorés et 5 échecs. Le scénario F2 d'offre interne et publication précédemment bloqué par un sélecteur a réussi sur cette référence. Le contrôle de sécurité Pillow demeure rouge.

Trois corrections disjointes sont réconciliées sans modifier les règles d'autorité :

- F8 : `53dcaf7a2def7ea5a259d880d9fa2d4165c6bd70`, [atelier responsive](platform-operator-f8-compact-workshop-2026-12-31.md), trois mesures avant le chargement du CSS, attente de la disponibilité réelle puis mêmes seuils et contrôles.
- Discovery : `37b3e957443d2a5603445b2d82b786caa6d449ba`, [fixture de changement de jour](platform-e2e-discovery-midnight-20261231.md), RED à minuit Lubumbashi et GREEN 13/13 SQLite ; préserve filtrage temporel et confidentialité.
- Scanner : `f8af329215c93234119ea833acae0e1315c10c0b`, correctif de disponibilité et reconstruction canonique du bundle ; RED 5 échecs attendus sur 7 tests synthétiques puis GREEN 7/7, aucun succès de contrôle inventé.

Ces cinq observations proviennent de la même campagne, non de cinq défauts métier indépendants. Les preuves navigateur précédentes sont attribuées au SHA exact. Les trois correctifs préservent les assertions métier, les protections et la couverture, mais une nouvelle exécution Playwright doit encore vérifier les parcours entièrement rendus ; aucune acceptation utilisateur, fusion avec #522/main ni mise en production n'est revendiquée.
