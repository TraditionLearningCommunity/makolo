# Q06 / R09, R10 — continuité de Mes accès et QR

Base applicative intégrée : 398cf5a. Contrats : mobile-local-data-kernel, mobile-sync-continuity-kernel, mobile-files-media-transfer-kernel, account owner et AccessCredential. Les propriétaires métier Access/Operations, états d'usage, fenêtres d'autorité et conservation des données privées restent inchangés.

## Corrections effectives

- La liste Mes accès conserve les données lisibles pendant une vérification propriétaire, notamment lors d'un retour sur l'application. Une ancienne liste vide en échec réseau n'est pas présentée comme absence de droit actuelle. Les erreurs de pagination explicite restent traitables.
- Le changement de relation (pour moi / pour autrui) ou de Profile change l'époque des requêtes et les flux de lecture. Une ancienne réponse ne peut plus maintenir les indicateurs de chargement de la nouvelle relation ni utiliser le repository d'un autre Profile lors de la lecture préparatoire. La sélection de l'autre relation reste possible si la première a été refusée.
- Sur réception d'une réponse acceptée du propriétaire à la première page, le Sync Kernel retire les pierres tombales des anciennes pages retirées de la même relation. Les pages anciennes restent à télécharger. La révocation d'un droit individuel et la relation indépendante ne sont pas révoquées implicitement ; elles sont préservées. La réponse d'une page ultérieure ne suffit pas à lever le refus de la première.
- Le détail d'accès est revalidé à la reprise et à changement de ressource/compte. Un ancien flux ne peut pas être présenté dans le nouveau contexte ; les informations déjà reçues restent lisibles en cas de simple interruption.
- Le QR déjà présenté est retiré à la réception d'un refus propriétaire pertinent sur le détail ou la collection bénéficiaire, sans attendre l'expiration de l'autorisation de présentation locale. Le retrait de la relation acheteur ne retire pas un QR bénéficiaire indépendant. La reprise de la connexion ne crée aucun AccessUse ni aucune permission de scanner hors ligne. Une requête de QR qui attend encore le lien local reste liée au repository et à l'époque initiaux.

Q06-SUIVI : commits locaux 38dbf33 et 498336c. Aucun changement de backend, aucune migration ou opération sur données réelles, aucun fournisseur externe.

## Validation

Le formateur Dart 3.13.3 du dépôt a traité 666 fichiers sources (668 avec les deux fichiers générés localement), vérification zéro modification. Quatre nouvelles régressions testent :
- la revalidation d'une collection après refus de page et conservation des refus des autres relations et droits ;
- la bascule de relation pendant une requête précédente non résolue ;
- la possibilité de quitter une relation refusée et la séparation des Profiles ;
- le retrait immédiat d’un QR visible malgré la non-expiration de sa copie, en distinguant tout refus acheteur.

**Flutter 3.47.3 / Dart 3.13.3 :** pub get offline réussi. Build runner AOT terminé en 151 s (sorties Drift et DTO, fichiers générés ignorés par Git). 17 scénarios des cinq suites suivantes ont été exécutés avec succès : `c4_access_scope_test.dart` (3), `access_collection_screen_test.dart` (4), `access_local_first_day_j_test.dart` (2), `access_collection_local_first_test.dart` (1) et `access_offline_qr_test.dart` (7). Premiers essais interrompus après absence des fichiers générés, puis fixtures de thème, de démontage des flux SQLite de test et de stockage sécurisé simulé ; aucune assertion métier retirée, ni aucun fournisseur réel utilisé.  Ce n'est pas une validation sur appareil. Les preuves Q06 précédentes demeurent acquises; les essais de concurrence réelle, de caméra, de reconnectivité et du capteur en environnement natif restent nécessaires. L'Offline Action Pack est une projection de lecture dont certaines données sont déjà consommées via les projections Jour J/Live ; il ne confère pas de permission d'agir hors ligne. Aucun nouveau mécanisme de délégation n'est introduit.
