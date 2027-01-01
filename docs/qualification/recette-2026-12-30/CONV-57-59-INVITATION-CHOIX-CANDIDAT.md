# CONV-57–59 — Choix d'un destinataire et clavier

Le registre 2 constate un sélecteur Type inutile lorsqu'un seul Profile peut être invité, des libellés techniques et un bouton actif sur une saisie partielle ou recouverte par le clavier. Le service canonique participant_services.invite_identifier résout uniquement l'identifiant exact et conserve permissions et règles de consentement. Il ne faut ni imposer que le destinataire soit découvrable, ni transformer un nom en identifiant.

La feuille utilise la même requête propriétaire existante, affiche uniquement les catégories autorisées, identifie les résultats par nom, type et identifiant, et ne permet l'envoi qu'après sélection explicite d'un résultat ou confirmation explicite de l'identifiant exact connu. Une modification de texte annule la sélection/confirmation. Le type n'est proposé séparément que pour l'identifiant manuel et si les collectifs sont autorisés. Le layout partagé clavier CONV24 rend le bouton accessible sans duplications d'actions.

Les trois témoins de cycle de vie/ACK existants effectuent maintenant le geste de confirmation explicite, sans affaiblissement des assertions. Deux témoins supplémentaires: texte partiel inactif, résultat exact et type admissible, clavier simulé, modification de l'identifiant invalide l'ancienne confirmation. Aucun changement serveur, droit, découverte, invitation réelle ni recette Samsung. Qualification ciblée exécutée sur le candidat local avec formatage final : 70/70 réussis dans les cinq suites ci-dessous ; analyse Flutter globale sans anomalie. Aucune recette physique ni qualification de navigation Web nouvelle.

## Preuves et reliquats

Base de travail : 2125bacc7b6d1827df86275a9047352e50bae06a. Candidat initial 29792270298765be802a0f35d7f42f018b9d3f2f, blobs vérifiés, deux fichiers Dart formatés (aucune modification logique supplémentaire).
Commande exécutée avec le SDK Flutter de qualification :

```text
flutter test --no-pub test/conversation_details_screen_test.dart test/conversation_media_sheet_layout_test.dart test/conversation_c5_mature_test.dart test/conversation_contact_start_test.dart test/conversation_mature_repository_test.dart
flutter analyze --no-pub
```

70 tests réussis, aucun échec ; analyse globale sans anomalie. Les cinq tests modifiés/ajoutés conservent les contrôles de cycle de vie et de réponse incertaine. Matrice des deux recettes : six lignes, 513 observations d'origine préservées. Les lignes du registre 2 restent partielles car le regroupement ne constitue pas une recette physique du détail. Validation Samsung nécessaire pour clavier, homonymes, choix type, exact connu, refus, conservation saisie et continuité du geste. Aucun nouvel accès, aucune invitation réelle, aucune mutation serveur, aucune migration ou déploiement. Contrôle serveur canonique conservé.
