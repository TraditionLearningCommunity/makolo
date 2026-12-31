# PP18–20 — Mes accès, continuité Démarches, Dossier/Projet

Référence 5648be0b4e67d9811b876120756495de2714195d. Aucun code runtime ajouté depuis la convergence 4447aa6 dans la lignée PP11–17 ; tests effectués sur cette archive de code de convergence avec schéma synthétique et semences d'autorisation propriétaires, sans provider ni données réelles.

## PP18 — Accès bénéficiaire

- `access/services.py` (émission, validation, AccessUse, expiration/révocation) et `core/api/access_views.py` (lecture bénéficiaire et credential protégé) sont propriétaires. Les collections bénéficiaire et opérateur ne sont pas confondues. Un acheteur autre que le bénéficiaire ne reçoit pas son credential.
- `access/legacy_bridge.py::transfer_access_beneficiary` est appelé par le mécanisme propriétaire de transfert Ticket, qui vérifie le destinataire et renouvelle le credential ; une représentation ancienne n'est pas une nouvelle autorisation. Pas de transfert générique arbitraire d'Access ajouté.
- `mobile/lib/features/access/access_credential_vault.dart` est une entrée de compatibilité vers le coffre plateforme, limité au Profile, à l'Access, à la date d'expiration et à une présentation hors ligne finie ; ce coffre n'autorise jamais un AccessUse ni le scanner offline.
- Tests vérifiés : utilisé classé dans l'historique, accès expiré/révoqué/annulé historique, autre bénéficiaire refusé, credential offline fini et bénéficiaire seul, contexte révoqué visible sans droit de présentation, rejeu de référence de contrôle sans consommation seconde, transfert Event synthétique renouvelle bénéficiaire et credential. Pas de contrôle physique ni preuve de révocation instantanée sans réseau.

## PP19 — Continuité Démarches

- `journeys/services.py` propriétaire du graphe de transitions, demandes et décisions ; la preuve PP07 couvre la décision sur une demande générique, PP11–15 le démarrage selon owner métier, PP16–17 la préparation et les preuves. Les nouveaux tests ciblent annulation/expiration idempotente, approval puis continuation, rejet et refus double décision, démarche actionable dans Now et non dans l'historique.
- Dans `mobile/lib/features/continuity/continuity_routes.dart`, l'historique relie les Journey et Access à leurs destinations canoniques. Le détail Journey personnel et la profondeur Space bénéficiaire existants ne doivent pas devenir des produits parallèles ; plusieurs widgets de profondeur sont déjà partagés (PP16–17). Universaliser par actor context, capacités et vocabulaire, en préservant autorité du serveur.
- Restent à qualifier la reprise sur Samsung après interruption de session, la continuité de toutes les spécialisations et l'affichage des états sans données obsolètes.

## PP20 — Dossier et Projet

- `objectives/services.py`, `dossier_api.py`, `project_api.py` sont les propriétaires des liens et transitions ; `objectives/views.py` applique le lens actor context aux mêmes pages Web et les sélecteurs gardent la visibilité propre de chaque objet.
- Flutter utilise `DossierWorkspaceScreen`, `ProjectWorkspaceScreen`, le même repository `ObjectiveRepository` ainsi que le même actorContext ; routes /dossiers/:id et /projects/:id avec conservation du contexte de retour. Les conversations restent dans leur domaine et destination commune.
- Les tests attestent lien/délien/re-lien conservant l'identité Journey, refus de mutations étrangères, acceptation d'invitation créant uniquement un mandat scoped avec répétition refusée, déclin sans droit, non-propagation de la clôture du Projet vers Dossier/Journey, révocation masquant le Dossier malgré affectation conservée, aucune fuite de Journey privée via composition, appartenance simple et action cross-space non autorisées, lens Web commun.
- PP20 reste partiellement qualifié : création/modification/archivage complets et reprise sur appareil avec profils et Espaces multiples restent à éprouver, et aucune propriété ou permission ne doit se transmettre par composition.

## Exécutions

20 tests SQLite distincts réussis : première invocation 19 PASS et 1 erreur de libellé de classe (loader, `PersonalHubTests` inexistant, nom exact `Task29PersonalHubTests`), 8,441 s ; reprise ciblée de ce dernier test **1/1 PASS** 0,583 s. Aucun changement de test applicatif ni de permission pour la reprise.

Les 19 tests :
- core.test_task23_participant_lifecycle.ParticipantLifecycleTests : used_access_is_history_not_active_and_control_history_is_visible, expired_revoked_cancelled_accesses_are_history, participant_cannot_read_another_participants_access_or_history.
- core.test_z6_day_of_api.Z6PersonalDayOfAPIContractTests : credential_offline_presentation_is_finite_and_beneficiary_only, revoked_access_is_visible_as_context_but_cannot_present_credential.
- access.tests.AccessServiceTests : same_client_reference_replays_same_access_use_without_second_consumption.
- tickets.test_journey_access_bridge.TicketJourneyAccessBridgeTests : transfer_updates_beneficiary_and_rotates_credential.
- journeys.tests.JourneyWorkflowTests : cancel_and_expire_are_controlled_and_idempotent, approval_workflow_uses_request_then_continues.
- journeys.tests.JourneyRequestSecurityTests : reject_and_double_decision.
- objectives.test_workspace_read_models.ObjectiveWorkspaceReadModelsTests : owner_link_unlink_and_relink_preserve_journey_identity, stranger_cannot_mutate_project_dossier_or_journey_links.
- objectives.test_project_invitations.ProjectInvitationTests : acceptance_creates_one_scoped_mandate_and_is_idempotently_rejected, decline_grants_no_access_and_rejects_other_actor.
- objectives.test_d5_project.D5ProjectTests : project_lifecycle_does_not_propagate_and_non_operational_project_rejects_new_link.
- objectives.test_d5_cross_context_closure.D5CrossContextClosureTests : revoke_dossier_mandate_keeps_assignment_but_hides_dossier, private_journey_is_hidden_and_web_uses_same_dossier_authority, membership_only_and_cross_space_action_are_never_authority.
- objectives.test_d6_web_actor_context.D6WebActorContextTests : organizer_and_deep_web_pages_share_the_space_lens.

Reprise : core.test_task29_personal_hub.Task29PersonalHubTests.test_actionable_journey_is_in_maintenant_but_not_history.

Aucun nouveau PG/Flutter/Samsung, aucune qualification de transfert générique non prévu. Les décisions d'harmonisation Profile/Space du 30 décembre demeurent le cadre : il existe déjà des écrans et owners communs ici ; aucune duplication nouvelle. Aucun écart reproductible exigeant correction n'a été établi dans les tests sélectionnés.

## PP18 — transfert Event : raccordement propriétaire Web, sans nouveau transfert générique

Référence `33ed412e93724214c41d568c156608c4b4acae3c`; documentation PP11/14 complémentaire seule dans le parent `add90b68c5a445286089f33285f66f153dd60633`.

- La route Web Ticket existante présente le formulaire de proposition et l'annulation de proposition en attente ; Now sait déjà présenter les décisions de transfert propriétaire. La projection du détail Access personnel ne fournissait aucune destination d'initiation. Le mécanisme Event legacy existant conserve le bénéficiaire/credential avant acceptation, puis le service propriétaire raccorde et fait tourner les représentations. Un Access d'une autre nature n'est pas déclaré transférable par analogie.
- Une projection additive `open_ticket_transfer_web` et `links.ticket_transfer_web` renvoie la destination de consultation Web propriétaire exacte uniquement si le bénéficiaire et le propriétaire courant du Ticket raccordé sont le même Profile autorisé, le Ticket canonique encore valide et une échéance future confirmée ou une proposition en attente de ce titulaire. Aucun e-mail, credential, QR, AccessUse, paiement ou nouvelle permission n'est projeté. Aucun POST nouveau, aucune mutation sur lecture, aucune autorité déduite dans la présentation. Le service Ticket continue à vérifier sa propre commande lors de la proposition ou de l'acceptation.
- Le parcours Web historique demande un e-mail associé au compte destinataire ; sa disponibilité ne constitue pas une exigence générale de Makolo. Le destinataire sans e-mail n'est pas déclaré inadmissible à tout transfert. La résolution par identifiant Makolo doit être explicitement intégrée et qualifiée dans le domaine propriétaire, avec les contrats existants ; ne pas imposer un nouvel e-mail, ni généraliser automatiquement aux Access non Event. Les choix de portée et de rôle restent propriétaires.

### Vérifications effectivement réalisées

- Socle exact 33ed : **35/35 tests Flutter existants** (offline QR, local-first / Jour J, collection bénéficiaire, source d'autorité, décisions Now), sept suites, env Flutter 3.47.3 / Dart 3.13.3. 809 blobs mobiles du socle comparés avant cette qualification. Ils ne prouvent pas encore un nouveau handoff Flutter.
- Backend de cette correction : **55 réussites sur 57** lors du premier passage des modules `tickets.test_journey_access_bridge`, `tickets.test_waitlist_transfer`, `core.test_z5_detail_api`, `core.test_z6_day_of_api`, base SQLite synthétique fraîche et migrations. Deux erreurs : le test nouveau a tenté une écriture directe de l'état Access (refusée conformément au contrat) et un test Web historique de Démarche a échoué faute de manifest statique compilé. Le test nouveau est corrigé pour révoquer au moyen du service owner ; aucun changement de règle métier. Reprise ciblée sur deux cas : **1/2**, le nouveau scénario complet réussit (API → formulaire Web propriétaire, proposition/cancel accessible, acceptation, ancienne relation sans lien, nouveau titulaire, révocation par service et absence de lien), tandis que le test Web historique de Démarche reste bloqué au manifest favicon. Ne pas additionner ces suites comme campagne verte ; le blocage manifest reste à qualifier dans un environnement avec les statiques de recette.
- `manage.py check`, `makemigrations --check --dry-run` PASS ; 3 265 blobs backend non documentaires/non Flutter inchangés comparés à la référence sans écart. Aucun changement de modèle, migration, service d'écriture ou paiement.
- Un prototype de handoff Flutter a été exécuté (8/8 tests nouveaux, dont deux widgets en ligne/hors ligne, après correction du nettoyage du harnais ; analyse ciblée sans anomalie). Une rupture d'environnement a effacé le workspace et les sources mobiles de ce prototype avant constitution du candidat. **Il n'est pas inclus ici**, sa preuve ne doit pas être attribuée à une reconstruction. Reprendre le client sur la projection propriétaire établie et vérifier à nouveau la destination exacte au moment d'une ouverture, session et contexte inchangés, sans mise en file, sans jeton transféré et sans faux succès métier.
- PP18 reste partiel : raccordement Flutter durable, bénéficiaire sans e-mail, autres parcours seulement si contractés, concurrence PostgreSQL, révocation fraîche hors connexion, recette Samsung et transition Web authentifiée non attestées. Aucun vrai transfert, aucune transaction provider, aucune donnée réelle, ref, fusion, déploiement ou CI déclenchés par cette tranche.

## PP18 — raccordement Flutter durable reconstitué et qualifié

Le prototype effacé précédemment n'a pas été considéré comme une livraison. La reconstruction est sauvegardée dans le candidat source `c9ad973604791aecbff526e359f7a2723e27fec0`, parent backend `07d8c886bc8c8f02bd0608ea20c071064d793dd9`. Archive exacte du candidat et **811/811 blobs Flutter comparés sans écart avant et après** les tests. Les cinq chemins reconstruits incluent le refus local d'une relation bénéficiaire retirée et l'invalidation de l'ouverture lors d'un changement de ressource ou interruption.

- Le détail Access ne propose « Gérer le transfert du billet (Web) » que sur la projection owner personnelle reconnue, avec relation bénéficiaire, destination exacte, source observée joignable et absence de retrait d'autorité connu. Le fait conservé localement n'autorise pas de transfert. L'ouverture explicite relit l'Access personnel exact auprès de l'API avec le Profile attendu ; l'identité de session et le contexte sont revérifiés avant et après cette lecture. Un changement d'acteur même revenu au contexte initial pendant la lecture, retrait, réponse incohérente, absence de connexion ou changement de Profile empêche l'ouverture. Le navigateur ouvre uniquement le chemin Ticket propriétaire sur l'origine Makolo configurée, avec sa propre authentification Web. Aucun e-mail, token, QR ou autre contexte transféré, aucun transfert de droit, POST, outbox ou faux succès métier.
- Le Web historique reste une voie explicite, pas une obligation d'e-mail pour tous les utilisateurs de Makolo. La voie destinataire sans e-mail reste un reliquat à définir chez le propriétaire Ticket sans inférence client ni généralisation aux autres Access.

### Preuve réelle de la reconstruction

- Source archive `c9ad973604791aecbff526e359f7a2723e27fec0` ; SDK Flutter officiel 3.47.3, Dart 3.13.3, SHA256 de l'archive vérifié `988665565cad9091db1baa54bf6d3868bb40e29719592f3c3a164deefd4208e1`. Résolution des dépendances hors ligne, génération des fichiers ignorés par la procédure existante (47 s), aucune modification des blobs source.
- **44/44 tests Flutter réussis en 12 s**, 9 nouveaux et 35 régressions existantes : `access_transfer_web_test.dart`, `access_offline_qr_test.dart`, `access_local_first_day_j_test.dart`, `access_collection_screen_test.dart`, `access_collection_local_first_test.dart`, `ar_access_real_world_action_test.dart`, `c4_access_scope_test.dart`, `now_owner_action_test.dart`. Scénarios du nouveau parcours : destination propriétaire exacte, bénéficiaire seul, nouvelle lecture positive/négative, panne réseau sans ouverture ancienne, changement d'acteur avec retour, changement de Profile, widget en ligne/hors ligne et relation révoquée. Aucun navigateur ni commande réelle utilisé dans ces tests. Format canonique 735 fichiers sans changement, analyse ciblée de cinq chemins sans anomalie.
- Les résultats ci-dessus remplacent l'ancienne preuve du prototype perdu pour ce raccordement mobile. La qualification backend est celle de la tranche parent documentée plus haut ; aucun nouveau PostgreSQL, déploiement ni opération réelle n'est attribué au présent passage Flutter. Le cas Web historique de manifest statique demeure séparé de cette modification. Recette physique Samsung et continuité authentifiée Web, interruption réelle, concurrence et bénéficiaire sans e-mail restent ouverts. PP18 n'est donc pas déclaré intégralement validé.
