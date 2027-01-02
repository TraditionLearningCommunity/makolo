# Palier 18 — Dossier, Projet et Trust

Référence P17 préparée : 6233209a6c74aad2ceec263c4fc7d57ec0ac7873 ; P16 publié f8689a0. CI P16 [52496822933](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52496822933), E2E [162408457445](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52496822933/job/162408457445) : 148 réussis, 25 échecs, 2 ignorés sur 175 (P14 143/30/2). Six voies PostgreSQL P16 réussies, Django global en cours au contrôle ; pas de certification globale.

## Reproduction et véritables défauts

Quatre échecs P16 reproduits dans les parcours Trust et Objectives. L'organisateur canonique est /objectives/organizer/, accessible depuis Moi ; /objectives/ est la liste des dossiers. Assertions corrigées à partir des routes et de l'expérience rendue ; les icônes de vue sont activées et leur état vérifié. Trust : libellé actuel de preuve, parcours de demande/validation staff/retour d'expérience ; assertion nouvelle de consultation anonyme de la preuve et absence d'exposition de l'identifiant et du commentaire privé.

Deux défauts d'exécution confirmés dans Dossier :
- Actions SSR actives avant branchement du JavaScript différé. Trace : clic commencé 60742,204 ms, fini 60744,288 ms, requête JS commencée 60686,777 ms et fin vers 60863,362 ms ; clic environ 121 ms avant la fin du chargement, boîte de dialogue restée fermée après initialisation. Les boutons et vues concernés sont désactivés jusqu'au branchement effectif. Nouvelle expérience ralentissant exclusivement cette ressource, contrôle disabled puis enabled et ouverture réelle. Pas de modification de l'autorité métier.
- Le graphe interactif, déclaré SVG role=img alors que ses liens et boutons sont focusables, déclenchait une violation axe sérieuse nested-interactive après franchissement du chemin précédent. Groupe interactif nommé et annonce de détail aria-live, avec les liens, flèches clavier, zoom et lecture textuelle préservés ; axe final sans exception.

## Qualification

Passe fraîche desktop : 3/5 (organisateur personnel/collectif, owner collectif, confidentialité mandat explicite) ; les deux défauts restants ont été traités, Dossier/Projet et Trust réussis en reprise 2/2. Mobile Chromium : 1/1 touch et axe, sans débordement horizontal. Six scénarios distincts satisfaits, pas six échecs CI corrigés. Dossier participant : deux démarches liées, dépendance, Tab/Shift+Tab/Escape et flèche/Enter, création Projet, attacher/détacher ; accès Dossier refusé sans mandat, accessible après mandat, sans rendre Journey privée visible. Trust : action feedback via vrai lien en clavier, preuve anonyme et confidentialité vérifiées. [Compteurs](preuves/palier-18/compteurs.txt).

Aucun changement Django ou Flutter, aucune IA ni donnée réelle, aucune publication main ou déploiement. La qualification locale Chromium ne vaut pas certification globale, Firefox, Android ou sur appareil.
