# Deux recettes — A-20, menu de partage mutualisé

Référence exacte : [fcf7b2af2f3911815c5b46210073c7c258a6c0f7](https://github.com/TraditionLearningCommunity/makolo/commit/fcf7b2af2f3911815c5b46210073c7c258a6c0f7), blob initial `ad599ba7cb44bbd4dea0e5e22d58ab4f626c9b7f`. [Registre 01](REGISTRE-ANOMALIES.md), A-20, A-21 ; [Registre 02](REGISTRE-ANOMALIES-02.md), TR-R03.

## Constat

A-20 signale un menu de partage rectangulaire austère dans Découvrir et En cours. Le même `DiscoveryShareControl` est déjà consommé dans `discovery_possibility_unit.dart`, `ongoing_screen.dart` et la Carte dans `discovery_mature_view.dart`. Deux présentations subsistaient : menu popup textuel pour les entrées courantes et modal iconographique pour la Carte. Les deux expriment les mêmes choix, mais le premier n'emploie pas la présentation du second. Aucun nouveau partage métier n'est nécessaire.

RED sur le composant non modifié (données synthétiques, API/clipboard simulés) : 1/4 réussit, refus owner conservé ; 3/4 échouent, correspondant au menu non mutualisé des deux parcours (utilisateur authentifié, visiteur) et à la conservation du contexte d'un choix de présentation pendant un remplacement local du contenu. Ces résultats proviennent de widgets réels, pas d'une assertion textuelle du code. Les premières erreurs de préparation du test (sélecteur Tooltip, simulation clipboard manquante) ont été corrigées dans le harnais avant le RED retenu.

## Correction

Rendre commune la modal iconographique déjà utilisée par la Carte, avec zone sûre, défilement si le contenu excède la fenêtre disponible, et adaptation à un éventuel clavier. La forme de la commande source (icône seule ou bouton libellé) reste compatible avec les consommateurs existants.

Les quatre dispositions restent disponibles selon les mêmes conditions : « Dans Makolo » (ou connexion requise), « Partager avec… », « Copier le lien », « Afficher le QR ». Les règles de partage, les URLs, la création de liens owner, les validations des destinataires, les opérations Clipboard/partage système et les règles de refus restent inchangées. Ouvrir et refermer sans choix ne cause aucun appel owner. La décision du menu s'applique uniquement au contexte encore actif de son ouverture ; si celui-ci a changé, aucun choix obsolète n'est exécuté. Aucun calcul de droits dans la présentation.

## Qualification

Flutter 3.47.3/Dart 3.13.3, codegen et dépendances verrouillées existants. Aucun appel à un service réel ni modification de données réelles.

- `discovery_share_menu_test.dart` : 4/4 ; authentifié compact 360 × 800, quatre options avec icônes, fermeture sans effet, copie explicite via owner simulé (un seul appel), visiteur sombre ×2 sur 320 × 480, inset clavier simulé 150 dp, scroll réel et centre de chaque option accessible ; connexion uniquement après choix ; remplacement du contexte local ne retargete pas un choix déjà ouvert ; action owner indisponible ne produit ni menu ni requête.
- `discovery_mature_screen_test.dart` : 56/56 dont le menu Carte, copie et QR owner simulés, réutilisation du même lien, fermeture et retour ; la vérification invité cible désormais le libellé sémantique plutôt que l'ancien type de popup.
- Qualification complémentaire : `discovery_share_public_uri_test.dart`, `discovery_stage07_actions_test.dart`, `discovery_map_interaction_test.dart`, `ongoing_screen_test.dart`, `ongoing_continuation_local_first_test.dart`, `ongoing_presentation_test.dart`.

Total 104/104 sur huit fichiers, aucun ignoré.
Analyse ciblée des trois fichiers Dart : aucune anomalie. Format canonique : 714 fichiers, zéro changement. Verrou des dépendances inchangé.

## Limites

A-20 : correction technique du menu commun, recette Samsung et geste réel de partage système à effectuer. TR-R03 : mutualisation locale de cette présentation, non clôture de toutes les surfaces. A-21 : aucune modification du contrat de partage personnel/privé/public ou de la délivrance de droits ; les références owner existantes doivent être conservées et leur parcours dédié doit encore être qualifié. Il n'est pas affirmé qu'une invitation, une livraison réelle ou un partage externe ait été exécuté.

Candidat détaché, aucune mise à jour de branche et aucun déploiement.
