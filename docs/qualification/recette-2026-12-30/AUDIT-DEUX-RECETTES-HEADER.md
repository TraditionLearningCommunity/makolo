# Deux recettes — TR-R01 : en-tête lors du défilement (pilote)

Référence applicative intégrale : [fcf7b2af2f3911815c5b46210073c7c258a6c0f7](https://github.com/TraditionLearningCommunity/makolo/commit/fcf7b2af2f3911815c5b46210073c7c258a6c0f7), arbre `59f36713724f8b5f9bf36f4b76caff3c4e60e8e3`. Références : [deuxième registre](REGISTRE-ANOMALIES-02.md), [premier registre](REGISTRE-ANOMALIES.md), [stabilité ergonomique Makolo 2027](../../ux/makolo-2027/05-STABILITE-ERGONOMIQUE.md), [audit transversal précédent](AUDIT-DEUX-RECETTES-TRANSVERSAL.md).

## Constat et périmètre

TR-R01 décrit un en-tête dynamique sur une longue collection, réapparaissant en remontant sans obligation de revenir au premier élément ; SP-NOW-08 signale en plus la bannière du contexte collectif et SP-DEC-05 le header de Découvrir. TR-R02 concerne aussi la recherche et les filtres de la collection, TR-R03 leur mutualisation. Le code de référence utilisait un `Scaffold.appBar` fixe de 64 dp dans `AppShell`, qui porte déjà les quatre portes sémantiques, le Mark et les actions de l'en-tête pour Profile et Space. Les champs et filtres métier ne sont pas modifiés dans ce lot.

## Qualification du pilote

- Uniquement Now et Découvrir en largeur compacte : un défilement vertical volontaire dans une collection suffisamment longue (étendue défilable >= la moitié du viewport) permet de retirer le toolbar de 64 dp, après 64 dp de déplacement, lorsque suffisamment de contenu reste à consulter. Premier mouvement remontant : retour immédiat du toolbar, sans remontée au début. Pas de modification de l'offset, de l'identité du navigateur, des routes, ni de la navigation basse. Zone sûre du système conservée.
- La notification de mouvement doit provenir d'une interaction directe (pas d'un saut programmatique, d'une reconstruction, d'un simple rafraîchissement ni d'un défilement horizontal). Une branche inactive de l'IndexedStack ne doit pas commander le header actif. Les notifications transitent toujours vers les autres listeners : pas de remplacement de la mécanique de refresh.
- Les contenus courts, le clavier, les situations d'édition/focus header, l'accessibilité active, les animations réduites, les grandes échelles de texte et les signaux d'attention/notifications connus conservent l'en-tête. Changement de porte, de contexte, de runtime, reprise de l'application, retour de collection courte rétablissent l'en-tête. Un nouvel appui sur la porte actuelle peut également le rétablir.
- Aucun changement concernant autorité, session, données, serveur, dépendance, transport ou recherche métier. Les commandes et les actions de contenu restent les mêmes. Sur grand écran, le header reste fixe.
- Validation réelle du bénéfice visuel, du geste sur Samsung, de la sélection de responsabilité et de la stabilité en présence de médias lourds reste nécessaire.

## Vérifications

Flutter 3.47.3 / Dart 3.13.3 ; dépendances verrouillées restaurées hors ligne, codegen standard exécuté ; tous les essais sont synthétiques et en mémoire, sans appel à un service réel, sans modification d'une base réelle.

| Essai | Résultat |
|---|---|
| `app_shell_test.dart` | 20/20 ; six cas ajoutés : long, recherche/retour, court, texte ×2, navigation accessible, clavier. Déplacement programmatique ne masque pas, geste remontant récupère les commandes, position et barre basse conservées. |
| `dynamic_header_navigation_test.dart` | 1/1 ; routes réelles Now et Découvrir (360 × 800), 22 situations et 22 opportunités synthétiques projetées dans le store local, gestes réels et viewport ; recherche réelle à 412 × 915 et retour à la position, changement de contexte/reprise personnelle avec contrôleur synthétique, signal d'attention connu maintient le header. |
| `space_actor_shell_test.dart` | 15/15 ; profils/Spaces, transitions, comportement de retour, rendu accessible et grand écran. |
| `discovery_shell_contract_test.dart` | 4/4 ; conservation du contrat de composition. |

Analyse ciblée des trois fichiers Dart : aucune anomalie. Format canonique : 714 fichiers, 0 changement. SHA256 du verrou des dépendances inchangé : `726c13218e3947d328754215ace9f26981ed23d4ff748a2233261d6229c7b912`.

Première qualification de développement : le premier test Découvrir ne masquait pas durablement l'en-tête alors que Now fonctionnait. Cause : les métriques d'une branche inactive de l'IndexedStack pouvaient agir sur le header actif. Correction du périmètre actif ; requalification. Ces tests couvrent le composant commun et les routes ; ils ne qualifient pas une recette physique.

## Défaut distinct reproduit sur la référence

L'ouverture à 360 × 800 de la **vraie** route secondaire Découvrir/Rechercher signale deux erreurs de layout : overflow horizontal de 14 px dans `discovery_screens.dart:1564`, overflow vertical de 28 px à `1644`. Contre-vérification : remplacement temporaire du seul AppShell par son blob de référence sans le pilote, navigation directe vers `/discover/search`, sans aucun geste de masquage. Les deux erreurs sont reproduites à l'identique. Ce résultat concerne le composant Search propriétaire, pas le nouvel en-tête. L'ouverture/restitution du vrai Search a donc été testée à 412 × 915, et les gestes Now/Découvrir proprement dits sur 360 × 800. Aucune erreur n'a été masquée ; le propriétaire de Découvrir a été informé. La qualification de Search 360 × 800 avec clavier reste ouverte.

## État de traçabilité

- TR-R01 : corrigé techniquement dans le périmètre pilote Now/Découvrir, à qualifier sur appareil. Pas de généralisation aux autres destinations ni d'affirmation de couverture complète de l'ensemble des configurations.
- SP-DEC-05 : même comportement commun, recette physique restante. TR-R02 : réapparition de la commande de recherche Découvrir à la remontée et conservation de la position démontrées ; le champ de recherche secondaire compact et les filtres stables de Now restent distincts.
- SP-NOW-08 : en-tête commun traité partiellement ; la bannière de contexte Space et la disponibilité continue des outils de recherche métier ne sont pas modifiées. TR-R03 : réutilisation du Shell, pas de duplication.
- A-03/REV-042 (crashes signalés), REV-043 (charge et erreurs réseau) : aucun nouveau résultat de reproduction ou preuve de résolution par ce pilote.

Candidat détaché, intégration et CI de convergence à réaliser par l'orchestrateur. Aucun push de branche, aucun déploiement, aucun APK.
