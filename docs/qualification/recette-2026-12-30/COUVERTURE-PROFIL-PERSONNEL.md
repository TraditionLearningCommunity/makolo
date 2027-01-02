# Makolo — Couverture fonctionnelle du profil personnel : reste à qualifier

Date : 30 décembre 2026. Branche de la PR #522 : `fix/discover-a-continuation-context-20261014`.
Base de lecture statique : `c3618a4ca8f3113c306995526efcd4940498daf7`.
Statut : inventaire documentaire, aucune autorisation d'implémentation. Complément au registre des anomalies de la recette du 30 décembre et au [registre maître](../README.md), non remplacement des résultats antérieurs.

## 1. Périmètre et méthode

Acteur actif : Profile personnel. Inclure ses activités propres, ses engagements, ses relations et les responsabilités/mandats personnels sur une Activity ou Occurrence, même si cette dernière appartient à un tiers ou à un Space. Ne pas inclure les consoles métier d'un Space, les huit archétypes comme espaces de travail, ni Makolo Platform. Jour J et Makolo Live expressément reportés ; le contrôle d'accès/Scanner ordinaire reste dans le périmètre en tant que capacité métier autonome, sans réouvrir ces deux chantiers.

Sources : recette Samsung et quelques essais Web du concepteur ; registre v3 et échanges suivants ; blueprint, contrats personnels et sources Git ciblées. Aucune nouvelle exécution runtime dans cette passe. Les pièces jointes contractuelles originales non indexables ont été remplacées pour la lecture par les versions disponibles dans Git, sans attester leur identité intégrale.

États : O = observé partiellement en recette ; N = non testé ou preuve insuffisante ; E2 = présence statique vérifiée ; G = écart de raccordement suspecté ou précisément localisé ; D = besoin à confirmer par contrat/owner. Aucun N ne signifie absence. P1/P2 = priorité proposée de qualification, non ordre de développement. Nature : F fonctionnel, UX/UI, M Flutter/mobile, W Web, B backend, A API/projection, L local-first, S sécurité/autorité, I intelligence, D données. Les couches indiquées sont des cibles d'investigation, non des causes établies.

## 2. Invariants

- Profile = personne, jamais rôle global organisateur/consommateur. Un même Profile peut porter, bénéficier, contribuer, administrer et contrôler selon les relations et permissions effectives, simultanément si autorisé.
- Activity = noyau ; Occurrence = réalisation ; Journey = engagement. Une activité personnelle ne nécessite pas de Space artificiel.
- Une même fiche Activity/Occurrence rend les actions pertinentes selon capabilities serveur. Pas de double fiche organisateur/bénéficiaire, pas de menu global de pouvoirs fictifs. Des profondeurs spécialisées peuvent être ouvertes depuis cette fiche.
- Assignment = responsabilité ; Mandate/Permission = autorité. Ni appartenance, ni propriété logique seule, ni rôle affiché ne constituent une preuve de permission. Respecter contexte acteur actif et portée ; ne pas utiliser le contexte personnel pour contourner un mandat Space.
- Access = droit ; AccessCredential = représentation ; AccessUse = usage. Scanner ne délivre pas automatiquement un Access. Ne pas confondre paiement, capacité, placement et droit.
- Django décide ; API projette ; Flutter et Web présentent. Local-first silencieux, brouillons préservés, aucune mutation confirmée sans serveur, aucune divulgation après révocation.

## 3. Ce que la recette a déjà abordé

| Territoire | Couverture observée, non certification |
|---|---|
| Identité et navigation | Connexion, changement de compte, Moi, édition/présentation du profil, paramètres, passeports et export ; stabilité et isolation restent à éprouver. |
| Découvrir | Liste, carte, recherche, sauvegarde, détail, sélection et début de démarche ; véritables transactions et variations métier non couvertes. |
| Now / En cours | Consultation, continuité, calendrier ; hiérarchie, pertinence, recherche/filtres à revoir. |
| Démarches / Dossiers / Projets | Consultation, création et composition partiellement essayées ; invitation et rattachement observés ; cycle complet et droits non certifiés. |
| Ressources, accès, relations | Écrans documents/ressources, Mes accès, historique, suivis, profils, collectifs et veilles visités ; effets métier non exhaustifs. |
| Conversations | Points, questions, demandes, réponse, échanges multiples, média, vocal, PDF, réaction, mention, recherche, détails et invitation partiellement testés ; erreur Flutter à l'invitation. |
| Mark | Expression, suggestions et navigation locale observées ; passage vers le serveur propriétaire et accomplissement non démontrés dans le parcours signalé. |
| Connexions et abonnement | Catalogue et écrans consultés ; appels fournisseurs et paiement réel non testés. |

Les anomalies de ces écrans appartiennent au registre de révision ; ne pas les recopier comme des fonctionnalités absentes.

## 4. Constat statique prioritaire : Activity personnelle et autorité contextuelle

| Preuve au SHA de lecture | Conclusion limitée |
|---|---|
| [Blueprint, lignes 30, 68–84, 133, 158, 234, 307](../../architecture/makolo-domain-blueprint.md) | Profile peut opérer une Activity sans Space ; Mandat et propriété distincts. |
| [activities/services.py](../../../activities/services.py#L76-L114) | create_activity exige exactement un propriétaire Space ou Profile, vérifie propriétaire personnel et entitlement activities.create. Examiner tout le service et les tests avant raccordement. |
| [activities/views.py](../../../activities/views.py), [activities/urls.py](../../../activities/urls.py#L1-L10) | Formulaire Web authentifié, création DRAFT avec owner_profile=request.user sans Space ; retour participant-home. Entrée Web et suite du brouillon à tester. |
| [activities/api_urls.py](../../../activities/api_urls.py#L1-L10) | Cette URLconf n'expose que le détail ; ne prouve pas l'absence de toute mutation via d'autres API. |
| [router Flutter](../../../mobile/lib/app/router.dart#L654), [routes Moi](../../../mobile/lib/features/me/me_routes.dart) | Création Space identifiée, accès à Activity existante depuis Moi ; aucune entrée personnelle de création retrouvée dans les routes examinées. |
| [activities/api_views.py](../../../activities/api_views.py#L283-L474) | Détail Activity projette capabilities vide (ligne 372), Occurrence construit des capabilities limitées dans ce fichier ; vérifier autres projections propriétaires et composition avant conclure à un manque global. |
| [router Flutter](../../../mobile/lib/app/router.dart#L820-L889), [OccurrenceOwnerDepthScreen](../../../mobile/lib/features/occurrence/occurrence_owner_depth_screen.dart), [OccurrenceScannerScreen](../../../mobile/lib/features/occurrence/occurrence_scanner_screen.dart) | Routes personnelles de profondeur et Scanner existent ; autorité recontrôlée par serveur. Leur accessibilité depuis une fiche ordinaire n'est pas démontrée. |
| [OccurrenceExperienceContent](../../../mobile/lib/features/occurrence/occurrence_experience_content.dart#L196-L330) | Actions Scanner et responsabilités sont déjà représentées dans un composant ; vérifier réemploi hors surfaces reportées. Pas de second scanner. |

Références complémentaires : [contrat maître des surfaces personnelles](../../ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md), [Moi](../../ux/Makolo_UX_Moi_Identite_Capital_Personnel_Contrat_Consolide_2026-10-08.md), [expérience transverse](../../ux/Makolo_Contrat_Transversal_Mature_Experience_2026-10-06.md), [Mark décembre](../../ux/mark-action-flow-2026-12-10.md), [matrice du 28 décembre](../recette-2026-12-28/MATRICE-CONSOLIDEE.md). Les constats historiques R01–R14 doivent être requalifiés sur le HEAD, non traités comme verdicts actuels.

## 5. Matrice des parcours personnels restant à qualifier

| ID | Besoin / scénario d'acceptation | État | Nature / owners à examiner | Priorité |
|---|---|---|---|---|
| PP-01 | Créer en son nom une Activity, sans Space, retrouver son brouillon et reprendre après fermeture. Tester entitlement/refus. | E2 service/Web ; G mobile/API | F UX M W A B — activities, subscriptions, authorization | P1 |
| PP-02 | Retrouver ses activités portées et celles où une responsabilité est exercée ; distinguer engagements bénéficiaires. Chercher/filtrer sans liste de pouvoirs fictifs. | N/G | UX F A M W — activities, core, authorization | P1 |
| PP-03 | Modifier une Activity personnelle : titre, description, image, visibilité, lieu selon métier ; sauvegarde, publication, dépublication/archivage si autorisés. | N | F A B M W — activities, presentation, storage | P1 |
| PP-04 | Créer et modifier une Occurrence d'une Activity ; choisir calendrier, horaires, lieux et règles de réalisation ; tester annulation et continuité. | N | F A B M W — activities, geography | P1 |
| PP-05 | Ouvrir la même fiche Activity/Occurrence comme bénéficiaire, porteur, mandaté ou les deux ; commandes compatibles cumulées, données privées bornées. | G E2 projection partielle | UX A S M W — activities, authorization | P1 |
| PP-06 | Recevoir/accepter une responsabilité ou un mandat applicable ; retrouver l'Activity, exercer seulement les capacités accordées, retirer/révoquer et vérifier disparition des commandes. | N | F S A L — authorization, assignments, notifications | P1 |
| PP-07 | Gérer les participants/demandes d'une Activity si autorisé : consulter, inviter, décider, retirer selon politique. Aucune inscription/autorité implicite. | N | F A S — activities, journeys, access | P1 |
| PP-08 | Délivrer/refuser/révoquer un Access au bénéficiaire autorisé ; credential et historique cohérents, capacité et paiement non contournés. | N | F B A S M W — access, capacity | P1 |
| PP-09 | Scanner depuis fiche Occurrence ordinaire, avec mandat personnel approprié ; test valide, déjà utilisé, expiré, révoqué, hors portée ; aucun QR sensible dans Git/log. | E2 routes ; G entrée non prouvée | UX F M W A S — scanner, access, authorization | P1 |
| PP-10 | Configurer ou consulter capacité, placement et disponibilité si mandat ; conflit concurrent et refus ; aucun dépassement. | N | F B A S — capacity, operations | P1 |
| PP-11 | Préparer offre, prix, conditions et modes de participation d'une Activity personnelle lorsque le métier le prévoit ; ne pas imposer un formulaire Event. | N/D | F A B — activities, commerce, services, obtention, transport | P1 |
| PP-12 | Acheter/réserver/s'inscrire/demander réellement depuis Découvrir selon une offre, gratuite puis payante en sandbox ; choisir occurrence et quantité si applicables. | O entrée seulement | F UX A B — commerce, journeys, capacity, services, transport | P1 |
| PP-13 | Paiement : obligation, montant/devise, confirmation, refus, interruption, reprise ; annulation/remboursement si prévu ; distinguer accès et paiement. | N | F S A B L — payments, commerce, access | P1 |
| PP-14 | Parcours de prestation : demande, réponse, conditions, acceptation, réalisation et résultat ; côté prestataire personnel et bénéficiaire si contracté. | N | F A B — services, journeys, commerce | P1 |
| PP-15 | Obtenir un bien/service ou organiser un déplacement : tester parcours représentatifs hors Event sans démarche générique artificielle. | N | F A B — obtention, transport, journeys | P1 |
| PP-16 | Préparer une démarche avec exigences, formulaire, document/proof, décision owner, remplacement et rejet ; Readiness seulement dérivée. | O consultation ; N cycle | F A B S — preparation, questionnaires, readiness, journeys | P1 |
| PP-17 | Réutiliser un document existant dans une démarche, joindre une nouvelle version, partager/revoquer et reprendre ; possession ne satisfait pas automatiquement un Requirement. | O consultation ; N cycle | F L S — personal_assets, sharing, journeys | P1 |
| PP-18 | Mes accès : recevoir, présenter, utiliser, consulter historique, transférer si autorisé, expiré/révoqué ; vérifier autre compte et mode avion selon politique. | O lecture ; N mutations | F S L — access | P1 |
| PP-19 | Démarche personnelle : création contextuelle, soumission, réponse, attente, décision, résultat, retrait, historique et reprise. | O partiel | F A B L — journeys | P1 |
| PP-20 | Dossier/Projet : créer, lier/délier, inviter, accepter/refuser, modifier, terminer/archiver selon droits ; états compatibles et accès non transféré par composition. | O partiel | F S A — objectives, goals, journeys | P1 |
| PP-21 | Calendrier personnel : échéances réelles, rendez-vous, chevauchements, passé/futur, fuseaux, navigation vers owner, absence de date. | O affichage | UX A D — core, spatiotemporal | P2 |
| PP-22 | Now : admission et hiérarchie d'attention ; En cours : engagements ; recherche contextuelle et filtres, aucune urgence inventée. | O affichage ; G recherche | UX A I — core, intelligence | P1 |
| PP-23 | Mark : navigation locale vers collection/détail/action ; réception serveur distincte, résolution, clarification, confirmation, action owner et retour. Tester pluriel, pièces seules, plusieurs tours. | O navigation locale ; N chaîne complète | F A B I L — core, sharing, orchestration | P1 |
| PP-24 | Mark : brouillons multiples, voix, transcription, pièces, interruption, redémarrage, reprise ; aucun appel fournisseur réel sans cadre autorisé. | O partiel | L M W B — Mark, sharing | P1 |
| PP-25 | Conversations : démarrer une conversation, retrouver échange libre, mentions, invitation acceptée par destinataire, réception multi-appareil, confidentialité et révocation. | O partiel | F UX S L — conversations | P1 |
| PP-26 | Notifications : recevoir puis ouvrir la bonne destination, lu/non lu, préférences, changement de compte ; notification n'est pas preuve métier. | O préférences ; N cycle | F L S — notifications, domain_events | P1 |
| PP-27 | Recherche transverse : retrouver personne, activité, démarche, document autorisé, etc. ; résultats locaux puis corpus serveur, absence et périmètre explicites si nécessaires. | O partiel | UX A S L — core, discovery | P1 |
| PP-28 | Veille : créer/modifier/arrêter, exécuter, consulter résultat utile et reprendre une opportunité ; intérêt et abonnement distincts. | O création ; N résultat | F A I — discovery, automation | P1 |
| PP-29 | Relations : suivre/ne plus suivre, invitation/acceptation, groupe si autorisé, blocage/confidentialité si prévu ; distinguer lien et droit. | O lecture ; N cycle | F S — accounts, social, groups | P2 |
| PP-30 | Moi : enrichir identité, intérêts, ouvert à, préférences, visibilité ; vérifier profil public et privé depuis un autre compte. | O partiel | UX S A — accounts, sharing | P1 |
| PP-31 | Passeport : composer variantes, partager, vérifier, version et révocation selon contrat ; contrôle du destinataire et exposition des champs privés. | O export/lecture ; N sécurité complète | F S — sharing, presentations, trust | P1 |
| PP-32 | Ressources/Trust : ajout, version, preuve/attestation, vérification et révocation ; distinguer document, Proof et Credential Trust. | O lecture ; N cycle | F S — personal_assets, trust | P1 |
| PP-33 | Mes appuis : reconnaissance, avantages, fidélité, financement/contribution lorsque applicables au Profile ; consulter solde réel et exercer une opération admise. | N ; R03/R12 historiques | F A B — recognition, loyalty, funding | P2 |
| PP-34 | Abonnement personnel : comparer, souscrire/changer/annuler selon offre, sandbox paiement, entitlement réel. | O écran ; N cycle | F B A — subscriptions, payments | P1 |
| PP-35 | Connexions personnelles : catalogue, connexion autorisée, usage effectif, coût/consentement, révocation et secret ; qualification fournisseur séparée. | O catalogue ; N usage | F S A — interoperability, intelligence | P2 |
| PP-36 | Compte : inscription, Google, récupération, sessions/appareils, suppression et fusion si contractée ; distinguer changement d'acteur et compte. | O connexion/changement ; N autres | F S L — accounts, authorization | P1 |
| PP-37 | Partage externe et entrant : lien public, PDF, média, ouverture depuis autre app, Mark ou owner, authentification puis reprise ; aucun transfert implicite. | O partage sortant ; N cycle entrant | F S L — sharing, core | P1 |
| PP-38 | Historique : retrouver réalisations, décisions, accès et contributions, filtrer et rouvrir seulement ce qui est encore autorisé. | O lecture ; N exhaustivité | UX A S — core, owners | P2 |
| PP-39 | Local-first transversal : froid/chaud, données présentes/absentes, réseau coupé/rétabli, doublons, refus, changement Profile, brouillons et médias durables. | N recette systématique | L S M W A — sync, repositories, owners | P1 |
| PP-40 | Web desktop/mobile : reproduire les parcours retenus et distinguer différence légitime de plateforme, défaut de raccordement et défaut commun serveur. | N couverture complète | W UX A — owners | P1 |

## 6. Comptes et scénarios de recette à préparer (sans créer ici)

1. Profile sans activité ni mandat : création personnelle et parcours bénéficiaire.
2. Profile propriétaire personnel : brouillon, publication, occurrence, gestion autorisée, délégation.
3. Profile non propriétaire avec mandat Activity/Occurrence personnel limité : retrouver fiche, accéder seulement aux commandes accordées, Scanner/Access selon mandat.
4. Profile simultanément bénéficiaire et mandaté : mêmes fiche et identité, capacités cumulées sans fuite.
5. Profile participant sans mandat, puis mandat révoqué : refus et réconciliation, aucune action résiduelle.
6. Deux Profiles distincts pour invitations, réception, documents et isolation ; transactions gratuites et sandbox uniquement pour paiement.

Ne pas inventer de comptes disponibles ou de permissions. Relever build, SHA, backend, rôle/mandat, Activity/Occurrence, scénario, résultat, preuve anonymisée. Ne pas publier QR, tokens, documents personnels ni données de paiement.

## 7. Décision et limites

Ce registre contient 40 entrées de couverture, pas 40 bugs. Les principales investigations sont le portage d'Activity personnelle (PP-01–04), la découverte des responsabilités et commandes contextuelles (PP-05–10), l'accomplissement réel des engagements (PP-11–20), la continuité Mark (PP-23–24). Les autres entrées complètent la recette, sans présumer un manque de code.

Avant toute correction, recouper AGENTS, contrats, owners, routes, projections, tests et travaux parallèles de #522. Les chemins et lignes cités sont ceux du SHA de lecture. Aucun test nouveau exécuté, aucune modification applicative, aucun déploiement ni fusion. Exclusion maintenue de Jour J, Makolo Live, administration Space et Makolo Platform.

## Précision de la direction du 30 décembre 2026, 21 h 11 CAT — une expérience contextualisée

Le périmètre personnel de cette recette est une priorité de qualification, pas une séparation du produit. Now, Découvrir, Démarches, Projets, Dossiers et Conversations sont des capacités communes : mêmes surfaces et composants pertinents, même modèle d'interaction, sources propriétaires et contexte actif explicite. Les intitulés Mes/Nos et les actions autorisées peuvent varier ; le changement de contexte ne doit ni transférer les données ni créer un droit. Une profondeur spécialisée reste légitime si elle correspond à un travail distinct (par exemple contrôler les accès, traiter une demande reçue), jamais au seul type Profile/Space.

Constats statiques à `084a51f3558a192735723be19a7efe94b0f8a482` : `mobile/lib/features/discovery/discovery_routes.dart` traite déjà le contexte Space ; `mobile/lib/features/continuity/conversation_screens.dart` possède `ConversationListScreen` avec `spaceId` facultatif ; `mobile/lib/features/now/now_routes.dart` instancie `NowScreen` pour la session ; `mobile/lib/features/journey/space_beneficiary_journeys_screen.dart` a une profondeur dédiée à examiner par comparaison avec la présentation personnelle avant toute généralisation. Ce relevé n'atteste pas l'équivalence complète ni l'absence de duplication. Vérifier la continuité par changement Profile/Space, réinitialisation de la portée et revalidation des actions, cohérence des destinations, préservation du vocabulaire et des repères, et non-régression des consommateurs communs. Réutiliser les kernels et écrans existants ; pas de refonte générale, ni de seconde application, ni de droit calculé dans Flutter. Appliquer cette règle aux tranches PP en cours et à la future harmonisation M31–M34.

## Qualification de convergence du 31 décembre 2026

Candidat exact `97e5f04d4448810aee46d4c6f168df88ed2b8a31`, SQLite **16/16**, PostgreSQL 16.2 **16/16**, dérive des migrations absente. Archive Git et bases synthétiques isolées (schéma courant et seeds canoniques Accounts/Activity/Journey/Subscription) : modules activities.test_personal_activity, activities.test_personal_occurrence, journeys.test_personal_received_requests, access.test_personal_managed_accesses, accounts.test_account_merge_open_to_choices. Le contrôle additif 0019 est décrit dans la preuve Q07 ; une qualification de la chaîne historique complète reste nécessaire. Pas de campagne générale ni recette Samsung dans cette passe.

| Références | État limité à la tranche effectivement qualifiée |
|---|---|
| PP01–03 | Création/édition/reprise de brouillon et inventaire owner Web/API + Flutter ; pas de publication générale ni reprise de brouillon non soumis après arrêt forcé. |
| PP04–05 | Dates génériques personnelles en brouillon, replanification/annulation, continuités Journal/Live selon conditions ; verticales et opérations physiques non attestées. |
| PP06/09 | Dates à contrôler, mandat Scanner réellement effectif, révocation et handoff Flutter ; aucun QR ni AccessUse physique exécuté. |
| PP07 | Demandes reçues Web/API, lecture et décision distinctes ; Flutter et adaptation de shell commun en cours, pas de futur droit/paiement confirmé par la décision. |
| PP08 | Liste opérateur d'accès persistés, lecture uniquement, sans credential ni écriture ; délivrance/gestion complète restent ouvertes. |
| PP10 | Quatre tests ciblés existants SQLite ; capacité et placement distincts, qualification physique/concurrence encore à compléter. |
| PP36/Q07 | Préparation versionnée et revue privée OpenTo ; exécution finale de fusion, validations et autres familles toujours ouvertes. |
| A01 | Route stable en cas de reconstruction, profils isolés dans les tests Flutter précédents ; appareil à qualifier. |

Ce tableau ne ferme aucune des autres références PP. Les surfaces communes restent contextualisées ; les profondeurs opérateur portent un travail différent et ne créent pas une application distincte. Pas de fusion main, déploiement ni modification de données réelles.
