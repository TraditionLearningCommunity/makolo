# Matrice d'exécution fonctionnelle — reprise consolidée des R01–R14
Référentiel historique : [MATRICE-CONSOLIDEE](../../qualification/recette-2026-12-28/MATRICE-CONSOLIDEE.md), commit ad19cfb84b37e9c06347debcff701cabf4d5a98a. Cette matrice complète les rapports du dossier, ne remplace aucun constat ni annexe. Les lots ne sont pas clos par simple présence d'une entrée. La colonne reste distingue les travaux de produit des validations ; l'intelligence avancée est volontairement reportée.

| ID | Lot / contrat et propriétaire | Django / raccordement | Web | Flutter | Preuve exécutée / état | Restes fonctionnels ou validation |
|---|---|---|---|---|---|---|
| R01 | Q02/Q03, Mark/Sharing/owners | Réception atomique multi-entrée, inspection déterministe, confirmation et reprise idempotente, Journey personnel ; conservation collective explicite via Space Assets | Mark sans « Mes réceptions », réception, inspection, confirmation ; lien document | Écrans et API personnels / Space | Q03-MARK.md, Q03-MARK-SPACE-DOCUMENT.md ; six contrôles DRF + Chromium 390 (lot Space), widget ciblé | Autres destinations collectives propriétaire (Dossier, Journey bénéficiaire, ressources) à rattacher selon contrats ; validation intégrée et appareil |
| R02 | Q03, multimodalité | Audio reçu/conservé ; transcription facultative existante, pas de LLM requis | Voix et pièces conservables sans résultat inventé | Capture voix/partage et reprise | Q03-MARK.md ; réception sans fournisseur qualifiée | Tests appareil et accès aux fichiers ; transcription/vision intelligente reportées, pas bloquantes |
| R03 | Q02/Q05 Recognition/Loyalty | Droits locaux, confirmation et appuis projections | Hubs, fidélité et reconnaissance | Routes / projections, gestes à qualifier | Q05-ESPACES-ECONOMIE.md | Recette gestes complets reconnaissance, fidélité, mandat et transversalité |
| R04 | Q05 Partners / relations | Scopes, liens owner-backed et contrôles | Handoff Space explicite des Relations | Projections et accès en contexte | Q05-SUIVI-WS4-R04.md ; tests ciblés 48/48 (WS4+Partners) | Gérer les partenariats selon responsabilité, actions économiques et parcours mobile réel |
| R05 | Q05 Piloter/CRM/Analytics | Analyses déterministes, données Activity/Journey, scope | Projections non-Event et finance distinctes | Pilot et projections disponibles | Q05-VALIDATION-COMPLEMENTAIRE.md | Actions CRM/campagnes, contrôle de la continuité à travers domaines, appareil |
| R06 | Q05 Plateforme | Permissions Platform distinctes des mandats d'espace | Staff/ordinary contrôlés, pas de fausse surface | Pas de duplication arbitraire | Q05-SUIVI-WS4-R04.md et rapport Q08 | Qualification par responsabilité et besoins réels, configuration extérieure si pertinente |
| R07 | Q03/Q05 Documents/Space Assets | Versions, octets, permission, rattachement Mark confidentiel | Fiche propriétaire, consultation et navigation | Document propriétaire ; partage/reprise | Q03-MARK-SPACE-DOCUMENT.md, Q04-REQUALIFICATION.md | Réutilisation contrôlée inter-domaines, partage/révocation Flutter réel |
| R08 | Q05 archétypes et Commerce | Création contextuelle Activity Commerce et mandat Activity explicite pour Offer | N1 Commerce → brouillon → équipe → création Offer | Creation et retour exact, pas de mandat inventé | Q05-COMMERCE-PREPARATION.md, suite 103/103 ciblée SQLite | Publication et capacité économique complète, tous gestes des 8 archétypes sur appareil, affectation mobile |
| R09 | Q01/Q06 Jour J/Live/Scanner/Access | Opt-in, sécurité, expirations/révocation, contrôle avant actes | Perspectives et situations non publiées | Local-first, annulation, réconciliation, QR / scope | Q06-LIVE-CONTINUITY.md, Q06-CONTINUITE.md ; 91/91 SQLite et PG (précédent palier), suite mobile suivante | Android/terrain, continuité d'actions et intégrations opérationnelles externes |
| R10 | Q06 connections/interoperability | Registries propriétaires, scope et retours | WS4 scope, aucun accès fantôme | Local cache/relations et droits | Q05-SUIVI-WS4-R04.md ; 16/16 WS4 | Exécution C8 et connexions autorisées, fournisseur/configuration réelle à qualifier ; pas de service ajouté |
| R11 | Q04 Discovery/Preparation/Readiness/Requirements/Journey | ORM, recherche, filtres, conditions, service, questionnaire, ressources owner | Lecture conforme CSP, action suite réelle | Découverte/détails et continuité propriétaire | Q04-REQUALIFICATION.md ; 96/96 ciblés + 2 parcours Chromium | Couverture transverse de toutes catégories d'opportunité, actions et validation Flutter ; Mayele/Molongo/Observateur reportés |
| R12 | Q05/Q08 Funding, payments, subscription | Contrôles de mandat, projection owner, checkout gratuit atomique | Financement et souscriptions ; preview/retour | Surfaces liées aux owners | Q01-Q02-REPRODUCTION.md et Q05-VALIDATION-COMPLEMENTAIRE.md | Paiements/configuration en environnement autorisé, financement de couverture, tests appareil et parcours de publication |
| R13 | Q07 identité/owners | 316 FK classées, 97 champs JSON orientés conservatoirement, préflight v3 diagnostic 4 relations personnelles à clés exactes | Consentement et préparation, pas d'exécution | Préparation et session, pas d'exécution | Q07/INDIRECT-REVIEW.md, Q07/PERSONAL-COLLISION-REVIEW.md | Décisions propriétaires précises, conflits, accès/droits/finance/consentement, plan final et exécuteur transactionnel ; aucun compte réel à fusionner |
| R14 | Q01/Q08 intégration | Correctifs syntaxe/PG/checkout/sécurité, migration vérifiée selon lots | Chromium sur parcours réels local et responsive | Format canonique ; SDK disponible / génération Dart | ETAT-CONSOLIDE.md, RAPPORT-REEXAMEN-Q08.md | Suite intégrée complète, Flutter/Android, CI autorisation Actions, sécurité dépendances sans neutralisation |
| OFR-01 | Q02 Checkout | Retour confirmé par propriétaire et concurrence PostgreSQL | État réel des commandes gratuites | Réponse propriétaire | Q01-Q02-RESULTATS.md ; deux requêtes concurrentes 201/200 même commande | Recette autres modes de paiement autorisés |
| COL-01 | Q02 Mandats | Rôle principal déterministe et droits cumulés | Projection responsabilité | Consommation owner | Q01-Q02-RESULTATS.md | Recette changements de responsabilités personnels/collectifs sur appareils |
| ACC | Q06/Q08 identité | Tests isolation/session, réconciliation et consentement | Login/next, refus contrôlés | Local-first et séparation Profile | Q06-CONTINUITE.md, Q07 | Recovery/mails en environnement isolé, changements de compte et de contexte réel |

Pour les preuves précises et commits, chaque rapport par lot conserve le contexte, les assertions et limites. Cette matrice reste une carte de reprise, et non un statut de certification globale. Les annexes historiques détaillées restent obligatoires pour la clôture.

## Actualisation paliers 05–06 (sans effacer les acquis)

| ID historique | Preuve récente | Reste révisé |
|---|---|---|
| R01 | Q03-MARK-OWNER-REFERENCES.md; Q03-MARK-SPACE-BENEFICIARY-FILE.md | Rattachement collective Journey Service confirmé, autres destinations selon contrat, fiche Web bénéficiaire et concurrence dédiée restantes |
| R03 | Q05-FIDELITE-CREATION.md | Création programme Fidélité Web et Flutter raccordée ; reconnaissance et autres gestes fidélité à qualifier |
| R04 | Q05-PARTENAIRE-CREATION-NATIVE.md | Création partenaire raccordée ; autres gestes économiques et qualification sur appareil |
| R07 | Q03-MARK-SPACE-DOCUMENT.md; Q03-MARK-SPACE-BENEFICIARY-FILE.md | Rattachements owner documents/Artifact confirmés ; partage/révocation et appareil |
| R09 | Q06-SUIVI-FILE-OPERATIONNELLE.md | Gérer et terminer file opérationnelle, quitter propre entrée ; appareil, intégrations et concurrence dédiée |
| R11 | Q04-CONDITION-CONTINUITY.md; Q04-OBTENTION-PREPARATION.md | Service + Obtention continuations exactes, conditions et ressources ; autres catégories et mobile appareil |
| R13 | Q07/PARTIAL-OWNER-PLAN.md | Plan partiel non mutant ; politiques propriétaires, conflits, plan final/exécuteur indispensables |
| R14 | Q08-RATTRAPAGE-MESSAGE.md; Q08-POSTGRES-OBJECTIFS-PALIER06.md | 86/86 PG et 44/44 Flutter intégrés, analyse 0; CI complète, autres cas, Android, qualification sécurité restante |

## Actualisation palier 07

| ID | Preuves | Reste |
|---|---|---|
| R03 | Q05-ADHESION-FIDELITE-PAYANTE.md; Q08-POSTGRES-FIDELITE.md | Adhésion payante, activation Finance et points qualifiés PG; autres reconnaissance/fidélité et Android |
| R11 | Q04-FUNDING-PREPARATION.md | Service, Obtention et Funding jusque obligation pending; autres catégories et validation appareil |
| R12 | Q04-FUNDING-PREPARATION.md; Q05-ADHESION-FIDELITE-PAYANTE.md | Raccordement Funding non-Journey et activation manuelle de la fidélité vérifiés ; paiements réels/externes non effectués |
| R14 | Q08-PASSEPORT-RECUPERATION.md; Q08-POSTGRES-FIDELITE.md | 49/49 Flutter, 31/31 Fidélité PG et 18/18 Funding/Payment PG; CI, Android et intégration générale restantes |

## Actualisation palier 08

| ID | Preuves | Reste |
|---|---|---|
| R05 | Q05-CONTACT-CRM-ETIQUETTES.md | Contact et étiquetage exacts Web/Flutter ; autres gestes CRM, campagnes, qualification appareil |
| R11 | Q04-EVENT-WAITLIST.md | Événement, séance et inscription directe à liste d'attente ; acceptations/révocations/expiration et validation appareil |
| R14 | ETAT-CONSOLIDE.md, preuves/palier-08/ | Intégrité CRM et Event PG, 24 Flutter ciblés, qualification intégrée et Android restantes |

## Actualisation palier 09

| ID | Preuves | Reste |
|---|---|---|
| R01 | Q03-MARK-SPACE-BENEFICIARY-WEB.md | Retour Web et Flutter vers prise en charge collective ; autres destinations selon owner, qualification appareil |
| R03 | Q05-RECONNAISSANCE-BENEFICIAIRE.md | Offre Recognition Profile exacte avec concurrence, consentement, restitution ; autres effets owner/Space bénéficiaire et appareil |
| R09 | Q06-WAITLIST-DECISION.md | Acceptation/refus/expiration et commande Now exacte, règles owner avant paiement ; appareils et services externes |
| R11 | Q08-DECOUVRIR-QUALIFICATION-BORNEE.md; Q06-WAITLIST-DECISION.md | 69 tests Discovery intégrés ; geste waitlist confirmé, appareil et carte native |
| R14 | ETAT-CONSOLIDE.md; preuves/palier-09/ | 31 tests PG waitlist, 5 nouvelles courses Recognition, 76 Flutter intégrés ; build Android bloqué par SDK, CI générale à requalifier |

## Actualisation palier 10

| ID | Preuves | Reste |
|---|---|---|
| R07 | Q05-R07-VERSION-DOCUMENTAIRE.md | Version immuable choisie, partage/révocation exacts, reuse Journey ; recette appareil |
| R09 | Q08-EN-COURS-MOI-QUALIFICATION-BORNEE.md | Continuité de lecture Profile, En cours et Moi vérifiés sur widget ; stockage média appareil et Android |
| R14 | Q08-W1-NOW-MEDIA.md; preuves/palier-10/ | 30/30 PG Docs/W1 et 84/84 Flutter ; CI générale et Android |
| R11 / R14 | Q08-EN-COURS-WEB.md | Sauvegarde/retrait owner, partage public sans résumé privé, variante unique 390/768/1440 ; CI et appareil |

## Actualisation palier 11

| ID | Preuves | Reste |
|---|---|---|
| R08 | Q05-TRANSPORT-CAPACITE-AFFECTATION.md | Capacité vendable Transport et affectation concurrente owner ; qualification appareil |
| R13 / R14 | Q06-Q08-MOB18-LIAISON-ORIGINE.md | Installation liée au backend, droits et outbox non déplacés ; nécessaire recette upgrade legacy Android, Q07 fusion distincte |
| R14 | preuves/palier-11/ | 41 PG, 36 Flutter ; APK CI p09 construit, CI exacte finale et audit fournisseur à requalifier |

## Actualisation palier 12

| ID | Preuves | Reste |
|---|---|---|
| R06/R10 | Q06-R06-R10-PLATFORM-INTEROP.md | 26/26, Platform Web/API et connexions déterministes ; fournisseurs et appareil |
| R11 | Q04-QUALIFICATION-FINALE-CIBLEE.md | 142/142, chaîne déterministe ; catalogue assistance natif limité, appareil |
| R13 | Q07/ARBITRAGE-FINAL.md | 9/9, préparation et blocage conservatoire ; six familles d'arbitrages propriétaires avant exécuteur |
| R03–R08/R12 | Q05-QUALIFICATION-ECONOMIQUE-FINALE.md | Promotion Activity préservée, tests Finance/Automation/Subscriptions ciblés, autres gestes spécialisés/appareils/fournisseurs restent limités |
| R09/R10/R14 | Q06-Q08-CONTINUITE-HISTORY-SYNC.md | 65/65 Flutter, GET transport lié Profile, 403/404 et anti-résurrection ; appareil et toutes combinaisons non certifiées |

| R03/R09/R11/R14 | [Q08-CI-REQUALIFICATION-29](Q08-CI-REQUALIFICATION-29.md) | 14 SQLite + 1 conditionnel, 36 interactions satisfaites par 32+4, 4 tests ciblés recouvrants ; calendrier/continuité N2 et lanceur conversations corrigés ; CI générale et Android restent |

| R09/R11/R14 | [P14 : continuité et autorisations](Q08-SECURITE-CONTINUITE-PALIER14.md) | 43 méthodes ciblées vérifiées, 40 méthodes de régression via reprises de fixtures/contrat, 9 Playwright + 3 réexécutions, non intégral ; audit fournisseur et appareils restent |

| R03/R09/R10/R14 | [P15 : autorité et contexte](Q08-AUTORITE-CONTEXTE-PALIER15.md) | 84 succès ciblés ; rendu Jour J, lecture Journey Space, contexte Dossier/Projet, fixtures séparées ; PG et CI globale restent |

| R09/R10/R14, Q05 | [P16 : Jour J et Subscriptions](Q08-JOUR-J-SUBSCRIPTIONS-PALIER16.md) | 11 scénarios Chromium satisfaits via reprises, 10/10 Django puis 1/1 ; gates, placement et fin corrigés ; PG/full CI/appareil restent |

| R01/R02/R11/R14 | [P17 : Mark, ACK et Forms](Q08-MARK-ACK-FORMS-PALIER17.md) | 5 échecs reproduits, 9 scénarios Chromium vérifiés via 8+1, 5 contrôles Node du registre exact ; pas de changement métier, CI globale distincte |

| R14, transversal Objectives/Trust | [P18 : Dossier, Projet, Trust](Q08-DOSSIER-OBJECTIVES-TRUST-PALIER18.md) | 4 échecs P16 reproduits ; 6 Chromium distincts par 3+1+2. Clic avant JS et axe nested-interactive réellement corrigés, confidentialité vérifiée ; CI globale et appareil restent |

| R03/R11/R14 | [P19 : Space Now et Nous](Q08-WS2-WS4-REQUALIFICATION-PALIER19.md) | 4 échecs E2E et 1 Django reproduits ; 4 Chromium et 26 Django réussis après réalignement des tests aux contrats, aucun changement runtime ; CI/appareil non attestés |

| R14, transversal navigation | [P20 : clavier et shell](Q08-CLAVIER-NAVIGATION-PALIER20.md) | 2 échecs P16 reproduits, puis deux défauts runtime clavier corrigés ; 4/4 Chromium final, CSP intacte, mobile testé ; CI globale/appareil restent |

| R01/R02/R11/R14 | [P21 : Mark, Découvrir, Services](Q08-MARK-DISCOVER-SERVICES-PALIER21.md) | 3 échecs P16 reproduits ; 4 Chromium et 6 Django ; obstacle actif restitué, aucune satisfaction implicite du Requirement ; Mark/Discover déterministes |

| R03/R09/R10/R14 | [P22 : rôles cumulés, mobile, Jour J](Q08-RESPONSABILITES-MOBILE-PALIER22.md) | 3/3 Chromium, 4/4 Django ; projection rôles actifs cumulés corrigée, Historique/QR mobile et fixture L7. P16 global 28 échecs/3 erreurs ; CI intégrale non verte |

| R11/R14 et transversal Moi/En cours/Historique | [P23 : projections personnelles et recherche](Q08-PROJECTIONS-PERSONNELLES-PALIER23.md) | 8/8 Django après reproduction P16 ; deux corrections runtime, six tests ramenés aux vrais contrats et refus vérifiés ; CI/appareil non attestés |

| R11/R14, confidentialité et enregistrements | [P24 : visibilité et retrait](Q08-ENREGISTREMENTS-CONFIDENTIALITE-PALIER24.md) | 2 défauts reproduits, 30/30 Django ; trois tests Flutter préparés non exécutés ; pas de nouveau droit, réconciliation offline et qualification Flutter restantes |

| R14, transversal Discussions et continuité Web | [P25 : Discussions et menu](Q08-CONTINUITE-DISCUSSIONS-MENU-PALIER25.md) | 2 défauts runtime reproduits (polling et readiness), 6 scénarios Chromium distincts et 3 Django ; 401 CI non reproduit, qualification globale restante |

| R11/R09/R10/R14 | [P26 : Découvrir, Live, Documents](Q08-REQUALIFICATION-DECOUVRIR-LIVE-DOCUMENTS-PALIER26.md) | 7 échecs reproduits ; 26/28 puis 2/2 Django, 28 méthodes distinctes, tests seulement, sans nouveau mécanisme métier |

| R01/R02/R14 | [P27 : contrats Mark déterministes](Q08-MARK-DETERMINISTE-CONTRATS-PALIER27.md) | 6 échecs reproduits, 4/6 puis 2/2 Django ; tests seulement, refus et non-mutation préservés, aucune IA |

| Q01/Q08, intégrité des migrations | [P28 : fixture Exchange](Q08-FIXTURE-MIGRATION-EXCHANGE-PALIER28.md) | collision UNIQUE reproduite au setup après TransactionTestCase, probe corrigé 2/2 ; seule fixture changée, migration complète en cours |

| R09/R10/R14 | [P29 : horaire Live](Q08-LIVE-HORAIRE-LOCAL-PALIER29.md) | ISO brut reproduit ; affichage local et attribut machine, 6/6 Django ; état prévu/observé inchangé |

| Q01/Q08 | Complément P28 : [migration historique](Q08-FIXTURE-MIGRATION-EXCHANGE-PALIER28.md) | Exchange PASS réel ; paire corrigée 1 succès et 1 erreur Commerce indépendante, pas de qualification générale |

| R11/R14 | [P30 : visualisation Découvrir](Q08-DECOUVRIR-QUALIFICATION-VISUELLE-PALIER30.md) | Dates locales et champ recherche corrigés ; 17/17 Django, 2/2 Chromium desktop/mobile, captures avant/après et géométrie ; baseline CI conservée |

| Q01/Q08, migration financière | [P31 : Commerce](Q08-MIGRATION-FINANCIERE-COMMERCE-PALIER31.md) | 83→4 migrations ciblées, 0 Authorization ; 1/1 test réel, assertions intactes et catalogue conservé ; downgrade général non certifié |

| R14 / Q08, continuité Discussions | [P32 : brouillon HTMX](Q08-DISCUSSIONS-BROUILLON-PALIER32.md) | Course du compositeur avant Point reproduite 1/1 ; 6/6 Chromium, brouillon Profile/Point et swap vérifiés ; CI globale restante |


| R11/R14 | [P33 : référence graphique Découvrir](Q08-DECOUVRIR-SNAPSHOT-PALIER33.md) | C72249b E2E 176 PASS, 1 échec capture, 2 skips ; correction P32 brouillon passée. Capture exacte runner qualifiée visuellement, baseline unique ajustée au contrat N1, 6 lanes PG passées ; CI stricte suivante restante |


| R01/R02/R11/R14 / Q08 | [P34 : Mobile Conversations et preuves de portée](Q08-MOBILE-CONVERSATIONS-PALIER34.md) | C1 faux vide après acquisition échouée et recadrage stream/owner ; migration et Discovery fixtures; 7/7 format Dart, DDL SQLite indépendant, Flutter runtime non exécuté. Registre 25 échecs CI, correction partielle, autres parcours en qualification. IA hors périmètre. |


| R03/R11/R14 / Q08 | [P35 : Nous, Paramètres, Notifications](Q08-NOUS-PARAMETRES-NOTIFICATIONS-PALIER35.md) | Handoff confidentialité, PATCH scope Profile, erreurs de mutation conservées, restauration préférence et révocation Nous ; 8/8 format Dart, tests préparés non exécutés. Aucun changement IA. |


| R11/R14 / Q08 | [P36 : proximité et composition spatiale](Q08-DECOUVRIR-PROXIMITE-PALIER36.md) | P33 CI 176 PASS/2 skips, 1 échec ancien libellé. Contrat état owner vérifié, vrai défaut CSS grille large corrigé, Chromium desktop/mobile et build PASS; comparateurs pixel locaux stricts non verts, aucune baseline modifiée. |

| Q01/Q08 | [P37 : diagnostics CI et fixtures mobiles](Q08-CI-DIAGNOSTICS-PALIER37.md) | Audits indépendants malgré vulnérabilité Pillow non corrigée ; lifecycle Drift ajusté dans quatre fichiers, format 4/4 ; qualification Flutter restante, aucune exemption sécurité. |

| Q01/Q08 | [P38 : PostgreSQL identity](Q08-CI-POSTGRESQL-PALIER38.md) | 247 tests collectés dans un ordre strictement identique, création de base une fois au lieu de deux ; cinq autres lanes inchangées ; exécution intégrée restante. |

| R11/R14/Q08 | [P39 : E2E proximité et cible tactile](Q08-CI-E2E-PALIER39.md) | P36 175 PASS/2 échecs/2 skips ; référence exacte runner examinée, attente des animations finies sans relâchement du seuil 44 px ; test ciblé 1/1 normal et 1/1 réduit ; six lanes PostgreSQL P36 vertes, CI globale restante. |

| R01/R02/R11/R14/Q08 | [P40 : Flutter, confidentialité, sorties de preuve](Q08-CI-FLUTTER-SECURITE-PALIER40.md) | P36 Django 4497 méthodes (7 failures, 1 erreur, 86 skips), 3 méthodes ciblées corrigées 3/3 locales ; Mobile 363 succès et 15 échecs visibles avant timeout. Fixtures, instant UTC/local et lecture stable corrigés ; 8 fichiers Dart formatés et témoin d'instant vérifié ; 3 sorties temporaires privées testées. Flutter/Bandit runtime CI restent, 3 diagnostics Django et 1 test Flutter exclusivement fournisseurs historiques reportés sans suppression ; Pillow bloquant. |

| R14/Q08 | [P41 : contraste des actions et qualification graphique](Q08-CONTRASTE-VISUEL-PALIER41.md) | P39 E2E 176 PASS/2 skips/1 scanner ; actual blanc sur fond clair 2.883:1, correction partagée dark 7.3998 normal/9.0406 hover. Six configurations Chromium, focus/44px stricts et thème restauré. Collecte des 4 snapshots reste bloquante (témoin exit1 2 différences). Aucune référence changée ; requalification stricte CI nécessaire. |

| R14/Q08 | [P42 : chronologie Conversations](Q08-CONVERSATION-CHRONOLOGIE-PALIER42.md) | P39 Mobile annulé à 45 min, 361 PASS/13 échecs visibles (noms déjà P36) ; deux mocks historiques sans timeline corrigés au contrat propriétaire, actions et réponse exacte inchangées ; témoin legacy sans autorité lecture seule, format Dart vérifié ; exécution Flutter restante. Aucun changement IA. |

| R14/Q08 | [P43 : références visuelles sombres](Q08-REFERENCES-VISUELLES-PALIER43.md) | CI P42 : 177 PASS/2 skips/1 échec agrégé, 3 comparaisons exactes du runner examinées; aucune différence hors CTA pour Discovery, scanner conforme évolution shell et contraste. 3 références exactes, seuil strict inchangé, requalification CI nécessaire. |

| R05/Q05 | [P44 : confidentialité des promotions](Q05-PROMOTION-AUDIENCE-PALIER44.md) | Défaut reproductible : omission audience d'un ancien POST permettait cotation outsider. Restriction préservée sous verrou propriétaire, choix explicite vide conservé. 11/11 Django locaux, test PG concurrent non exécuté. Aucun changement IA. |

| R14/Q08 | [P45 : qualification Flutter](Q08-FLUTTER-CYCLE-FIXTURES-PALIER45.md) | P42 490 PASS distincts visibles, 22 groupes en échec, 7 timeouts ; 10/13 précédents échecs PASS. Corrections ciblées et cycle DB/realtime, overflow 0,3px ; 6 fichiers format Dart 3.13.3 vérifié, exécution restante. Django P42 4408 PASS/86 skips/3 résiduels intelligence hors phase, tests conservés. |

| R10/R11/R14/Q04/Q06/Q08 | [P46 : invitations et continuation Discovery Space](Q08-FLUTTER-INVITATIONS-CURSOR-PALIER46.md) | P45 Mobile : 611 succès nommés distincts, 27 groupes échoués, 7 délais 10m et 1 de 3m avant plafond job ; 11 anciens échecs réussissent. Correction ciblée de propagation d’erreur sur refresh volontaire et token opaque Space ; Dart canonique 10/10, preuve isolée DiscoveryQuery 5/9 avant puis 13/13, suite Flutter à exécuter. IA et sécurité non neutralisées. |

| R11/R14/Q08 | [P47 : qualification Reader et Conversation](preuves/palier-47/rapport.md) | P46 Django 4409 réussis, 86 ignorés, 3 résiduels IA ; Flutter 657 succès distincts, 31 groupes échoués, 8 timeouts et annulation. 4 fixtures ciblées, preuve isolée Reader 11/11, format 2/2. Widget CI, sécurité et appareil restant. Aucun code applicatif ni contrat changé. |

| R10/R11/R14/Q06/Q08 | [P48 : qualification locale Flutter](preuves/palier-48/rapport.md) | 72/72 sur neuf fichiers dans une seule exécution (Flutter 3.47.3/Dart 3.13.3 ; cinq fixtures corrigées, code runtime intact). Rejeu Reader/Conversation P47, révocation, scope Exchange, confirmation, modale et routes. Format/analyse 5/5. CI complète et appareils restent à qualifier. |

| R10/R14/Q06/Q08 | [P49](preuves/palier-49/rapport.md) | 13/13 Flutter, 3/3 Django, contradiction no-capability Web/Flutter et continuité C7 corrigées ; IA et CI complète distinctes. |
| R13/R14/Q06/Q08 | [P50](preuves/palier-50/rapport.md) ; [M21/M22](../../ux/makolo-2027/implementation/M21-M22-QUALIFICATION-R1.md) | 19/19 P50, 53/53 M21/M22 ; deux races inter-Profile corrigées, délai push rouge distinct, recette physique et Q07 non clos. |
| R05/Q05 | [M23](../../ux/makolo-2027/implementation/M23-PROMOTION-AUDIENCE-PG.md) | 7/7 PG avec attente réelle du verrou, réserve P44 levée. |
| R10/R14/Q01/Q08 | [Backend M10](preuves/m10-backend-2026-12-30/rapport.md) ; [M29](../../ux/makolo-2027/implementation/M29-CI-QUALIFICATION.md) | 96/96 Services PG, 23/23 PG adjacents corrigés ; autonomie Web 38/38 et garde 4/4 ; M29 29/29 tests locaux, pas de verdict CI distante. Pillow toujours bloquant. |
