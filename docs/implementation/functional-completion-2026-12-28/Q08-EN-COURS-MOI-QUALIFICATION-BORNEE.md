# Q08 — En cours et Moi, qualification Flutter bornée (palier 09)

Base locale 245e17b, avec le patch de qualification de Découvrir appliqué au préalable. Les manifestes des exécutions précédentes ne couvraient pas ce groupe. Aucun changement de backend, API, modèle, autorisation, fournisseur, IA ou production.

## Correction effective

Le lecteur partagé d'une image de reconnaissance ouverte depuis En cours ne recevait pas le Profile déjà connu de l'écran. Le garde de conservation hors ligne introduit pour supprimer les copies non rattachées à un Profile supprimait alors l'action légitime. On transmet ce Profile exact à `DiscoveryReader`, sans déduire de droit ni contourner le garde. Les octets restent issus du chargeur propriétaire existant. Le test vérifie le Profile du lecteur, le zoom, le téléchargement, le partage sans proposition de copie d'un lien authentifié, ainsi que l'action de conservation. Une copie hors ligne réelle sur appareil demeure à tester ; aucune donnée privée ni aucun fournisseur externe n'a été utilisé.

## Écarts de recette

- Contrat `docs/ux/makolo-mes-demarches-projets-dossiers-journeys-experience.md`, §2.1 : l'accès unique « Mes démarches » remplace les deux entrées séparées historiques Projet/Dossier. Réévaluation des assertions de chargement, du geste liste/grille, et du destinataire propriétaire `organizer_collection`. Les anciennes entrées ne sont pas réintroduites. La description actuelle des ressources (« Documents, preuves et titres ») conserve les types distincts, et les assertions sur leur nombre et les autres territoires restent présentes.
- La projection `personal.me` de la fixture omettait le lien `history`, fourni par `core/api/personal_projections.py`. La recette inclut ce fait propriétaire et vérifie que les aperçus locaux Access et History ouvrent leurs identités canoniques respectives. Aucun lien déduit en son absence dans l'application.
- Les gestes de navigation qui visaient un élément hors viewport attendent désormais la fin du déplacement avant le tap. Le test continue d'exiger l'ouverture du destinataire réel.
- Le test de Moi hors connexion utilise un vrai ProfileStore Drift isolé, plutôt qu'un double sans propriété database. Les abonnements Drift sont désabonnés avant fermeture de la base et le test fait avancer la boucle de 1 ms pour la fermeture asynchrone des requêtes. Pas de temporisation introduite dans l'application.
- La réception des données demeure distincte du vide réel, de la dégradation réseau et du refus propriétaire ; tests existants non affaiblis.

## Preuves

Flutter 3.47.3, Dart 3.13.3, `pub get --offline`, génération Dart existante réutilisée, `flutter test --no-pub --concurrency=1 -r expanded`. Première exécution bornée : 74 réussites, 7 échecs puis interruption au teardown Drift ; ne pas compter les cas non atteints. Après corrections, les suites En cours et Moi, ainsi que les suites de projection/continuité déjà passées lors du premier lot, offrent les preuves suivantes :

| Fichier | Résultat |
| --- | --- |
| ongoing_continuation_local_first_test | 1/1 |
| ongoing_presentation_test | 11/11 |
| ongoing_screen_test | 17/17 |
| personal_repository_ongoing_save_reflection_test | 2/2 |
| me_collectives_content_test | 13/13 |
| me_local_preview_test | 5/5 |
| me_mature_test | 35/35 |

84 scénarios exécutés et réussis (comptage par fichier sans recompter les relances). Quatre tests résiduels Moi relancés séparément : 4/4. Le dernier fichier Moi complet a repris les trois densités de texte non atteintes lors de la première exécution. Ce groupe qualifie des widgets, les projections déterministes et la persistance locale synthétique, pas le fonctionnement Android réel, le stockage de fichiers sur appareil ni une recette graphique exhaustive. Les autres lots du produit restent à consolider.
