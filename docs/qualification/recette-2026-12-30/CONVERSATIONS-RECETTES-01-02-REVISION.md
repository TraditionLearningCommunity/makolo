# Conversations et relations — réexamen des deux recettes, tranche Web
Base applicative exacte : `0fe006dd82633233cacc57aef54bebc942d565f8` (#522).
Références : [registre initial](REGISTRE-ANOMALIES.md), [registre 02](REGISTRE-ANOMALIES-02.md), [PP25–27](PP25-27-CONVERSATIONS-NOTIFICATIONS-RECHERCHE.md), [PP28–32](PP28-32-VEILLE-RELATIONS-PASSEPORT-TRUST.md), [contrat J](../../architecture/action-conversations.md). Ces références et identifiants restent intacts. Cette note complète la matrice commune : elle ne clôt pas les observations physiques.

## Base vérifiée et corrections

- Avant : `conversations/urls.py` ne raccordait que liste, contexte et détail ; `templates/conversations/list.html` ne proposait aucune création. `conversations/contact_services.py::ensure_direct_conversation` existait déjà ; son accès dépend du consentement ou de la politique de contact, pas de la publication du Profile. `ConversationStartWebView` raccorde ce propriétaire depuis la liste, et réutilise les critères de recherche de personnes auparavant internes aux invitations. Choisir un destinataire exact ne crée ni Permission, ni Mandate, ni Access. Le mode sur demande déclenche la demande de contact explicite, jamais un DM/succès fictif ; la réception et l'acceptation/refus sont accessibles dans la liste. Le GET ne crée pas de politique de contact par défaut.
- `templates/conversations/_messaging_host.html` et `static/js/conversations-messaging.js` suppriment le lanceur flottant redondant sur la liste dédiée ou la sélection de destinataire, y compris navigation HTMX. Les fenêtres explicitement ouvertes ailleurs conservent leurs brouillons ; le panneau reste disponible ailleurs. La liste dédiée n'émet plus en parallèle la requête du panneau fermé. Pas d'optimisation spéculative du reste du transport.
- Pas de migration, nouvel objet métier, permission, communication externe, changement de compte réel ou atteinte à la base existante. La recherche et les demandes correspondent au Profile humain ; les conversations contextuelles Space restent raccordées à leur propriétaire. Ce changement Web ne préjuge pas d'une nouvelle route mobile ou d'une représentation collective.

## État par ID (R1 registre initial, R2 deuxième registre)

Le verdict « partiellement corrigée » distingue une preuve ancienne ou un versant corrigé d'un parcours encore ouvert. « Confirmée » signifie un écart retrouvé en inspection du code ; « à examiner » ne signifie pas absence de capacité. Recette physique pour chaque parcours Flutter ouvert. Les lignes regroupent seulement des causes communes, pas les identifiants.

| ID | Constat / état actuel | Fichier / preuve / suite |
|---|---|---|
| R1 MSG-01 | Partiellement corrigée : incident initial devenu consultable selon §29.1 | `conversations/presentation.py`, test_read_performance ; reprise grand corpus/froid/chaud Samsung |
| MSG-02 | Partiellement corrigée : lecture locale Profile et source distincte | conversation_screens.dart, conversation_repository.dart ; vérifier réellement cache/révocation/brouillons et Space |
| MSG-03 | Partiellement corrigée : état source + surface adapter distingue cache et erreur | conversation_screens.dart ; tests physique vide/cache/refus |
| MSG-04 | Partiellement corrigée : N+1 atténué §29.1, tests performance | test_read_performance, test_list_projection_performance ; latence Web/Samsung réelle non certifiée |
| MSG-05 | Confirmée : retry et refresh header subsistent à inspecter | conversation_screens.dart ; réduire doublon quand justifié |
| MSG-06 | À examiner : journaux initiaux ne prouvent pas cause transversale | Sync Kernel, repository ; corrélation erreurs/latence, pas d'assimilation automatique |
| MSG-07 | Partiellement corrigée : écran commun Profile/Space mais branches de collecte différentes | continuity_routes.dart, conversation_screens.dart ; conception source et UX locale communes |
| R1/R2 CONV-A | Partiellement corrigée : liste compacte existante, densité/date réel non validés | conversation_list_tile.dart et list.html ; mesure sur profils denses |
| CONV-B / R2 CONV-R01 | Correction Web candidate ; Flutter reste confirmée (pas de nouvelle entrée personnelle) | views.py, urls.py, start.html, list.html, test_start_web.py ; recette Web responsive et développement mobile distinct à poursuivre |
| CONV-C / R2 CONV-R02/R03 | Correction Web candidate : personne ≠ recherche de fil, panneau redondant masqué, requête inutile retirée | static/js/conversations-messaging.js, _messaging_host.html ; E2E réel et mesures restantes |
| CONV-D | À examiner : attention_count ≠ unread_count, contrat et filtres existants | presentation.py, api_views.py ; scénario non-lu sans exigence de réponse |
| CONV-E | Partiellement corrigée : fil structuré et regroupement déjà présents | conversation_compression.dart, conversation_screens.dart ; hiérarchie/densité à qualifier |
| CONV-F | À examiner : contrôles et reçus existent dans la modalité libre | conversation_exchange_sheet.dart ; simplification + interprétation lecture/confirmation |
| CONV-G | Confirmée : compositeur séparé aux actions permanentes, mutualisation à concevoir | conversation_exchange_sheet.dart, conversation_composer.dart ; gestes utiles, préserver types |
| CONV-22 | À examiner : sheet média et légende | conversation_media_sheet.dart ; envoi facultatif direct selon type |
| CONV-23 | À examiner : noms fichiers / vocabulaire | conversation_media_group.dart, conversation_exchange_sheet.dart ; vérifier noms fonctionnels |
| CONV-24 | À examiner, capture clavier non reproduite | conversation_media_sheet.dart ; petits écrans, clavier et échelle texte |
| CONV-25 | Confirmée : erreur Lecture non confirmée dans sheet et détail | conversation_exchange_sheet.dart, conversation_screens.dart ; distinguer reçu automatique et acte requis, ne pas cacher un échec |
| CONV-26 | À examiner : choix réaction/actions présents | conversation_exchange_sheet.dart ; geste compact |
| CONV-27 | À examiner : rendu des réactions | conversation_exchange_sheet.dart ; pastille et sémantique accessible |
| CONV-28 | À examiner : aperçu image | conversation_attachment_viewer.dart, conversation_media_group.dart ; proportions/zoom |
| CONV-29 | À examiner : composant audio et reprise | conversation_media_sheet.dart, conversation_attachment_viewer.dart ; pas de téléchargement injustifié |
| CONV-30 | Partiellement corrigée : mécanismes owner, cache et référence d'idempotence existants | entry_services.py, conversation_repository.dart, conversation_local_delivery.dart ; scénarios interruption réelle |
| CONV-31 | Confirmée : choix de mention via bouton et non suggestion sur saisie @ | conversation_exchange_sheet.dart ; moteur options existant à réutiliser |
| CONV-32 | Confirmée : choix d'options ListView sans recherche | conversation_exchange_sheet.dart::_chooseOption ; rester dans les options autorisées |
| CONV-33 | À examiner : clavier/affichage avec état réel | conversation_exchange_sheet.dart ; aucune reproduction du vide |
| CONV-34 | Partiellement corrigée : recherche locale+serveur et navigation au contexte existantes | conversation_exchange_sheet.dart::_searchChanged/_remoteSearch, entry_api.py ; résultat/retour physique |
| CONV-35 | Confirmée : libellé Résultats actualisés présent | conversation_exchange_sheet.dart ; retirer feedback technique non pertinent |
| CONV-36 | À examiner : aperçu photo/réconciliation blanche avant affichage | conversation_attachment_viewer.dart, conversation_media_group.dart ; fichier et autorisation |
| CONV-37 | À examiner : nom de partage PDF | conversation_attachment_viewer.dart ; Android réel requis |
| CONV-38 | À examiner : double fermeture PDF | conversation_attachment_viewer.dart ; destination exacte à qualifier |
| CONV-39 | À examiner : sélection synthèse Point vs Discussion complète | presentation.py, point_services.py ; contenu/visibilité et pertinence à vérifier |
| CONV-40 / R2 CONV-R04 | Partiellement corrigée : projection labels auteur et nom mais fallback technique conservé si aucune donnée visible | entry_projection.py, test_point_presentation_author.py ; contexte/nom réel et header répétitif à qualifier |
| CONV-41 | Partiellement corrigée : accès direct Web/owner section exchanges et 5/5 historiques; Flutter non raccordé | views.py, templates/conversations/detail.html, test_exchange_directory.py ; Flutter usant même section, pas nouveau moteur |
| CONV-42 | À examiner : champs métier distincts dans compositeur | conversation_composer.dart ; dévoilement progressif |
| CONV-43 | À examiner : continuité visuelle attente/confirmé | conversation_exchange_sheet.dart ; comparaison physique avec ACK perdu |
| CONV-44 | Partiellement corrigée : owner contrôle audience/réponses, pas Assignment implicite | point_services.py, test_j3_points.py ; cas propre question/charge selon règle |
| CONV-45 | À examiner : libellés du compositeur | conversation_composer.dart ; naturel sans effacer finalité |
| CONV-46 | À examiner : menu états personnels | conversation_screens.dart ; icônes sémantiques |
| CONV-47 | Confirmée : libellé Quitter ma participation | conversation_details_screen.dart ; action propriétaire participation distincte du Groupe |
| CONV-48 | Partiellement corrigée : capacité et contrôle des invitations/retraits existants | participant_api.py, participant_services.py, test_participation_inbox ; recette rôles et Groupe |
| CONV-49 | À examiner : capacités de modification et historique | conversation_details_screen.dart, core_models.py ; pas d'édition implicite du contexte |
| CONV-50 | À examiner : portée propriétaire identité | conversation_details_screen.dart ; Groupe n'est pas renommé via Conversation |
| CONV-51 | À examiner : répétition nom Groupe | conversation_details_screen.dart ; composition |
| CONV-52 | Confirmée : Voir l'objet | conversation_details_screen.dart ; contextualiser la destination |
| CONV-53 | À examiner : accès dérivé/historique explicites selon conséquence | conversation_details_screen.dart ; reformulation sans changer droit |
| CONV-54 | À examiner : filtres historique | conversation_history_screen.dart ; garder recherche et historique |
| CONV-55 | À examiner : pluralisation membre | conversation_details_screen.dart ; chaîne source ou projection à déterminer |
| CONV-56 | À examiner P0 : crash invitation jamais reproduit dans environnement de cette tranche | conversation_details_screen.dart::_inviteByIdentifier ; cycle de vie modal et ACK avant nouvelle tentative à tester, ne pas attribuer cause à l'assertion seule |
| CONV-57 | Partiellement corrigée : identité invitation Profile/Space/Group propriétaire existante | participant_services.py::search_invitation_candidates, conversation_details_screen.dart ; rendre sélection simple, pas d'accès implicite |
| CONV-58 | À examiner : présentation identité dans sélecteur | conversation_details_screen.dart ; noms et identifiants visibles seulement |
| CONV-59 | À examiner : clavier et validation sélection effective | conversation_details_screen.dart ; état busy, destinataire exact et retour tactile |
| R2 CONV-R05 / NOW-R34 | Partiellement corrigée : route focus et acquisition Point exact dans Flutter existent | continuity_routes.dart, conversation_screens.dart::_focusAfterLayout ; reproduction Now→Point exact sur Samsung, non simple fil |
| R2 MEDIA-R03 / NOW-R60 | À examiner : existence de pièces privées ne prouve pas leur admissibilité Now | media_services.py, entry_projection.py, attention_projection.py ; owner + audience + utilité, aucun média exposé par inférence |
| R2 SP-ARCH-01/02 | Partiellement corrigée sur Conversations : routes/contextes et owner partagés, divergences de collecte/UX subsistent | continuity_routes.dart, conversation_screens.dart ; qualification de chaque contexte, aucun moteur concurrent |
| R2 SP-MARK-12 | À examiner : primitives communes compositeur Mark/Conversations | conversation_composer.dart et dossier Mark (autre lot) ; ne pas fusionner commandes propriétaires |
| R1 REV-038 | Partiellement corrigée : préférence, livraison et lu séparés | notification_preferences_screen.dart, docs PP26 ; canal/OS/fuseau/commerce et vocabulaire Samsung |
| REV-043.02 | Partiellement corrigée : requête Web Conversation du panneau fermé supprimée par cette tranche ; présence notifications à mesurer | conversations-messaging.js, notification_repository.dart ; pas d'autre polling réputé supprimé |
| REV-043.05–06 / CPT-07 / REV-043.12 | Partiellement corrigée : logout générationnel et isolation tests PP26, capture 400 ne prouve pas cause ni fuite | notifications.test_push_logout_generation, notification_repository.dart ; multiappareils/push physique et logs exacts |
| R1 MS-P01/02/03 | À examiner : suivi personnel owner et écran existant | me_follows_screen.dart, organizations/profile_follow_services.py ; avatars, noms longs, recherche/pagination |
| MS-P04/05/06, R1 PP-01–05 (§18 présentation) | Partiellement corrigée pour droits du suivi (PP29–30), contenu, visibilité et présentation restent à qualifier | organizations.test_direct_follow_api, public_profile_views.py, profile_visibility.py ; propriétaire Moi/Nous/Présentation ; aucun droit transféré par suivi |
| R2 SP-GOV-09 | Partiellement corrigée : historique/notification à vérifier avec autorité propriétaire | notifications ; lot Moi/Nous gouvernance |
| PP25 (couverture personnelle) | Partiellement corrigée : création Web candidate, échanges/révocation existants ; mobile nouveau fil et réception physique restent | note PP25–27, preuves candidature et futures recettes |
| PP26 (couverture personnelle) | Partiellement corrigée : tests historiques ciblés 35/35 de l'ensemble PP25–27, pas push réel | notification_repository.dart, test_inbox_flow, test_task23_deep_links ; recette réelle |
| PP29 (couverture personnelle) | Partiellement corrigée : follow/unfollow Profile/Space et blocage déjà présents | PP28–32, tests API, relation ≠ droit ; recette multi-profils |

## Prochaine tranche mobile (audit, pas encore de correction)

- La liste personnelle `conversation_screens.dart` n'a que les commandes Invitations et Actualiser. Le même ConversationListScreen reçoit `spaceId` pour le contexte collectif. Le repository a `ensureContext` pour contexts propriétaires, qui refuse explicitement direct ; l'API actuelle n'a pas de route de démarrage direct ou ContactRequest. La nouvelle entrée doit donc consommer **les mêmes services contact** que le candidat Web et une recherche de personnes distincte de la recherche de fil. Elle ne transforme pas le Space en participant ni le contexte en autorité. Réutiliser `ConversationProfileScopeMixin`, projection no-store et store Profile : résultat périmé d'un ancien acteur ne doit pas renouveler une commande. Aucun second moteur.
- `conversation_history_screen.dart` accepte seulement history/all/active malgré la section owner `exchanges` déjà qualifiée : raccordement Flutter utilisant la même pagination et les profondeurs existantes, pas un nouvel état métier.
- `conversation_details_screen.dart::_inviteByIdentifier` détient encore le contrôleur et ValueNotifier hors du cycle de vie du sheet, avec mises à jour asynchrones après navigation et dispose en sortie. C'est une hypothèse de causalité pour CONV-56, **pas une reproduction de l'assertion Samsung**. Qualifier une fermeture avant ou après ACK, changement de contexte, réouverture, clavier, valeurs longues, état de confirmation réelle et absence de duplicat. Préférer un état porté par le widget de la feuille, garder les contrôleurs jusqu'à sa destruction, isoler les retours obsolètes. Ne pas recommencer la demande si le propriétaire l'a acceptée mais que l'interface s'est fermée.

## Qualification et limites

- Django 5.2.20 / Python 3.12, settings test, SQLite de test synthétique neuve, migrations normales, données détruites après exécution : `conversations.test_start_web conversations.test_j5_contact_routes conversations.test_participation_inbox` **25/25**, 0 échec/erreur/ignoré, 2,605 s de tests hors création/migrations. Six nouveaux scénarios vérifient notamment entrée depuis liste, recherche personne vs conversation, sélection exacte, création/réemploi, demande et consentement sans thread prématuré, refus sans thread, visibilité, état privé no-store. Premier rejeu avant l'ajout final no-store : 25/25 également, non additionné.
- `npm run build` réussi sur la copie exacte : 154 icônes, dix fichiers statiques générés identiques SHA-256 à la base. Le code Web messaging utilise ses fichiers statiques spécifiques. `node --check` source et spécification nouvelle ; `git diff --check` conforme.
- Le scénario Playwright ajouté vérifie à 390 px le lanceur absent sur page dédiée, une seule lecture de liste, le sélecteur de personne distinct, un contact sur demande, Axe et largeur de viewport ; **non exécuté** ici, Chromium système pointe vers un binaire absent. PostgreSQL non exécuté dans cette copie (binaires absents). Aucune nouvelle CI ni recette Samsung attestée avant intégration.
- Restent notamment API et raccordement natifs pour nouvelle conversation, demandes de contact sortantes visibles durablement et notifications associées (propriétaire existant à examiner), cycle P0 invitation, accès natif Échanges, mentions/recherche/composeur/media, densité et mesures réelles. La tranche Web est candidate et le lot complet reste ouvert.
