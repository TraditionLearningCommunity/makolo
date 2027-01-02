# 11 — Scénarios croisés et stratégie de qualification

**Statut : proposition d'étude, non exécutée.** Référence observée : PR [#522](https://github.com/TraditionLearningCommunity/makolo/pull/522), SHA `c150120d4f91f98c2f1fde636338512ef2d52aa5`. Ce document enrichit, sans remplacer, [A2 Acceptance Matrix](../../architecture/mobile-a2-acceptance-matrix.md) et [A2 Local-first](../../architecture/mobile-a2-local-first-surfaces.md). Les 48 entrées de tests recensées en annexe existent au SHA de lecture ; leur nom n'établit ni leur couverture ni leur résultat. Aucun scénario ci-dessous n'est présenté comme exécuté par l'étude.

## 1. Le résultat de l'utilisateur comme unité de qualification

Pour chaque scénario, installer uniquement des fiches et personnes synthétiques, sources et comptes isolés. Préparer deux Profiles P/Q, deux Espaces S/T, des mandats distincts et révocables, une installation DEV par origine backend, ainsi que des échéances horodatées. Employer données déterministes et horloge de test. Les vérités sensibles (accès, état de paiement, autorisation, Readiness, participation) doivent venir d'une projection ou d'une réponse propriétaire autorisée, jamais de la fixture de rendu seule.

Le test compare : (i) tâche exprimée, (ii) état initial, (iii) événement, (iv) comportement visible et action possible, (v) état local et serveur autoritatif après opération, (vi) retour et reprise. En cas de refus, vérifier absence d'effet (et absence de contenu ou métadonnée d'un autre contexte). La traversée du parcours prime sur la capture isolée.

Quatre degrés d'évidence : **U** lecture statique/unitaire (fonction de composition, pas de parcours) ; **W** widget/navigation avec repository/store synthétiques ; **I** intégration client↔repository↔store↔owner isolé ; **A** appareil Android en condition réelle avec permissions et cycle natif. Un test I qui simule le réseau n'est pas une certification A. Une capture vérifie une présentation à un instant, pas la permission ou le résultat durable. Pas de nouvel outil requis avant examen des suites existantes ; réutiliser mode headless et integration_test lorsque pertinent.

## 2. Cas de qualification par situation et surface (proposés)

| ID | Départ et événement croisé | Résultat attendu et discriminant | Niveau cible / entrée existante à étendre si insuffisante |
|---|---|---|---|
| V01 | Installation vierge, découverte hors réseau, choix « plus tard » puis réseau | Entrée stable et actions réellement locales ; aucune assertion de situation personnelle ; pas de blocage par un onboarding réseau superflu ; restauration après auth | W/I/A : guest_router, native_launch_contract, onboarding_flow |
| V02 | Première ouverture après inscription, Now sans projection, refresh réellement en cours puis réponse vide complète | Chargement borné sans fausse sérénité ; « Tout est en ordre » uniquement si projection owner complète et actuelle ; accès habituel aux destinations | W/I : now_screen, now_selector, now_gallery_scenarios |
| V03 | Now sans donnée, échec répété réseau, présence d'un brouillon Mark du Profile | Now ne se réduit pas à un mur de retry ; inconnue distincte de calme, accès stables ; reprendre uniquement via destination propriétaire existante, pas de contenu inventé | W/I/A : now_cross_surface_contract, mark_navigation |
| V04 | Now local avec action connue et réseau coupé, puis reprise après plusieurs jours | Affichage immédiat utile ; ancienneté seulement si elle affecte l'action ; avant action sensible, demander confirmation distante ou refus explicite | W/I : now_owner_action, now_gallery_scenarios |
| V05 | Retour Now depuis Découvrir après changement filtre, refresh silencieux échoue | Now garde sa destination et repères ; pas de salutation/bannière répétée, pas de reconstruction de pile ; puis retour Découvrir retrouve filtre/scroll quand légitime | W/I : now_cross_surface_contract, discovery_stage08_local_first |
| V06 | Now personnel et collectif, mandat révoqué pendant mise en veille | Aucun accès à projection collectivité une fois révocation connue, aucune action issue du contexte précédent ; bascule explicite/retour valide selon contrat | W/I/A : actor_context_stabilization, occurrence_sync_revocation_l6 |
| V07 | Appel téléphonique au milieu de formulaire exigence, Android tue processus, même Profile | Brouillon propriétaire retrouvé, saisie non transmise automatiquement ; champs restaurés, reprise à une étape autorisée ou raison métier claire | W/I/A : journey_reference_depth, journey_n3_2027_experience |
| V08 | Même interruption, reconnexion avec Profile Q au lieu de P | Aucun brouillon, titre privé, média, cache, route profonde ou outbox P ne s'affiche ni ne part avec token Q ; données P préservées, pas effacées | I/A : encrypted_profile_database, account_session, session_recovery |
| V09 | Installation DEV ancienne sans origine attestée, nouvelle configuration API | Frontière de sécurité bloque avant ouverture des données, non contournée par préférence ou réessai ; pas d'effacement ; reprise seulement installation/origine attestée | I/A selon mobile README liaison d'origine |
| V10 | Recherche Découvrir locale sur corpus partiel, 0 résultat, offline | Ne pas annoncer absence globale ; retrouver filtre, accès au corpus acquis, relancer quand pertinent sans détour ; aucune opportunité fictive | W/I : discovery_stage08_local_first, discovery_search_keyboard |
| V11 | Recherche carte/grille, interruption par notification puis retour | Reprendre query, filtres, viewport/position utiles ; ne pas demander GPS silencieusement ou si permission refusée ; carte indisponible n'empêche pas d'explorer liste | W/I/A : discovery_search_keyboard, discovery_stage08_local_first, native_permission_gateway |
| V12 | Opportunité dont ancienne disponibilité locale, réservation/participation refusée après revalidation | L'ancien contenu n'est pas présenté comme garantie ; action owner refusée avec raison utile ; aucune réservation locale inventée | W/I : discovery_stage08_action_boundary |
| V13 | Mark depuis une autre application avec texte, URL et document ; coupure pendant envoi | Conserver original et brouillon privé ; pas de fake réception/compréhension ; reprendre la même action owner ; pas de bibliothèque « Mes réceptions », pas de chat générique | W/I/A : mark_multimodal_intake, mark_share_ingress, native_file_acquisition |
| V14 | Mark déterministe demande clarification, then app background, confirmation sensible expirée | Restauration de question et texte utile ; confirmation revalidée, idempotence ; pas de réexécution aveugle | W/I : mark_mature, mark_navigation |
| V15 | Démarche en cours, prérequis absent, preuve locale, réseau indisponible | Distinguer ressource/document/justificatif/preuve ; préparer si contractuellement permis ; Readiness seulement owner ; continuer le reste sans écran bloquant | W/I : journey_reference_depth, resource_resilience_checkpoint4_sync |
| V16 | Journey personnel pour Espace bénéficiaire, changement actif vers autre Espace pendant refresh | Lien en cours conserve propriétaire, destination et bénéficiaire ; jamais préconditions ou contenus transférés implicitement | W/I : space_beneficiary_journey_local_first, actor_context_stabilization |
| V17 | Documents et partage, version locale privée, droit révoqué puis retour du réseau | Conserver le patrimoine local selon contrat sans présenter contenu devenu interdit ; retrait des projections/rendus concernés, pas simple filtre esthétique, version exacte choisie | I/A : lf5_sync_reconciliation, native_file_acquisition |
| V18 | Payment : bouton confirmé localement, transport interrompu avant réponse, relance après app kill | Distinguer opération préparée/attente/réconciliation et confirmation réelle ; clé stable, aucune double exécution, vérifier retour owner ; pas de paiement réel en qualification | W/I/A : payment_obligation_retry, lf5_outbox_reconciliation |
| V19 | Access : credential affiché avant échéance, offline puis expiration/révocation | Ancien code/representation ne crée pas droit ; validation refusée ou indisponible selon contrat, pas d'optimisme ; scanner/admission propriétaire distincts | W/I/A : access_offline_qr, occurrence_sync_revocation_l6 |
| V20 | Jour J/Live : permission caméra refusée, opérateur autorisé, retour settings | Expliquer conséquence concrète et solution disponible ; pas de scan fictif, journée ne dépend pas automatiquement de Live ; même contexte après retour | W/I/A : native_permission_gateway, occurrence_continuity_l6, occurrence_scanner_context_race |
| V21 | Conversation avec message média en attente, écriture locale plus changement Profile | Lecture utile des messages connus, brouillon privé, envoi uniquement owner ; retry identique sans double message, cumul d'erreurs non répétitif | W/I/A : conversation_local_delivery, conversation_mature_repository, outbox_processor |
| V22 | Notification lue, push en double ou arrivée pendant une action, lien sur objet inaccessible | Push signal, pas vérité ; aucune action ou navigation aveugle, retour au travail précédent ; statut de lecture synchronisé seulement selon contrat | W/I/A : notification_read_delivery, notification_router, c6_notification_composition |
| V23 | Moi et Historique, profil expérimenté, session expirée | Identité connue sans mélange, accès local autorisé selon politique ; reauth avant opération sensible, arrière-goût non technique ; historique n'est pas feed | W/I : history_local_first, session_recovery |
| V24 | Équipe simple membre vs mandataire de Space, offline, mandat révoqué | Actions autorisées réellement, pas de déduction par Team/Membership ; aucune élévation locale ; statut d'inconnu distinct d'interdit | I : actor_context_stabilization, space_work_mt7 |
| V25 | Huit archétypes : Activités, Initiatives, Créations, Productions, Programmes, Prestations, Commerce, Transport ; pour chacun ouvrir Métier, profondeur, geste owner et retour | Destination habituelle et gestes spécifiques, aucune « fiche universelle » qui efface différences ; pas de seconde instance métier ; mêmes repères de navigation, droits et retours | W/I : space_work_g1/g2/g3/g4, space_work_mt7 ; exécuter huit variantes requérant des fixtures différentes |
| V26 | Appuis/économie, actualisation échoue alors qu'un droit de lecture persiste | Pas de rafraîchissement bruyant ; pas de cadeau, crédit ou reward fictifs ; action de dépense/retrait revalidée | W/I : appuis_silent_refresh |
| V27 | Fusion de comptes : utilisateur souhaite poursuivre alors que plan incomplet | Préparation affichée honnêtement ; aucune fusion, réaffectation de droit ni transfert de données sans décision Q07 ; retour stable | W/I : account_merge_preparation_screen |
| V28 | Utilisateur régulier veut simplement consulter, aucune échéance ni tâche à faire | Aucune injonction à rester, pas de CTA intrusifs, pas de badge sans écart réel ; les quatre destinations + Mark restent identifiables | W/A : now_gallery_scenarios, mobile charte |
| V29 | Petit écran 320/360 dp, clavier ouvert, textScale 2.0, contrastes clair/sombre, TalkBack et réduction motion | Contenu et CTA essentiel accessible sans recouvrement ni troncature ; ordre sémantique, focus, libellés, touch targets selon charte et plateformes ; aucun mouvement obligatoire | W/A : discovery_search_keyboard, now_screen, journey_n3_2027_experience, audit visuel |
| V30 | Tablette / grande largeur, changement orientation, action interrompue | Navigation compacte/rail selon espace disponible, mêmes destinations/icônes ; préserver état utile, sélection et saisie ; ne pas déplacer l'action essentielle selon fréquence d'usage | W/A : now_cross_surface_contract ; charte runtime |
| V31 | Stockage local limité ou fichier inaccessible, contenu distant non nécessaire | Continuité des autres sections, signal métier précis pour le fichier indisponible ; jamais effacer outbox/brouillons arbitrairement ; aucun auto-upload inattendu | I/A : native_file_acquisition, lf5_outbox_reconciliation |
| V32 | Périmètre d'autorité inconnu + tentative navigation profonde depuis un widget + petit écran | Résoudre d'abord auteur et destination owner, réduire surface si projection partielle, auth/autorisation avant affichage ; retour à un emplacement stable, navigation et gestes usuels inchangés | I/A : notification_router, guest_router, encrypted_profile_database |
| V33 | Synchronisation d'un contenu en cours de lecture, nouvel élément change priorité en milieu de scroll | Ne pas déplacer texte ou bouton sous le doigt ; mise à jour stable à ancre de contenu, sauf révocation/sécurité qui doit s'appliquer immédiatement ; signal utile seulement | W/I : now_cross_surface_contract, lf5_sync_reconciliation |
| V34 | Développeur ajoute une variante de composant ou état nouveau sans nouvelle destination | Contrat limité au registre local ; version inconnue fallback sûr; les surfaces courantes et permissions demeurent identiques ; tester changement de contexte sans régression | U/W : toutes suites des surfaces touchées, pas de moteur générique par principe |

**Lecture:** les noms d'entrée sans suffixe renvoient à `mobile/test/<nom>_test.dart`. Les lignes avec plusieurs variantes exigent des essais séparés ; elles ne comptent pas comme un succès à l'unité. Les références ne démontrent pas que l'essai proposé existe déjà tel quel. Certaines situations Android exigent instrumenter manuellement arrêt processus, reprise app, TalkBack, partage et gestion de permissions.

## 3. Cas Now : trois exemples conceptuels (données fictives, aucun screenshot réel)

```text
A — situation connue et calme        B — connexion absente, snapshot utile
[Contexte : personnel]              [Contexte : personnel]
Tout est en ordre.                   Régulariser votre inscription
                                     [Reprendre la démarche]
                                     
[Navigation stable + Mark]          [Navigation stable + Mark]

C — inconnue, pas de snapshot        D — inconnue + travail local P
[Contexte : personnel]               [Contexte : personnel]
Situation actuelle non établie.      Situation actuelle non établie.
                                     Brouillon à reprendre*
[Navigation stable + Mark]           [Continuer]*

                                     [Navigation stable + Mark]
```

`*` Seulement si le brouillon existe, est accessible dans le contexte et possède une route de reprise déjà autorisée. Sans route légitime ne pas fabriquer l'action. Le texte de C/D est une hypothèse éditoriale à confronter à la charte, non une prescription finale ; une information concrète/utile est préférable au statut technique et la navigation suffit parfois. B n'est pas une affirmation d'autorité actuelle : avant action sensible, owner doit confirmer. Dans A le calme n'est pas un CTA de rétention. Une composition stable est une vue, pas quatre écrans. Aucun redessin du Mark.

## 4. Mesures : propositions et protocole

| Indicateur utilisateur / technique | Mesure reproductible | Comparaison et garde-fou |
|---|---|---|
| Réussite tâche, erreurs et reprises | Succès métier attesté par owner ou résultat local autorisé ; nombre d'abandons et reprises réussies sur scénarios V01–V34 | Baseline même corpus/conditions, même droits ; succès visuel seul insuffisant |
| Temps et étapes inutiles | Chronométrer du geste initial jusqu'au résultat, inclure reprise, attente réelle, correction ; compter interactions imposées | médiane/p90, toutes tentatives et échecs conservés; séparer actions locales/serveur, pas d'objectif « temps passé » |
| Retrouvabilité et repères | Nouvelle personne et régulière, tâches assignées sans expliquer le chemin ; nombre de mauvais onglets/retours ; localiser CTA sur état success/empty/partial/stale | Ne pas réduire mécaniquement le nombre de taps en supprimant validations utiles |
| Messages techniques | Compter alertes, répétitions même cause, surface bloquée et durée, raison métier utile vs diagnostic technique | Aucune alerte routinière répétée; jamais masquer un refus qui engage une décision; évaluer contenu des messages |
| Latence de contenu local | Trace monotone lancement/retour→premier contenu local utilisable; froid/chaud, faible stockage; sans serveur et réseau lent | baseline appareil, p50/p95, distinguer first frame, donnée et interaction; aucune donnée mesurée à ce stade |
| Fluidité | Mesurer frames jank et raster/UI thread sur APK profil Android / interaction réelle, pas widget tests | même appareil, densité et scénario; désactiver motion sur demande sans supprimer fonctionnalité |
| Accessibilité | TalkBack, navigation clavier/focus, ordre sémantique, zoom/textScale, contrastes et Reduce Motion; tests widget automatisés et revue réelle | seuils charte existante; aucune régression sur CTA/premier usage; ne pas inventer certification |
| Ressources | Mémoire haute, CPU, octets réseau, écritures disque, taille cache, cycles wakeup, long silence; app profil et mesures appareil comparables | stocker uniquement ce qui aide la continuité ; budget batterie mesuré distinct de CPU/énergie modélisée |
| Maintenabilité | Compter compositions identiques et branches de conditions répétées par surfaces, tests invariants, bugs par changement comparable, temps de diagnostic | ne pas récompenser suppression brute de lignes, composant spécialisé utile reste spécialisé |
| Sécurité/confidentialité | V06/V08/V09/V16/V17/V19/V24/V27/V32 : données, routes, effets, token, caches et rollback ; refus explicites, test de concurrence lorsque owner le requiert | tolérance zéro effet non autorisé ou fuite vérifiée ; résultat négatif documenté ; pas de recueil de navigation personnelle à des fins métriques |

## 5. Ordre de qualification après validation humaine

1. Geler SHA fonctionnel de référence, inventaire de tests et résultats exacts par lane. Relever baseline app synthétique (Android neuf/legacy attesté séparément). Aucune migration ou donnée réelle.
2. Qualifier invariants de composition et contrat du propriétaire par U/W avant toute généralisation. Utiliser la matrice A2 existante en test de non-régression, non en refonte.
3. Choisir Now comme pilote borné : V02–V06 et V28–V33. Conserver le geste et la destination; instrumenter uniquement traces locales de test et diagnostics anonymes.
4. Rejouer les autres surfaces et scénarios croisés, discriminants offline/profil/espace/permissions. Intégration owner réelle isolée avant conclusion.
5. Qualifier appareil Android, restauration, origine et permissions natives. Aucun test iOS sans host réellement présent. Comparer baseline/candidat mêmes conditions. Échec critique interdit une conclusion de clôture ; un compromis visuel discutable est une décision de revue.
6. Rendre rapport par scénario : SHA, type environnement, appareil/build, données, résultat, trace/screenshot le cas échéant, limites, vérification non exécutée. Ne pas convertir nombre d'assertions ou de tests recouvrants en couverture de tous les cas.

## 6. État des vérifications antérieures au projet d'étude

Le relevé du 29 déc. 18:27 UTC pour le SHA c150120 : [CI intégrée](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52577444744), E2E vert, PR-fast et cinq jobs PostgreSQL verts, job Services interrompu après succès T31/T34A/T32, T33 non exécuté. Django : 4 498 tests exécutés, 4 409 réussis, 86 ignorés, 2 échecs + 1 erreur exclusivement composants intelligence (job `162685267374`), [APK DEV debug](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52577444981) vert ; [Mobile CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52577444769) encore en cours ; [sécurité](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52577444709) rouge. Aucun résultat ne certifie immédiatement V01–V34 ni Android matériel. Reprendre les rapports Q01–Q08 existants, particulièrement MOB-01 à 18 et [rapport de clôture fonctionnelle](../../implementation/functional-completion-2026-12-28/RAPPORT-CLOTURE-FONCTIONNELLE.md). Certains anciens constats (parseur, backend origin) ont été corrigés dans la mission fonctionnelle : ne pas les compter comme défauts actuels sans nouvelle preuve.

## 7. Index source des entrées de test consultées

Existence/identité du blob vérifiées via connecteur au SHA c150120 ; pour les tests non lus intégralement, pas d'inférence de couverture. `mobile/test/` :
- [access_offline_qr_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/access_offline_qr_test.dart) — `aee975c2d81989f52a51806fd6f2f85558a73594`
- [account_merge_preparation_screen_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/account_merge_preparation_screen_test.dart) — `d59b3f459a1873b2d3e77a2c717d9778788ca25e`
- [account_session_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/account_session_test.dart) — `73483cc6db7793408086b401efdfe2ec5b77a325`
- [actor_context_stabilization_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/actor_context_stabilization_test.dart) — `c445bdefcfa852e83e13d8be5982384d563eb647`
- [appuis_silent_refresh_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/appuis_silent_refresh_test.dart) — `5aebcecfabbbe8ef223be98e83fa9734019fc820`
- [c6_notification_composition_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/c6_notification_composition_test.dart) — `3bd70dbb2eb693d37d4cae594629f7ed4572e3e4`
- [conversation_local_delivery_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/conversation_local_delivery_test.dart) — `f3e371fe64120ae2133a37bb804f791153d6f752`
- [conversation_mature_repository_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/conversation_mature_repository_test.dart) — `a9651c60739979b97695f8778dad4f29800994cc`
- [discovery_search_keyboard_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/discovery_search_keyboard_test.dart) — `47081e46b54035965d4ee38c7418c4c3c4b20711`
- [discovery_space_shared_flow_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/discovery_space_shared_flow_test.dart) — `b08e783c502a7881fa1873316340fa30c32ce0ef`
- [discovery_stage08_action_boundary_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/discovery_stage08_action_boundary_test.dart) — `12f0d7bdf4bfdae265b9c1c245000eff9eb1c439`
- [discovery_stage08_local_first_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/discovery_stage08_local_first_test.dart) — `aa3500ad42bd11ad3b6254830283a333bfe43215`
- [encrypted_profile_database_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/encrypted_profile_database_test.dart) — `bcaa7662cf04e9203571cc5fb59abd72f36f429d`
- [guest_router_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/guest_router_test.dart) — `96e2753944c603cddd99063966ea10064356c909`
- [history_local_first_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/history_local_first_test.dart) — `7db4e25d3d822f9c3abbf6707bc717e66e9e9103`
- [journey_n3_2027_experience_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/journey_n3_2027_experience_test.dart) — `c4b08e998cc2d25174b9bb3733d4eff73b5abaf2`
- [journey_reference_depth_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/journey_reference_depth_test.dart) — `ce7481c2cad9c8ae97493634fac097699bf9cc76`
- [lf5_outbox_reconciliation_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/lf5_outbox_reconciliation_test.dart) — `642a47a05c9d7db9c1f044f9878fa53d6f782fef`
- [lf5_sync_reconciliation_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/lf5_sync_reconciliation_test.dart) — `3b9b292428c5cc15b343dfd5bfcdf80feb94774c`
- [mark_mature_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/mark_mature_test.dart) — `030b74748e87f06a0874a9a44db27866e7c606ea`
- [mark_multimodal_intake_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/mark_multimodal_intake_test.dart) — `8c456584d373cf2ad1b56008018d8cccdc19a25f`
- [mark_navigation_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/mark_navigation_test.dart) — `286e7f969cb61f1d1c846133dec4eccd3c91002f`
- [mark_share_ingress_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/mark_share_ingress_test.dart) — `4756022d0600921de7a6076409ffc1b2807fcc4b`
- [native_file_acquisition_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/native_file_acquisition_test.dart) — `eb7b2a8a621295fc557dfb1e651998700d366a63`
- [native_launch_contract_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/native_launch_contract_test.dart) — `c34383426a92c6b6869d4270c909f0fcc03ec1b2`
- [native_permission_gateway_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/native_permission_gateway_test.dart) — `5176517969d0ef372549397bf766cd9127a97cac`
- [notification_read_delivery_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/notification_read_delivery_test.dart) — `4bdaf3f90c5e229acbaa949ee824ebd63958f982`
- [notification_router_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/notification_router_test.dart) — `b28be50a9b098a59bbef6842eec9868fa62bc50a`
- [now_cross_surface_contract_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_cross_surface_contract_test.dart) — `16e97c66aedf293ff92ef31234ada5eaa9016d09`
- [now_gallery_scenarios_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_gallery_scenarios_test.dart) — `cda4162cd6d9be70521f1b99e9041e71565b2f71`
- [now_owner_action_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_owner_action_test.dart) — `2478617d008d5db5a48122babee41fe2d5b7822e`
- [now_screen_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_screen_test.dart) — `742f63fbbc64fe2d9afba5804c32099449d00173`
- [now_selector_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_selector_test.dart) — `8ab52d05b983a00ee1a845f8e788afde9f6a3be5`
- [now_waitlist_decision_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_waitlist_decision_test.dart) — `393f44b8d29d684de84262aae1826a86f89931f1`
- [occurrence_continuity_l6_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/occurrence_continuity_l6_test.dart) — `03b42b62a177341d1feff42db20d6b526d71f72c`
- [occurrence_scanner_context_race_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/occurrence_scanner_context_race_test.dart) — `91c0b77695097d99ae82b9ea828827f5d6922ea2`
- [occurrence_sync_revocation_l6_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/occurrence_sync_revocation_l6_test.dart) — `52bf87409e6502888feeaeffb8e2bf1534f5029d`
- [onboarding_flow_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/onboarding_flow_test.dart) — `8b98ef78e840536d3e80d6b06839d1269860142f`
- [outbox_processor_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/outbox_processor_test.dart) — `a13bdda857c80c6f9c673ba870f83e0c6c2e07d8`
- [payment_obligation_retry_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/payment_obligation_retry_test.dart) — `d27d238f03de7ad9dc57620bf4ea810c7bafeeaf`
- [resource_resilience_checkpoint4_sync_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/resource_resilience_checkpoint4_sync_test.dart) — `2c9ea342d56d8b1f9fb4cdf502963d1eef29b2d6`
- [session_recovery_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/session_recovery_test.dart) — `33442e9a1f93daf616ee96bef62c25fe2bf6a264`
- [space_beneficiary_journey_local_first_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/space_beneficiary_journey_local_first_test.dart) — `938652d67dc849aa2017c0cf6dea1654a1971107`
- [space_work_g1_realizations_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/space_work_g1_realizations_test.dart) — `175c3b52d30f342656a396a3b7ce69dda9ae19fe`
- [space_work_g2_depth_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/space_work_g2_depth_test.dart) — `2d58d628ed6adf6f72b3cb6857aa791d6dd821ab`
- [space_work_g3_depth_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/space_work_g3_depth_test.dart) — `17cfdfa5f5f6a33aaf966781e4ea5ca1dc80989c`
- [space_work_g4_depth_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/space_work_g4_depth_test.dart) — `42d5e48281a876c5c70bd29c244971936359430f`
- [space_work_mt7_test.dart](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/space_work_mt7_test.dart) — `4c5ba47e27d695bcc87e3ec773cc386f234c959f`


## Phase II — prolongement canonique des scénarios (non exécutés)

Les cas V01–V34 historiques sont conservés. Les nouveaux Q2... sont des extensions discriminantes de ces situations, pas une nouvelle qualification de ce qui a déjà été couvert. Préconditions synthétiques ; aucun paiement, envoi réel, données de production ou accès hors mandat. Tests réels seulement après autorisation, mêmes niveaux U/W/I/A qu'en phase I ; les budgets II-04 sont des objectifs proposés. Voir [matrice](10-MATRICE-DECISIONS.md).

### Q2C01 — Complète V14/V22

- **Préconditions :** Profil autorisé et cible connue, autre cible cachée
- **Étapes :** chronométrer chemin normal puis recherche/Mark; choisir cible, retour
- **Résultat attendu :** même destination/resultat, refus cible cachée
- **Invariants métier :** owner seul décide; aucun nouvel objet
- **Sécurité :** Scope Profile/Space; zero fuite existence
- **Performance (objectif proposé) :** p50/p90 temps actif/détours, même succès
- **Comportement interdit :** inventer action ou relancer navigation automatiquement
- **Environnement :** Web + Android modeste, fixture synthétique
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** C01

### Q2C02 — Complète V15/V17

- **Préconditions :** Deux versions de PDF, une autorisée et une révoquée
- **Étapes :** préparer Requirement, sélectionner référence autorisée, comparer avec réimport; révoquer pendant choix
- **Résultat attendu :** version exacte transmise si owner le permet; refused sinon, saisie reste
- **Invariants métier :** possession ≠ preuve/satisfaction
- **Sécurité :** vérifier droit actuel, pas upload implicite
- **Performance (objectif proposé) :** octets et temps actif, au moins une ressaisie évitée si possible, même succès
- **Comportement interdit :** faux readiness, ancienne version cachée
- **Environnement :** API recette, Web et Flutter, PG si mutation
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** C02

### Q2C03 — Précise V07–V10/V15

- **Préconditions :** FormVersion publiée, saisie partielle, faible stockage
- **Étapes :** écrire, interrompre process, relancer ; owner change/retire request, reprendre puis confirmer
- **Résultat attendu :** récupérer dernière écriture confirmée, signaler quota ou conflit réel
- **Invariants métier :** aucune soumission/Readiness locale
- **Sécurité :** même actor, droits et version
- **Performance (objectif proposé) :** durée reprise; 0 perte d'écriture déclarée confirmée
- **Comportement interdit :** recommencer/valider silencieusement; cacher required
- **Environnement :** Android kill, Web reload, API environnement isolé
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** C03 ; B202

### Q2C04 — Prolonge V06/V29

- **Préconditions :** Profil A données ordinaires, Profil B ; autofill OS optionnel
- **Étapes :** ouvrir formulaire, accepter puis modifier valeur; changer Profile; désactiver autofill
- **Résultat attendu :** valeur modifiable et saisie manuelle, jamais données A sous B
- **Invariants métier :** préfill ≠ preuve ni vérification
- **Sécurité :** aucun auto-fill de champs sensibles ni partage implicite
- **Performance (objectif proposé) :** champs et temps saisis ; même exactitude
- **Comportement interdit :** conserver secret ou pré-remplir source étrangère
- **Environnement :** Android/iOS si hôte; lecteur écran, Web
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** C04

### Q2C05 — Précise V24/V25

- **Préconditions :** Owner d'action ordinaire, trois objets dont un droit révoqué, action batch envisagée
- **Étapes :** sélectionner, examiner conséquence, révoquer droit, confirmer en recette; injecter échec
- **Résultat attendu :** résultat par objet, refus attendu, atomicité conforme owner
- **Invariants métier :** chaque objet même autorité requise
- **Sécurité :** pas transfert de Mandate/Payment/Access implicite
- **Performance (objectif proposé) :** mesurer gestes/temps et nombre erreurs, pas valider gain si erreur accrue
- **Comportement interdit :** action batch arbitraire/rollback mensonger
- **Environnement :** API PostgreSQL isolée, Web/mobile si pilote validé
- **Niveau / état :** Prévu U/I/A, non exécuté
- **Décisions :** C05

### Q2C06 — Prolonge V22/V28

- **Préconditions :** Mêmes faits et événement redélivré, préférence mail/push désactivée
- **Étapes :** consommer événement deux fois, modifier règle et autorité, revenir dans Now
- **Résultat attendu :** une notification légitime si condition, aucune répétition sans cause ni envoi externe réel
- **Invariants métier :** notifications ≠ vérité; règle owner scoping
- **Sécurité :** no payload sensible ou destinataire implicite
- **Performance (objectif proposé) :** compter interventions/notifications par fait
- **Comportement interdit :** rappel inventé, e-mail réel, déclenchement cross-Space
- **Environnement :** Django/PostgreSQL synthetic, Flutter lecture
- **Niveau / état :** Prévu U/I, non exécuté
- **Décisions :** C06

### Q2C07 — Prolonge V18/V19/V21

- **Préconditions :** brouillon réversible et paiement/accès synthétique irréversible, réponse interrompue
- **Étapes :** annuler texte local; tenter annuler opération confirmée; perdre réponse puis même-key retry
- **Résultat attendu :** brouillon corrigé, action owner explicite, reçu réconcilié sans doublon
- **Invariants métier :** compensation distincte, aucun paiement réel
- **Sécurité :** confirmation selon risque, autorité à jour
- **Performance (objectif proposé) :** temps actif et 0 double effet
- **Comportement interdit :** Undo fictif ou retry nouveau key de même intention
- **Environnement :** API PG recette, Web/Android; provider sandbox
- **Niveau / état :** Prévu U/I/A, non exécuté
- **Décisions :** C07

### Q2C08 — Précise V15/V25/V29

- **Préconditions :** Deux offres avec conditions différentes et un fait absent
- **Étapes :** comparer dans la destination, ouvrir détails, modifier filtre, choisir manuellement
- **Résultat attendu :** faits correctement présentés, manque ni résultat assimilé à impossible
- **Invariants métier :** aucun score/Readiness fabriqué
- **Sécurité :** autorisation et min disclosure
- **Performance (objectif proposé) :** mesurer erreurs de compréhension, temps et lisibilité
- **Comportement interdit :** ranking caché et décision automatique
- **Environnement :** Web/mobile petit écran, lecteur écran
- **Niveau / état :** Prévu W/A, non exécuté
- **Décisions :** C08

### Q2B201 — Prolonge V14/V31, couvre B02–B08 de S053

- **Préconditions :** Mark personnel/Space, mock texte deux images PDF et audio; réseau limité
- **Étapes :** capturer, refuser microphone puis texte, enregistrer, kill, reprendre; envoyer après sélection; perte réponse
- **Résultat attendu :** pièces intactes, même composition restaurée, reçu exact et aucun faux acte
- **Invariants métier :** reçu ≠ exécution, pas IA obligatoire
- **Sécurité :** scope et autorisation, aucun upload avant choix
- **Performance (objectif proposé) :** octets/temps de reprise, 0 recapture si staging confirmé
- **Comportement interdit :** perte audio faute transcription, duplication ou succès fictif
- **Environnement :** Android matériel, Chrome/Web mobile; fichiers synthétiques
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** B201 ; B206

### Q2B202 — Complète V07–V10/V14

- **Préconditions :** Appareil A brouillon privé non soumis, B même Profile authentifié
- **Étapes :** A compose et sauvegarde; B ouvre; A ferme/reprend et soumet explicitement; B relit résultat owner
- **Résultat attendu :** B ne lit pas le brouillon privé par défaut, A retrouve composition si stockage conservé, B seulement résultat autorisé
- **Invariants métier :** état local vs synchronisable distinct
- **Sécurité :** aucun upload de brouillon privé ni token
- **Performance (objectif proposé) :** mesurer reprise locale et propriétaire séparément
- **Comportement interdit :** sync automatique, promesse de récupération après désinstallation
- **Environnement :** 2 appareils, Web/mobile, API recette
- **Niveau / état :** Prévu I/A, non exécuté
- **Décisions :** B202

### Q2B203 — Complète V15/V33

- **Préconditions :** Deux appareils autorisés, même FormVersion / Resource ; modifications concurrentes
- **Étapes :** A et B chargent, modifient simultanément, soumettent puis reconnecter A
- **Résultat attendu :** état owner exact, conflit explicite si non commutatif, aucun écrasement silencieux non prévu ; caractériser comportement actuel
- **Invariants métier :** owner valide FormVersion et écritures
- **Sécurité :** même Profile, droits et révision
- **Performance (objectif proposé) :** temps à convergence p95, octets, erreurs
- **Comportement interdit :** LWW universel ou état optimiste comme résultat
- **Environnement :** API PG concurrente, Web + Android
- **Niveau / état :** Prévu I/A, non exécuté
- **Décisions :** B203

### Q2B204 — Prolonge V06/V17/V24

- **Préconditions :** A et B même utilisateur, autre Profile C, mandat/sécurité révocable, données synthétiques
- **Étapes :** A offline, révocation A depuis B, A reconnecte et tente action/route; C login, A réinstallation isolée
- **Résultat attendu :** owner refuse action après révocation, C aucune fuite; restauration owner autorisée seulement
- **Invariants métier :** token, Profile, Space et origine exacts; pas de remote wipe garantie
- **Sécurité :** zéro lecture étrangère et effet révoqué, secret non copié
- **Performance (objectif proposé) :** temps retrait après reconnexion et reprise; aucun polling infini
- **Comportement interdit :** contourner auth, exposer cache lockscreen ou promettre effacement offline
- **Environnement :** 2 Android dont partagé, Web, API recette
- **Niveau / état :** Prévu I/A, non exécuté
- **Décisions :** B204

### Q2B205 — Prolonge V14/V16/V20/V22

- **Préconditions :** Mark + Discovery + Journey + ressource synthétiques, route invalidée pendant navigation
- **Étapes :** suivre handoffs prévus selon capacités ; refuser rôle, revenir, changer Space
- **Résultat attendu :** identité de cible, actor, retour et état correct; réfus owner
- **Invariants métier :** pas transition métier inventée ni transfert de droits
- **Sécurité :** contrôler lien avant ouvrir et ne pas divulguer objet caché
- **Performance (objectif proposé) :** compter reprises de recherche et navigations
- **Comportement interdit :** route profonde grant implicite
- **Environnement :** API/Flutter widget/Web Android
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** B205 ; C01

### Q2B206 — Prolonge V17/V18/V31

- **Préconditions :** Document synthétique important, A stockage presque plein, interruption réseau et request key stable
- **Étapes :** commencer transfert, annuler après commit simulé, reprendre ; tester autre payload/key et fichier origine
- **Résultat attendu :** réception réconciliée, brouillon/pièce préservés selon politique, validation version
- **Invariants métier :** pas upload de pièce non choisie ; si accepté, reçu seul
- **Sécurité :** scope, provenance et limites de taille
- **Performance (objectif proposé) :** octets transferés, zéro double effet, pas perte pièce privée
- **Comportement interdit :** rejouer key modifiée; recopier originaux pour simple thumbnail
- **Environnement :** Android appareil modeste, Web, serveur test; proxy réseau
- **Niveau / état :** Prévu I/A, non exécuté
- **Décisions :** B206 ; C07

### Q2B207 — Complète V25/V29/V30

- **Préconditions :** Mêmes fixtures et rights personnels et collectifs dans Web/Flutter
- **Étapes :** ouvrir Mark/Now/Métier, déposer intention et reprendre résultat owner par autre client; couper capacité native
- **Résultat attendu :** même conséquence owner, différences de présentation légitimes, fallback chemin standard
- **Invariants métier :** sémantique et permissions conformes chaque archétype
- **Sécurité :** pas de données autre contexte
- **Performance (objectif proposé) :** temps et réussite tâches par client, non égalité pixels
- **Comportement interdit :** déduire parité globale du seul test e2e historique
- **Environnement :** desktop/mobile Web, Android, iOS si disponible
- **Niveau / état :** Prévu W/I/A, non exécuté
- **Décisions :** B207

### Q2D01 — V01 prolongé : récupération et fournisseur absent

- **Préconditions :** Compte synthétique avec et sans e-mail vérifié ; GMS/SMTP facultatifs ; canal test
- **Étapes :** Inscrire sans email/phone ; login manuel ; demander reset pour email connu/vérifié et inconnu ; simuler canal non disponible ; vérifier réponse neutre
- **Résultat attendu :** Compte autonome ; demande neutre, aucun succès d'envoi fictif ; avertissement de récupération clair
- **Invariants métier :** Accounts seul ; aucune identité civile obligatoire
- **Sécurité :** Pas d'énumération, de secret ni d'email réel
- **Performance (objectif proposé) :** Mesurer étapes et durée de création/login ; pas de requêtes excessives
- **Comportement interdit :** Bloquer inscription sans IdP ; débloquer par fausse preuve
- **Environnement :** Django/PG test, Web, Android API24/28 sans GMS
- **Niveau / état :** I/W/A ; proposé non exécuté
- **Décisions :** P2D01

### Q2D02 — V23 prolongé : perte appareil et sessions multiples

- **Préconditions :** Deux appareils A/B et comptes tests ; endpoints session/push identifiés ; owner de test
- **Étapes :** Créer sessions, sortir A hors réseau, retirer appareil depuis B selon owner disponible, reconnecter A ; vérifier état de session et endpoint séparément
- **Résultat attendu :** Local fermé immédiatement ; révocation distante réellement vérifiée si capacité présente, sinon gap ; aucune réactivation silencieuse
- **Invariants métier :** Session ≠ PushEndpoint ≠ Mandate
- **Sécurité :** Données sensibles de A indisponibles selon owner/état ; refus sans scope
- **Performance (objectif proposé) :** Aucun polling permanent ; mesurer délai après reconnexion
- **Comportement interdit :** Prétendre logout à distance alors que réseau absent
- **Environnement :** PG et deux Android synthétiques + Web
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** P2D02

### Q2D03 — V08/V09/V31 prolongés : Keystore et restore appareil

- **Préconditions :** A et B identités, ancienne base synthétique, clés et outbox ; backup/transfer laboratoire
- **Étapes :** Tester migration conforme ; verrouiller clé ; tenter changement d'origine ; transfert OEM et relogin ; ouvrir autre Profile ; retour au premier avec autorisation
- **Résultat attendu :** DB originale préservée, refus clé perdue ; aucune ancienne data autre scope/transfert ; seules données autorisées restaurées
- **Invariants métier :** Séparation origine/Profile ; jamais suppression pour déblocage
- **Sécurité :** Pas de clair, token, QR, private data inter-profile ; limiter copies
- **Performance (objectif proposé) :** Mesurer taille stockage et temps reprise, sans retarder lancement non concerné
- **Comportement interdit :** Remplacer original, utiliser cache de mauvais compte, restaurer droits
- **Environnement :** Android réel deux fabricants API31+ et ancien appareil, PG isolé
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** P2D03

### Q2D04 — V17 prolongé : divulgation minimale et destinataires

- **Préconditions :** Profile et Space synthétiques, document versionné privé, lien révocable owner
- **Étapes :** Partager uniquement champs/version choisis, vérifier visibilité avant/après changement audience puis révoquer ; tester copie déjà reçue selon contrat
- **Résultat attendu :** Tiers voit minimum, lien révoqué inaccessible ; expliquer limite copies externes
- **Invariants métier :** Sharing/Trust/Resource owners, autorité non transférée
- **Sécurité :** Aucune donnée hors audience ni changement de propriétaire par groupe
- **Performance (objectif proposé) :** Pas de copie excessive, mesurer octets/champs demandés
- **Comportement interdit :** Divulguer tout Profile ; prétendre effacer une copie réelle
- **Environnement :** Django/PG, Web et Flutter de recette
- **Niveau / état :** I/W/A ; proposé non exécuté
- **Décisions :** P2D04

### Q2D05 — V19/V24 prolongés : révocation multi-client et concurrence

- **Préconditions :** Accès synthétique owner borné et deux clients autorisés, révocation contrôlée
- **Étapes :** Ouvrir credential puis suspendre, révoquer ou expirer côté owner, reprendre hors/avec réseau, tester deux usages concurrents en sandbox
- **Résultat attendu :** Ancienne représentation n'est pas validité ; refus selon contrat et owner, une consommation au plus
- **Invariants métier :** Access, Credential, Use distincts, aucune Permission déduite
- **Sécurité :** Zéro présentation au mauvais scope et double use ; état inconnu non confirmé
- **Performance (objectif proposé) :** Mesurer délai convergence au retour réseau ; pas de polling permanent
- **Comportement interdit :** Scanner local confirme sans contrat ou réactivation implicite
- **Environnement :** PG transaction, Android physique, Flutter test
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** P2D05

### Q2D06 — V18/V27 prolongés : confirmation et conséquences

- **Préconditions :** Brouillon réversible, action sensible et transaction simulée ; policy ratifiée future
- **Étapes :** Modifier brouillon et annuler ; action sensible afficher impact et confirmer ; couper réseau puis rejouer ; tentative annulation irréversible ; fusion préparée
- **Résultat attendu :** Undo seulement réel, confirmation owner exacte, statut inconnu jusqu'à réponse, fusion refusée si incomplète
- **Invariants métier :** Owner action, idempotence, aucune mutation inventée
- **Sécurité :** Second défi si politique l'exige ; pas de transfert d'autorité
- **Performance (objectif proposé) :** Nombre de confirmations et étapes, erreurs comparées ; garantie sécurité non négociable
- **Comportement interdit :** Supprimer historique/contrôles pour raccourcir parcours
- **Environnement :** Web/Flutter + PG sandbox, aucune transaction réelle
- **Niveau / état :** I/W/A ; proposé non exécuté
- **Décisions :** P2D06

### Q2D07 — Nouveau, pilote passkeys/step-up conditionnel

- **Préconditions :** Domaine/owner/flow ratifiés, credentials tests, Android API24/28+ et Web
- **Étapes :** Ajouter méthode facultative ; vérifier login/annulation sans IdP, perte credential, retrait et recovery ; action sensible avec preuve locale seule
- **Résultat attendu :** Alternative autonome, recovery autorisée uniquement ; local biométrie jamais mandat
- **Invariants métier :** Accounts propriétaire, Profile unique
- **Sécurité :** Challenge serveur et origine ; pas de reactivation implicite
- **Performance (objectif proposé) :** Comparer temps, taux d'abandon et récupération, pas d'objectif avant preuve
- **Comportement interdit :** Forcer hardware/GMS/IdP ; accepter succès local comme serveur
- **Environnement :** Android et navigateur Web de test, backend isolé
- **Niveau / état :** I/A ; proposé conditionnel non exécuté
- **Décisions :** P2D07

### Q2D08 — V15/V19 prolongés : preuve, validité et visibilité

- **Préconditions :** Proof/Trust/Access synthétiques, lecteur autorisé et tiers ; VC externe non requis
- **Étapes :** Afficher preuve ciblée, modifier audience, expirer/révoquer et vérifier ; tester Requirement sans preuve acceptée
- **Résultat attendu :** La provenance/validité vérifiable selon owner ; preuve ≠ Readiness/Access
- **Invariants métier :** Trust et Requirement distincts ; vérification n'accorde aucun droit
- **Sécurité :** Donnée minimale, tiers refusé
- **Performance (objectif proposé) :** Mesurer champs/temps de vérification ; pas de nouveau crypto
- **Comportement interdit :** Afficher un score global ou preuve locale comme acceptation
- **Environnement :** PG/Flutter/Web sandbox
- **Niveau / état :** I/W ; proposé non exécuté
- **Décisions :** P2D08

### Q2D09 — Nouveau : observabilité et dépendances de sécurité

- **Préconditions :** Environnement synthétique et données sensibles fictives, Sentry no-op/option test, CI actuelle
- **Étapes :** Provoquer erreur contrôlée ; inspecter payloads redigés et diagnostics locaux ; désactiver fournisseur ; vérifier gate dépendances sans exécuter attaque
- **Résultat attendu :** App fonctionne sans fournisseur, aucun secret contenu ni donnée réelle ; CI verdict exact sans contournement
- **Invariants métier :** Owner et qualité restent distincts
- **Sécurité :** Secrets, conversations, path QR absents des traces diffusées
- **Performance (objectif proposé) :** Mesurer volume/CPU du diagnostic ; pas de collecte continue
- **Comportement interdit :** Fausse qualification, export données réelles, désactivation contrôle sécurité
- **Environnement :** Flutter/Django isolés et CI, audit MASVS/ASVS futur
- **Niveau / état :** U/I ; proposé non exécuté
- **Décisions :** P2D09

### Q2B101 — V13/V20/V31 prolongés : OS URI et arrêt process, permissions

- **Préconditions :** Android réel, Profile A/B, médias/fichiers fictifs, storage limité
- **Étapes :** Partager texte/fichier, refuser caméra et location, interrompre picker/envoi, redémarrer et reprendre ; switch Profile ; tester URI fournisseur expirée
- **Résultat attendu :** Preview/staging et erreurs normalisées ; reprise sans double, aucun fichier A vers B ; repli texte/picker selon owner
- **Invariants métier :** Mark/Resource/Scanner owners, jamais Readiness inventée
- **Sécurité :** Permission contextuelle, aucune capture ou upload automatique
- **Performance (objectif proposé) :** Temps de reprise, bytes/mémoire et étapes ; limites E
- **Comportement interdit :** Demander permissions globales, perdre autres champs, scanner faux succès
- **Environnement :** Android API24/33/35 réel, faible RAM, PG isolé, doubles fakes utiles
- **Niveau / état :** U/I/A ; proposé non exécuté
- **Décisions :** B101

### Q2B102 — V22/V32 prolongés : App Links vérifiés + cold/warm

- **Préconditions :** Domaine et signature de recette validés, URL publique et privée fictives, mauvais Profile
- **Étapes :** Ouvrir lien valide depuis app fermée, chaleureuse et login requis ; suivre URL invalide/révoquée, changer Space, retour arrière
- **Résultat attendu :** Destination prévue ou refusal/repli sûr ; public sans auth si owner le permet
- **Invariants métier :** Lien ne crée ni autorité ni mutation
- **Sécurité :** Pas de données privées divulguées, vérification scopes et lien valide
- **Performance (objectif proposé) :** Mesurer délai ouverture utile, pas de full refresh inutile
- **Comportement interdit :** Forcer URL inconnue ou ouvrir privé avant auth
- **Environnement :** Android réel 24/31/35 et deux launchers ; Web fallback
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** B102

### Q2B103 — V22 prolongé : lock-screen, doublons et push absent

- **Préconditions :** 2 Profiles, notifications test, appareil verrouillable, FCM optionnel
- **Étapes :** Refuser permission, receive duplicate synthétique, désactiver FCM, changer Profile, lockscreen et tap ancienne notification
- **Résultat attendu :** Inbox utilisable ; alertes discrètes/dédupliquées ; scope auth owner revalidé
- **Invariants métier :** Notification = signal ; read state owner
- **Sécurité :** Pas de contenu privé ni fausse confirmation ; ancienne notif ne réactive rien
- **Performance (objectif proposé) :** Alertes par événement, bytes/battery, pas de polling
- **Comportement interdit :** Afficher conversation sensible sur écran verrouillé ; confirmer paiement inline
- **Environnement :** Android API24/26/33+ réel, test backend, pas d'envoi réel
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** B103

### Q2B104 — V02/V32 prolongés : absence et vieillissement widget

- **Préconditions :** Widget opt-in synthétique, profile A/B, aucune puis projection autorisée puis stale
- **Étapes :** Installer widget vide, publier snapshot minimal, offline long, fermer session ou changer Profile, tap, retirer widget
- **Résultat attendu :** Message neutre sans fait ; expiration/clear et tap auth ; vrai calme seulement établi et pas d'affichage ancien comme normal
- **Invariants métier :** Snapshot ≠ owner ; Now stable
- **Sécurité :** Zéro titre privé, QR, détail de paiement hors app ; pas d'effet de mutation
- **Performance (objectif proposé) :** Coût idle quasi nul à mesurer, refresh borné ; aucune attente de lancement
- **Comportement interdit :** Affirmer calme sans donnée, afficher autre Profile, poller continuellement
- **Environnement :** Android réel deux launchers API24/26/33+
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** B104

### Q2B105 — Nouveau : raccourci pilote opt-in et repli

- **Préconditions :** Validation pilote ; launcher API25/26+, API24 et compte non autorisé
- **Étapes :** Comparer ouverture shell et raccourci Mark ; pin avec consentement ; switch compte, ancien raccourci, absence support
- **Résultat attendu :** Même destination, auth selon state ; aucune ressource privée exposée, fallback shell
- **Invariants métier :** Aucune mutation/autorité par shortcut
- **Sécurité :** Libellé non privé ; compte actuel vérifié
- **Performance (objectif proposé) :** Temps et étapes vs shell, coût idle à mesurer
- **Comportement interdit :** Supprimer Mark du shell ; générer raccourcis à chaque contexte
- **Environnement :** Android API24/25/26, launcher réel, scénario synthétique
- **Niveau / état :** I/A ; proposé conditionnel non exécuté
- **Décisions :** B105

### Q2B106 — V29/V30 prolongés : predictive back, Autofill, biométrie

- **Préconditions :** Grand texte, TalkBack, système API24 et API33/34 ; profil test
- **Étapes :** Ouvrir formulaire, clavier/autofill actif si dispo, geste back/annulation, interrompre, biométrie refusée, reprendre
- **Résultat attendu :** Même repères, restauration valide, focus/labels, alternative saisie et auth
- **Invariants métier :** Protection locale n'est pas décision métier
- **Sécurité :** Pas de secret clipboard, absence biométrie ne bypass pas owner
- **Performance (objectif proposé) :** Mesurer retours réussis, temps et erreurs ; aucun layout bloqué
- **Comportement interdit :** Perdre brouillon ou imposer tactile/animation/biométrie
- **Environnement :** Android réel, clavier, TalkBack ; widget tests
- **Niveau / état :** W/A ; proposé non exécuté
- **Décisions :** B106

### Q2B107 — Nouveau : Live Update pilote conditionnel, API36

- **Préconditions :** Seulement si owner suivi réel et policy opt-in validé, environnement synthétique
- **Étapes :** Démarrer suivi engagé, refuser/promotion absente, lock screen, donnée vieillie ou révocation, arrêt manuel/fin activité
- **Résultat attendu :** Aperçu limité, arrêt neutre, notification normale ou app si incapable
- **Invariants métier :** Live OS distinct Jour J et owner ; aucune décision offline
- **Sécurité :** Pas de données privées et pas de tracking continu
- **Performance (objectif proposé) :** Mesurer update count, batterie, délai, bénéfice réouverture ; aucun polling permanent
- **Comportement interdit :** Live constant pour publicité, état fini affiché actif
- **Environnement :** Android API36+ OEM réel et API33 fallback ; iOS futur seulement
- **Niveau / état :** I/A ; proposé conditionnel non exécuté
- **Décisions :** B107

### Q2B108 — Nouveau complément compatibilité : services facultatifs absents

- **Préconditions :** Android modeste API24, appareil sans GMS/NFC, permissions refusées, Web accessible
- **Étapes :** Désactiver services optionnels et lancer parcours auth, Now, Mark, Recherche, owner connu ; comparer repli sans widgets/shortcuts
- **Résultat attendu :** Capacités fondamentales préservées selon contrats ; indiquer uniquement conséquence métier
- **Invariants métier :** Django autorité, aucun fournisseur métier requis
- **Sécurité :** Refus matériel ne crée accès ni partage ; données locales isolées
- **Performance (objectif proposé) :** Startup utile, mémoire, bytes et délai selon E
- **Comportement interdit :** Obliger compte externe, ouvrir permission au lancement, faux succès
- **Environnement :** Android réel + émulateur faible, Web de recette
- **Niveau / état :** I/A ; proposé non exécuté
- **Décisions :** B108

### Q2E01 — V01/V02/V03/V09 (mesures startup en supplément)

- **Préconditions :** APK profile/release, Profile synthétique scope vérifié, public/local connus; 30 répétitions chaque classe.
- **Étapes :** Démarrer après force-stop, puis retour chaud, réseau 400kbit/s ou absent ; désactiver fournisseur optionnel simulé ; ouvrir lien entrant légitime.
- **Résultat attendu :** Premier contenu local utile, destination et état owner gardés ; échec optionnel sans blocage ; erreur binding explicite.
- **Invariants métier :** Liaison/session et données exactes avant private; inconnu≠calme.
- **Sécurité :** Aucune ancienne DB/Profile, aucune exécution de lien non autorisé.
- **Performance (objectif proposé) :** TTID p95≤2.5s et utile local≤3.5s, warm≤1.5s, propositions à calibrer.
- **Comportement interdit :** Bypass binding, spinner masquant erreurs, inventer calme ou login.
- **Environnement :** Android A0/A1/A2 physique, hors production, DevTools/ADB.
- **Niveau / état :** Intégration+appareil, proposé non exécuté
- **Décisions :** E01

### Q2E02 — V05/V29/V30/V33 (profil rendu)

- **Préconditions :** APK profile, collections synthétiques 10/100/500 selon fenêtre, textscale1/2, CPU modeste.
- **Étapes :** Scroll, retour et reprise 10 cycles, ouvrir liste/média/Now ; tracer UI/raster/build/PSS en 60 Hz; tester text scale et orientation.
- **Résultat attendu :** Stable ancre, repères, aucune action cachée ; pas perte d'état.
- **Invariants métier :** Owner actions/continuations intactes ; révocation prime.
- **Sécurité :** Pas de donnée autre contexte lors recycler widgets.
- **Performance (objectif proposé) :** ≥95% frames ≤16.7ms à 60Hz, gel≤250ms hors OS; PSS≤250MiB lecture, croissance≤10% après stabilisation, P.
- **Comportement interdit :** Optimisation en cachant données ou désactivant a11y.
- **Environnement :** Android A0/A1/A2, profile mode.
- **Niveau / état :** Widget+profil matériel, proposé non exécuté
- **Décisions :** E02

### Q2E03 — V05/V06/V16/V18/V21/V22 (budget et coalescence)

- **Préconditions :** Mock transport instrumenté, 2 Profile/Space et versions, backlog owner ; signaux simultanés.
- **Étapes :** Déclencher resume/push/reconnect, même source et demandes répétées ; intercaler invalidation, 429/503/403 et changement Profile ; delta 200+ messages.
- **Résultat attendu :** GET équivalents coalescés, dernier état owner et backlog repris, refus connu non répété, erreur ciblée.
- **Invariants métier :** Scope/source/generation, autorité revocation, idempotence.
- **Sécurité :** Aucun ancien token utilisé, pas de cache partagé entre actors.
- **Performance (objectif proposé) :** 0 GET dupliqué même generation, borne cycle et bytes ; aucun retry en boucle, P.
- **Comportement interdit :** Déduire accès d'un push, redémarrer toute sync, répéter effet.
- **Environnement :** Flutter mock, intégration PG en recette, Android réseau dégradé.
- **Niveau / état :** Unit+integr+appareil, proposé non exécuté
- **Décisions :** E03

### Q2E04 — V13/V17/V31 (media et pression)

- **Préconditions :** Deux Profiles, fichiers synthétiques petits/gros, cache et staging séparés, disque à 5% libre.
- **Étapes :** Charger aperçu puis file original, interrompre download, restart, remplir cache, rejouer ; vérifier intégrité et octets.
- **Résultat attendu :** Quota reconstructible respecté, cache partiel non présenté, originaux/drafts/outbox intacts ; refus manque espace utile.
- **Invariants métier :** Version owner et fichier exact, possession≠proof.
- **Sécurité :** Aucune fuite de chemin/contenu ou données Profile voisin.
- **Performance (objectif proposé) :** 128MiB/60 fichiers retenus et max item20MiB existants, mesurer temporaire et octets par demande ; PSS.
- **Comportement interdit :** Effacer privé pour quota, traiter média .part comme complet, télécharger original sans raison.
- **Environnement :** A0/A1 physique et file mock.
- **Niveau / état :** Unit+intégration+appareil, proposé non exécuté
- **Décisions :** E04

### Q2E05 — V06/V21/V22 (budget énergétique)

- **Préconditions :** Conversation synthétique, app foreground/background, 2 Profiles, doze/battery saver, réseau coupé/retour.
- **Étapes :** Acquérir/libérer stream inbox/point, mettre veille, fermer scope puis changer acteur ; observer sockets/timers/WorkManager ; simuler push absent et report OS.
- **Résultat attendu :** Aucun poll de contexte fermé; reprendre autorisé sans promesse horaire, signal non vérité.
- **Invariants métier :** Owner exact, task lifecycle lié scope et autorité.
- **Sécurité :** Pas de tâche Profile précédent, pas de donnée sensible lock screen.
- **Performance (objectif proposé) :** 0 poll de contexte fermé ; sur 30min veille, comparer mAh vs témoin; cible ≤2 points/h supplémentaires, P.
- **Comportement interdit :** Maintenir service pour retention, auto-confirm délai ou paiement.
- **Environnement :** Android A0/A1/A2 physique, outil OS; mock optional signal.
- **Niveau / état :** Intégration et vrai appareil, proposé non exécuté
- **Décisions :** E05

### Q2E06 — V12/V15/V19/V25 (charge et query growth)

- **Préconditions :** PG16 synthétique avec 1/20/100 éléments selon contrats, 2 rôles, fixtures isolées ; warm et cold séparés.
- **Étapes :** Capturer requêtes/rows/latence/payload, EXPLAIN lecture, 1/10/30 utilisateurs, refus/revocation; comparer Z12 invariants.
- **Résultat attendu :** Pas de croissance N+1 par ligne, réponse bornée et owner, aucun extra-family superflu quand budget plein.
- **Invariants métier :** Readiness/Access/Capacity owner, exact pagination; transaction correcte.
- **Sécurité :** No-store données sensibles, aucune prérelation non visible.
- **Performance (objectif proposé) :** Z12 1→20 accès <=+1 SQL; objectif p95≤500ms serveur chaud, P95/99 et octets, budgets II-04.
- **Comportement interdit :** Cache global d'autorité, retirer validations, EXPLAIN ANALYZE mutation réelle.
- **Environnement :** Django PG16/recette sans production; Playwright mesures client séparées.
- **Niveau / état :** Test ciblé+charge/SQL, proposé non exécuté
- **Décisions :** E06

### Q2E07 — V07/V08/V09/V31 (upgrade réel)

- **Préconditions :** Ancien APK validé et candidat, stockage chiffré de Profiles synthétiques, backup isolation ; outbox en attente et brouillons légitimes.
- **Étapes :** Installer ancien, préparer état, upgrade interrompu puis relancer ; tester clé/origine absente et replay, migration N-1/N ; lecture autorisée.
- **Résultat attendu :** Données intactes et migration vérifiée, refus sans effacement; aucun envoi avec mauvais Profile.
- **Invariants métier :** Origin binding, schema compatibility et décision owner.
- **Sécurité :** Aucune suppression ou mélange ; pas stocker secrets dans rapports.
- **Performance (objectif proposé) :** 100% drafts/outbox légitimes conservés, mesure timing pas seuil compensatoire.
- **Comportement interdit :** Réinitialiser base/Keystore, contourner binding, considérer build = migration.
- **Environnement :** Android physique, versions exactes, données synthétiques.
- **Niveau / état :** Intégration/appareil réel requis, proposé non exécuté
- **Décisions :** E07

### Q2E08 — V29/V30 (i18n et a11y approfondie)

- **Préconditions :** Parcours synthétique FR/EN, 360dp text x2, TalkBack, clavier Web, clair/sombre, CDF/USD et zone date limite.
- **Étapes :** Remplir formulaire, lire Now, Access et page paiement sans envoyer, changer locale et timezone, rotation et retour ; vérifier semantics, focus/contrast, date-only/deadline et montant.
- **Résultat attendu :** Libellés/focus cohérents sans overflow; format monnaie/date exact, aucune valeur owner modifiée; support de locale honnête.
- **Invariants métier :** Sémantique métier et valeur Decimal conservées.
- **Sécurité :** Confidentialité/confirmations non supprimées sous a11y.
- **Performance (objectif proposé) :** Aucune action essentielle inaccessible à x2; Web WCAG2.2 AA applicable, zone 48dp proposée mobile.
- **Comportement interdit :** Texte tronqué/icone ambiguë, modifier échéance owner par locale, déclarer EN/RTL sans preuve.
- **Environnement :** Android TalkBack A0/A1 et Web Playwright clavier, iOS reporté.
- **Niveau / état :** Widget+manuel réel/axe selon Web, proposé non exécuté
- **Décisions :** E08

### Q2E09 — V34 (gate industrialisation et compat)

- **Préconditions :** SHA candidat avec verrouillages versions, baseline et catalogue exact suites, données synthétiques.
- **Étapes :** Vérifier scopes code/docs, exécuter tests ciblés puis toutes lanes requises, comparer inventaire découvert/exécuté/skip, codegen format Golden si retrouvé, PG/Web/Flutter/Android ; enregistrer causes échecs.
- **Résultat attendu :** Evidence par SHA et périmètre, suite complète réellement verte ou blocker clair, tests non désactivés.
- **Invariants métier :** Invariant owners/architecture et rollback/compat.
- **Sécurité :** Pas de merge/deploy rouge, secrets et logs redacted.
- **Performance (objectif proposé) :** Mesurer temps CI et sélection exhaustive ; budget ne compense jamais test manquant.
- **Comportement interdit :** Skip/timeout camouflage, réécrire golden sans revue, utiliser tests anciens comme exact SHA.
- **Environnement :** CI/outils repo et appareil; distinct du chantier corrections actuel.
- **Niveau / état :** Gate release, proposé non exécuté
- **Décisions :** E09

### Q2E10 — Nouveau privacy observabilité; liens V08/V17/V21

- **Préconditions :** Transport fictif, CrashReporter no-op et activé, canaris synthétiques pour URL/query/tag/error/stack/path/payload; réseau désactivé.
- **Étapes :** Produire crash/échec sync, analyser événement exporté; désactiver service et simuler timeout; vérifier rotation/purge buffer et usage normal.
- **Résultat attendu :** Aucun canari dans export, allowlist uniquement, no-op fonctionnel, pas de retard imposé au travail utile.
- **Invariants métier :** L'observabilité ne décide aucune action ou autorisation.
- **Sécurité :** Zéro contenu, coordonnées, ID durable, token, path privé, URL query; pas de log sensible dans preuves.
- **Performance (objectif proposé) :** Mesurer overhead temps/octet, quota, pas de ping permanent.
- **Comportement interdit :** Sentry obligatoire, upload automatique privé, collecte de parcours.
- **Environnement :** Tests unit/integ transport mock, profile laboratoire, pas export externe.
- **Niveau / état :** Unit+intégration+privacy review, proposé non exécuté
- **Décisions :** E10
