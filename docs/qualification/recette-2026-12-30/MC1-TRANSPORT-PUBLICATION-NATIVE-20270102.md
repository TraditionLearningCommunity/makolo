# MC1 — Transport : publication explicite d'un départ préparé, parcours natif

Parent propriétaire exact `97d49f860f6308b724e888ca9db726de78096b69`. Complément du rapport MC1-TRANSPORT-PUBLICATION-BROUILLON.md; même contrat Transport §18, §62, §80, §120 et §122; SP-MET-13/14/16/17/19/21/23, R08. Le geste N3 manquait côté Flutter malgré la publication désormais raccordée au propriétaire par API/Web.

## Correction

- Réutilisation de l'écran N3 ordinaire accessible depuis la profondeur G3 « Exploiter ce départ », sans nouveau modèle, route, permission, statut, service ou vérité locale.
- Le départ affiché peut être publié uniquement si la projection du propriétaire contient simultanément `actions.can_publish=true` et une `publication_revision` valide. Le geste et sa confirmation montrent le départ identifié, son calendrier et la conséquence métier. Aucun achat ou paiement implicite.
- Envoi dans la session propriétaire existante, avec le contexte Space actif : POST `action=publish, confirmed=true, revision=<projection relue>`. La confirmation explicite doit encore correspondre à la même identité, même session et même contexte. Aucun rejeu automatique.
- La réponse doit correspondre au départ attendu et confirmer l'opération; la présentation n'adopte pas d'état local calculé ni de confirmation fictive. Relecture owner après succès. En cas de révision ancienne (400/409), relecture avant toute nouvelle confirmation, sans renvoi automatique; refus d'accès, réponse ambiguë ou session remplacée retirent les faits précédemment projetés et laissent la possibilité d'une relecture. Les actions de flotte, replanification et annulation restent distinctes.
- Aucun cache métier ni catalogue de droits nouveau, aucune mutation de réservation, paiement, capacité, accès ou tarif. Pas de fonctionnement hors connexion prétendant confirmer cette action serveur.

## Qualification ciblée

Flutter 3.47.3 / Dart 3.13.3, dépendances verrouillées existantes, sans pub get. Campagne groupée `space_transport_operations_test.dart space_retrieval_work_navigation_test.dart space_work_g3_depth_test.dart` : **18/18 PASS**, zéro échec, 9 scénarios Operations dont 6 nouveaux. Fixture de transport synthétique (aucune écriture réelle). Vérification de la route GoRouter canonique, refus d'un autre Space avant lecture owner, garde flag+révision, refus de confirmation, corps exact, révision stale relue, confirmation nouvelle explicite, nouvelle connexion du même Profile, réponse incertaine et révocation sans publication fictive. Scénarios historiques affectation, habilitation de lecture et profondeur/navigation conservés. Format 2/2 fichiers inchangés. Journal SHA256 9b6372f7e56e548996fb1b202a7a269df57f829ffd14dcc7146dc2c43a80a5da.

Le test Django ciblé 1/1 sur la véritable API et Web est acquis du parent (voir son rapport), pas rejoué ni substitué par les fakes Flutter. Qualification intégrée après rapprochement, PostgreSQL, recette réelle sur Samsung et autres capacités de Transport restent ouvertes. Aucun déploiement ni fusion main. SP-MET reste partiellement traité, non réceptionné; ce lot ne clôt pas l'archétype.
Analyseur Flutter ciblé : 2 fichiers, aucune anomalie, 30.0 s.
