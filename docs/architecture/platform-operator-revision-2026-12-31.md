# Makolo Platform — Révision opérateur du 31 décembre 2026

**Contrat de travail :** mandat « MAKOLO PLATFORM — CHANTIER COMPLET DE RÉVISION, RACCORDEMENT ET FINALISATION » (31/12/2026, 733 lignes), PR [#539](https://github.com/TraditionLearningCommunity/makolo/pull/539), section 201 de `docs/ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md`.

**Référence initiale vérifiée :** `f76df285629d49a6496205d2a3d0720abe753342`, branche de #539, distincte de #522. Le présent rapport est construit pendant la réconciliation, pas après une recette finale. Les candidats sont détachés ; aucun merge, déploiement, changement de production, Flutter, IA ni modification de droit de production n'est revendiqué.

**Registre historique :** [platform-operator-checkpoints.md](platform-operator-checkpoints.md) (P1–P11, L0–L9, preuves et limites). Il reste la référence des qualifications historiques ; ne pas additionner les campagnes chevauchantes ni transférer les résultats au nouveau candidat.

## 1. Audit R0–R2 : méthode et responsabilités

L'analyse part de tâches opérateur et de leurs besoins en fait, contexte, décision et résultat. C'est une étude contractuelle et une revue de runtime, non un entretien avec des utilisateurs réels. Les familles de travail ci-dessous ne sont ni des rôles Django à créer, ni des menus obligatoires. L'autorité est calculée par Authorization, jamais par la présentation. Une personne peut exercer plusieurs responsabilités effectivement mandatées ; le cumul n'emporte pas de droit supplémentaire.

Sources principales lues :
- `AGENTS.md`, guides `docs/operations/{agent-orchestration,ai-development-guardrails}.md`, architecture `docs/architecture/platform-operator-checkpoints.md`, contrat Platform consolidé §201, contrat frontière Admin et historique L0–L9. Le blueprint et le runbook ont été traités dans L0 et restent des références propriétaires ; aucun changement de leur contrat n'est entrepris.
- `authorization/constants.py`, `authorization/platform_services.py`, `authorization/services.py`, `core/platform_presentation.py`, `core/platform_web_views.py`, `core/platform_web_urls.py`, `core/platform_system_projection.py`, `operations/product_overview.py`, `operations/services.py`, `operations/models.py`, `organizations/services.py`, `operations/urls.py`, les vues spécialisées Trust/Curation.
- Présentation : `templates/platform/page.html`, `static/css/platform.css`, `templates/platform/investigation_detail.html`, `templates/accounts/{account,profile}.html`, `accounts/web_urls.py`, `core/urls.py`, `templates/partials/sidebar.html` et actifs officiels `static/brand/makolo-mark-white.svg`.
- Analyse R8 : `analytics_app/{permissions,canonical,service_analytics,subscription_metrics,urls}.py`, `analytics_app/api/urls.py`, `geography/{urls,views,selectors}.py`, `core/api/me_projection.py`, `core/platform_presentation.py`. Les vues et routes examinées ne démontrent pas une autorité globale Platform sur les données des Profiles/Espaces.

### 1.1 Frontières et couches

**Serveur** : le Profile authentifié et le mandat sont la source d'autorité ; `platform_modules_for` expose seulement des familles dont les permissions effectives intersectent `PLATFORM_PERMISSION_CODES`. `PlatformView.dispatch` refuse un Profile sans modules ou sans module demandé et sert le contenu privé no-store. Les services métier restent propriétaires ; chaque mutation doit revalider l'autorité et le contexte.

**Client Web** : navigation et disclosure natives, formulaire de recherche server-side, focus, scroll, choix responsive. Aucun stockage navigateur supplémentaire de données opérateur. Les pages ne calculent pas des permissions, n'inventent pas de signal ni un état métier.

**Présentation** : libellés humains et assemblage des faits déjà admis ; un code technique peut être disponible en profondeur (journal, échec système) pour l'autorité qui possède déjà cette lecture. Les références techniques et le nom d'une cible historique ne sont pas reconstruits si les faits ne les donnent pas. Aucune corrélation audit basée uniquement sur l'heure. La présence d'une possibilité de navigation n'étend pas la permission de la route destination.

### 1.2 Treize responsabilités, couverture réelle

Les codes ci-dessous sont réservés à ce rapport technique ; ils ne sont pas l'interface de l'opérateur. Les routes indiquées sont des destinations réelles relevées dans `core/platform_web_urls.py` ou les routers propriétaires, et non des preuves de recette.

| Responsabilité humaine | Travail, besoin de données et limite de décision | Couverture propriétaire / autorité / destination | État et preuve à examiner |
|---|---|---|---|
| Direction et pilotage | Comprendre les événements nécessitant arbitrage, suivre les décisions et conséquences, pas de santé globale fictive. | Operations `platform.manage`; `/platform/`, `/platform/operations/`, `/platform/audit/`. | P3/P10 partiel ; vue d'ensemble corrigée dans b7dd0b9, signaux existants uniquement. Ne pas confondre absence critique et santé de tout Makolo. |
| Gouvernance et administration des autorités | Identifier qui exerce quelles responsabilités ; contrôler demande, octroi, expiration, révocation et conflits. | Authorization Role/Mandate/Permission, `grant_platform_role`, `revoke_mandate`, rôle système Platform Admin ou Opportunity Curator. Shell montre modules effectifs ; compte et changement de compte routes canoniques. | P2/L1 qualifiés historiquement 24/24 deux moteurs ; R3 shell. Politique d'autorité indépendante, délégation et portée territoriale §201.12 non définies. Pas de nouvelle route d'octroi. |
| Exploitation et continuité | Incidents, organisations, dates et événements ; suivre, examiner, réviser/corriger dans un owner. | Operations `platform.manage`, `/platform/operations/`, `/operations/incidents/`, `/operations/organizations/`, `/operations/events/`, décisions Space/Event dans Platform. | P3/L3 4/4 historiques ; b7dd0b9 relie signaux aux vraies files et incidents. L'Event est une verticale, pas la totalité des Activity. |
| Assistance aux utilisateurs | Comprendre une difficulté, orienter vers l'owner, transmettre et suivre jusqu'à résolution lorsque l'autorité existe. | `OperationsIncident` inclut catégorie SUPPORT ; préexistant, `/operations/incidents/new/` et détails. Investigation bornée, files Trust/Abonnements selon autorité. | R8 partiel : procédure de support technique possible, aucun SupportCase universel, aucune recherche privée élargie ni impersonation. Voir §4. |
| Vérification et confiance | Vérification, signalement, litige, preuve et décision propriétaire. | Trust `platform.trust.review`; `/platform/trust/`, `/platform/trust/<case_type>/<pk>/`, file protégée `trust:staff-proof-queue`. | P4/L4 historique ; R6 candidat 9cc3dff : choix admissibles, report→dispute, distinction actif/historique. Route réconciliée à vérifier. |
| Modération | Examiner conduite ou visibilité, appliquer seulement mesure autorisée et tracée. | Operations `platform.manage`; `/operations/moderation/`, `/platform/operations/events/<pk>/decide/`; Trust lorsqu'il traite le signalement. | P3/P4 partiels ; refus, confirmation et audit conservés. Pas de décision générale sur toutes les verticales. |
| Curation | Vérifier les sources, examiner submissions, révisions, retraits, fusion si mandatée. | Opportunity `opportunities.manage`, `opportunities.review_submissions`, `opportunities.sources.verify`, `opportunities.merge`; `/platform/curation/`, profondeur/revue/fusion et éditeur staff owner. | P5/L4 historiques ; R6 9cc3dff élimine une alerte de retrait due à des démarches terminales, tests ciblés. Pas de lien de fusion pour qui n'a pas ce droit. |
| Supervision financière | Comprendre anomalies des paiements et remboursements, suivre abonnements, distinguer crédits et argent ; ne pas inventer droit de mutation. | Operations `platform.manage` signaux agrégés ; Subscriptions catalogue/support/reviews/grants sous leurs codes distincts ; Recognition sous ses codes propres. | P6/P7/L5,L7 existants. Pas de module `finance` Platform ni autorité/règles de rapprochement financier établies. R7 grant-only 3690a51 à raccorder ; §201.12 ouvert. |
| Qualité produit | Difficultés réelles, échecs opérationnels, mesures définies, sans surveiller individuellement les utilisateurs. | `operations.product_overview`; `analytics_app.subscription_metrics` à permission de support. `analytics_app` activité/événement/growth sous droits propriétaire ou Space. | R8 partiel : L7 agrégats abonnements 5/5 historique ; pas de métrique globale produit établie. |
| Développement territorial du réseau | Disponibilité des opportunités, zones insuffisamment couvertes, données agrégées et observables. | `geography` relations Place de Space et gestion sous `SPACE_PLACES_MANAGE`; Analytics Growth owner sous `ANALYTICS_GROWTH_VIEW`. | R8 non raccordé ; manque population de référence, périmètre, droit territorial Platform et mesure de couverture. Aucun chiffre inventé. |
| Sécurité | Autorité, révocation, sessions, dégradation observable, décisions sensibles. | Authorization, Accounts (compte et déconnexion), Operations/System `platform.manage`, frontière Admin. | P2/P8/P10 ; R3 shell et R9 données minimisées. Sécurité des dépendances #539 non verte ; rétention/audit de lecture sensible et récupération indépendante restent à définir. |
| Ingénierie et maintenance | Comprendre signal de présence/échec, examiner cause par voie technique autorisée, maintenir disponibilité. | `core.platform_system_projection`, `operations.product_overview`, `/platform/system/`, `/platform/interoperability/`, maintenance Admin exceptionnelle. | L6 : observation bornée, no payload ; 0b54164 lecture progressive des identifiants. Pas de relance générique et aucun bouton fictif. |
| Audit et contrôle | Comprendre acteur, intervention, résultat, motif établi et trace, sans perdre les historiques. | Operations `platform.manage`, `/platform/audit/`, journal de cible ; Recognition `platform.recognition.audit.view` selon domaine. | 0b54164 réutilise même journal dans investigation ; détails techniques conservés, deux écritures historiques non corrélées restent distinctes. Audit global multi-domaines et provenance du nom historique non établis. |

### 1.3 Correspondance P1–P11 / R0–R11

| P | Travail et propriétaire de référence | R / candidat / état |
|---|---|---|
| P1 | Shell Platform et identité réelle | R3/R10 b7dd0b9, présent, à qualifier HTTP/visuellement. |
| P2 | Authorization, capacité effective et cycle de mandat | R3/R4 L1 historique ; politique d'attribution utilisateur à arbitrer. |
| P3 | Operations/Events/Organizations, incidence, décision versionnée | R5 b7dd0b9, conservation L3 et handoffs existants. |
| P4 | Trust cases et Evidence owner | R6 9cc3dff, raccordement et qualification intégrée nécessaires. |
| P5 | Opportunity services et provenance | R6 9cc3dff, correction faux signal terminal ; recette intégrée restante. |
| P6 | Subscriptions et owner catalog/reviews/grants | R7 3690a51, parcours grant-only ; intégration nécessaire, aucune facturation client. |
| P7 | Recognition gouvernance/économie/audit | R7 historique L5/CI ; investigation fraîcheur simulation distincte en cours, aucun résultat préjugé. |
| P8 | Interoperability et connexion système | R9 0b54164, libellés et projection existante, aucun fournisseur réel. |
| P9 | Investigations et recherche bornée selon owners | R5 0b54164, garde portée, pagination et refus ; pas de recherche PII universelle. |
| P10 | Runtime, workers, Domain Events | R9 0b54164, détails techniques progressifs, faits et limites conservés. |
| P11 | Grammaire visuelle, tables, responsive/a11y | R10 b7dd0b9, R11 navigateur multi-responsabilités reste requis. |

R0/R1/R2 constituent la base de la présente matrice, pas une certification. R4 concerne les corrections owner et raccordements réellement démontrés. R8 est décrit séparément ci-dessous. R11 est la qualification indépendante après convergence effective, pas le nom donné à une simple revue de fichiers.

## 2. Registre des anomalies PL-001 à PL-020

Statuts : **implémenté** change réellement le code ; **partiel** conserve une limite réelle ; **ouvert** exige encore réalisation ou arbitrage ; **à qualifier** signifie que l'exécution intégrée/visuelle reste nécessaire. Aucun statut n'implique une recette physique.

| ID | Constat initial | Correction ou écart restant | Référence / preuve attendue |
|---|---|---|---|
| PL-001 | Opérateur peu identifiable | Shell identité réelle, avatar ou initial, nom et identifiant, lien profil. | b7dd0b9, `test_platform_workspace` ; route et captures à qualifier. |
| PL-002 | Contexte responsabilité/autorité incompréhensible | Familles effectives dans « Mes responsabilités », aucune permission inventée. Pas encore de gestion complète des mandats ni affichage des autorités indépendantes. | b7dd0b9 + P2/L1 ; partiel §201.12. |
| PL-003 | Noms de modèles/codes dans vues courantes | Journal humanisé, codes techniques dans disclosure, système/connexions/recherche lisibles. Les sections spécialisées nécessitent réconciliation et revue distinctes. | 0b54164, journal et system tests ; partiel global. |
| PL-004 | Explications d'architecture omniprésentes | Retrait des phrases du shell, overview et pages non spécialisées. Maintien des limites utiles (couverture, absence d'observation, non-confirmation). | b7dd0b9 + 0b54164 ; vérifier spécialisées. |
| PL-005 | Données projetées au lieu du travail | Vue d'ensemble centrée sur attention ; opérations files/incident→détail. | b7dd0b9 ; qualification actions et cas simultanés. |
| PL-006 | Alertes sans traitement | Liens incidents et organisations exacts ; services sans présence→Système ; autres signaux → bilan existant, explicitement pas une file inexistante. | b7dd0b9 ; partiel finance/notifications/automatisation selon owners. |
| PL-007 | Redondance overview/operations | Overview attention et capacités ; opérations files, incidents et organisations, autres observations complémentaires. | b7dd0b9 ; mesure de parcours/recette visuelle à faire. |
| PL-008 | Journal incompréhensible | Auteur, action humaine, date, motifs des catégories connues, trace en profondeur. | 0b54164, 2 tests HTTP prévus ; ne pas confondre texte d'une trace et état actuel. |
| PL-009 | Traces techniques non articulées | Même composant journal sur page audit et détail cible ; distinctes faute de corrélation fiable. | 0b54164 ; partiel, identifiant de corrélation absent non inventé. |
| PL-010 | Investigation limitée | Recherche par sources autorisées indiquées ; état humain, relations et destinations réelles. | 0b54164 ; couverture Profile/Payment/Access/Evidence non élargie, contrat requis. |
| PL-011 | Connexions peu contextualisées | Service, état, fonctions ; détail système traité séparément, aucun secret. | 0b54164 ; états provider owner déjà couverts L6, disponibilité réelle externe non testée. |
| PL-012 | Titres/contextes répétés | Suppression du kicker et footer répétitifs, titre par surface et type de cible, marque discrète. | b7dd0b9 + 0b54164 ; viewport à valider. |
| PL-013 | Gestion session peu visible | Mon compte, changement de compte, retour vers Makolo et POST déconnexion avec CSRF. | b7dd0b9 ; test session existant augmenté ; révocation et navigation directe à requalifier. |
| PL-014 | Couverture menu incertaine | Menu fondé sur modules effectifs, mêmes destinations au compact ; noms français, pas de rubrique fictive. | b7dd0b9 + P2 ; spécialisé selon droits, contrôle route directe indispensable. |
| PL-015 | Incohérence linguistique | Vocabulaire shell et non spécialisé francisé, codes techniques en profondeur. | b7dd0b9 + 0b54164 ; spécialisées/owner hors lot Web transversal à examiner. |
| PL-016 | Tables et colonnes mal distribuées | Régions nommées, scroll contenu uniquement, colonnes adaptées au travail. | b7dd0b9, CSS ; desktop/compact/zoom/axe à vérifier. |
| PL-017 | Navigation perdue au scroll | Sidebar sticky en grande largeur, scroll interne si nécessaire, navigation compacte sans masquage de destinations. | b7dd0b9, CSS ; vérifier focus et défilement Chromium. |
| PL-018 | Identité visuelle / Mark | Actif officiel blanc repris, aucun redessin, bleu nuit/violet conservés. | b7dd0b9 ; capture et contrôle de reconnaissance visuelle. |
| PL-019 | Espace mal exploité | Largeur de travail 1480 max, grille des files réutilisée, listes de signaux et tables, aucun KPI décoratif. | b7dd0b9 ; viewport et grandes polices à qualifier. |
| PL-020 | Couverture globale non démontrée | Matrice treize responsabilités/P1–P11, limites R8 et variantes R11 explicites. | présent rapport et registre historique ; **ouvert**, pas de réception finale avant qualification. |

## 3. Lots effectivement développés et communication inter-agents

- Web R3/R5/R10 : `b7dd0b96a6a39277058cb1ea0884bb2fe57019c6`, parent initial f76df28. Shell, overview et operations extraits en partials, CSS et tests uniquement ; réutilisation routes/actifs propriétaires. Douze templates analysés par Django 5.2.20, rendu synthétique des deux pages avec URLconf minimale réussi ; AST nouveau test Python et syntaxe 2 scripts E2E réussies. Trois tests de route nouveaux dans `core/test_platform_workspace.py` sont ajoutés ; leurs résultats intégrés restent à consigner par l'intégrateur.
- Web R5/R9 : `0b54164716cad968dff548f4bdb3fc73c9d9d144`, enfant b7dd0b9. Pages Système, Audit, Investiguer et Connexions extraites, journal commun réutilisé dans la fiche d'investigation. Vingt templates analysés, trois rendus synthétiques branche audit/search/system avec URLconf minimale réussis ; AST 4 Python et syntaxe 2 scripts E2E conformes. Deux tests route ajoutés dans `core/test_platform_journal_presentation.py`. Aucune exécution HTTP réelle ni capture Chromium par cet agent sur ces deux candidats, sandbox en lecture seule. Les assertions historiques relatives aux anciens textes ont été actualisées vers des critères humains équivalents et contrôles de limites (absence de relance, population exclue, détails techniques). Les assertions de refus, sécurité et confidentialité n'ont pas été supprimées.
- Backend R6 : `9cc3dff0b36cb1d0b58b2e6307a6ae39a6b431c5`, l'agent spécialisé rapporte **20/20 SQLite** sur schéma courant synthétique : actions Trust selon lifecycle, handoff report→dispute, sélecteur actif/historique et pagination, correction d'une fausse alerte Curation de démarches terminales (reproduction RED→GREEN). Insertion des projections/partial dans page/vue commune à réconcilier. Référence de test et attribution restent propres à cet agent, non une preuve de toute la branche.
- Backend R7 : `3690a51cd2dd0f5820b7cf69c2d1724bbaaa4698`, enfant R6, **5/5 SQLite** schéma courant rapportés par agent spécialisé : opérateur grant-only, liste/détail/révocation via owner facade, séparation droit support, aucune création de cible ou nouvelle autorité implicite. Lien Platform à raccorder. Chaîne historique/PostgreSQL non certifiés par ces résultats. R7 fraîcheur de simulation Recognition en cours d'examen distinct à la rédaction ; aucun verdict anticipé.
- Réservations : Web transversal a modifié uniquement branches shell/overview/operations/system/audit/investigate/interopérabilité de `page.html`, et partials. Les blocs Trust/Curation/Abonnements/Recognition restent au périmètre agent spécialisé ; réconcilier sans remplacer le fichier complet par une version parallèle. `core/platform_*` appartient aux propriétaires/raccordements et n'est pas modifié par les deux candidats Web. Aucun ajout de dépendance, migration ou modification de services métier par Web transversal.

## 4. R8 — Assistance, qualité produit et réseau : écarts réellement observés

**Assistance.** Le contrat §123–126 et §201.4 prescrit investigation + handoff owner + incident si besoin. Le runtime Platform actuel permet d'examiner une organisation/événement/incident et de naviguer vers Trust ou un abonnement seulement quand le droit le permet. `operations.models.IncidentCategory.SUPPORT`, `OperationsIncident` et `operations.services.create_incident/update_incident` existent ; incident possède auteur, assignation et résultat mais n'est pas un ticket support universel. `/operations/incidents/new/` et `/operations/incidents/<pk>/` existent et doivent rester réservés à l'autorité Operations. Conversations et Notifications sont des owners distincts. `core/api/me_projection._support_summary` est une composition personnelle (Recognition/Loyalty/Partners), pas une file d'assistance opérateur ; ne pas confondre l'homonyme avec un support workflow.

Proposition pragmatique : traiter les incidents opérationnels réels dans le domaine existant, orienter les utilisateurs vers le parcours propriétaire approprié et distinguer incident d'une demande courante. Une file Support persistante, SLA, assignation et escalade distincts nécessitent un contrat owner, des responsabilités, une politique confidentialité et des décisions de traitement établies. Ne pas détourner incident en conversation/ticket ; aucune impersonation, recherche personnelle ou accès aux preuves privées par défaut. Le manque ne peut pas être résolu par un bouton sans owner.

**Qualité produit.** `operations/product_overview.py` calcule des signaux sur faits observés (incidents, paiements échoués/en attente, notifications, automatisation, accès/scans, workers, organisations à vérifier) en excluant les marqueurs de démonstration lorsque présents. Les fenêtres et seuils sont du propriétaire ; aucun score de qualité globale ne peut en être déduit. L7 a qualifié `analytics_app/subscription_metrics.py` avec validité effective et historique distincts, accessible seulement selon droit support. `analytics_app/permissions.py` exige propriétaire personnel ou `ANALYTICS_VIEW`/droits financiers en Space pour activité et événement, `ANALYTICS_GROWTH_VIEW` pour croissance. `analytics_app/urls.py` et API exposes les pages propres à ces acteurs : elles ne sont pas de facto autorisées en Platform.

Proposition : conserver ces signaux et mesures de support, et n'ajouter de mesure de qualité qu'après définition d'une action métier, population, dénominateur, fenêtre, couverture, confidentialité et autorité. Deux acquis à réutiliser plutôt que reconstruire : `analytics_app.canonical.journey_funnel` compte les démarches par état et `access_summary` distingue accès émis/utilisés/révoqués/refusés ; `analytics_app.service_analytics.service_activity_summary` calcule notamment les démarches commencées et accomplies, leur durée moyenne, et conditionne les mesures financières au droit établi. Ils sont limités à une activité (ou une occurrence selon la fonction), non une mesure de population Makolo. Ces faits permettent d'étudier ultérieurement taux d'achèvement, délais et échecs à l'échelle autorisée; la reprise après interruption n'est pas mesurée par ces agrégats. Aucun chiffre extrapolé à toute la plateforme. Ne pas développer un export individuel ou nouvelle télémétrie à cette occasion.

**Réseau territorial.** Geography propose des relations Place par Space, avec `SPACE_PLACES_MANAGE`, géocodage/distance, et des routes de création/édition/désactivation de place. Les opportunités liées à un territoire, localisations et analytics growth d'une organisation ne sont pas une représentation démontrée de l'ensemble des besoins d'un territoire. Pas de droit Platform territorial identifié dans `PLATFORM_PERMISSION_CODES` ni de métrique d'incidence/couverture associant population admissible et opportunité disponible avec fraîcheur. Aucun agrégat universel ni classement territorial ne doit être déduit du nombre d'Espaces ou d'opportunités. Définition de la mesure et autorité légitime §201.12 nécessaires avant implémentation ; tout écran « réseau » fictif est rejeté à ce stade.

**Finance.** Les signaux Payment/Refund du bilan Operations et les modèles d'abonnement/Recognition ne constituent pas une console de rapprochement financière. Les codes Platform existants ne définissent pas un opérateur financier à proprement parler. La décision de périmètre, propriétaire du rapprochement et séparation des droits doit précéder un routage étendu ; aucune mutation Payment/Refund, facturation cliente, export sensible ni comptabilité parallèle.

## 5. Scénarios R11 à exécuter sur le candidat intégré

Protocole : base synthétique isolée, comptes et cibles de recette, aucune donnée réelle, aucune dépense, aucune transaction réseau réelle. Exécuter via les routes effectivement utilisées par l'opérateur, sur desktop 1366/1920 px, intermédiaire 900 px et compact 390 px, plus taille de police accrue et clavier/axe. Tester retour/back, focus, défilement sidebar, tableaux, état vide, ordre de lecture et absence de débordement. Les scénarios ci-dessous sont **proposés**, pas exécutés.

| ID | Identité / précondition | Parcours / résultat attendu | Qualification |
|---|---|---|---|
| R11-01 | Anonyme, Profile ordinaire, staff technique sans mandat | GET Platform et profondeurs : redirection ou refus correct, aucune donnée opérateur | HTTP + navigateur, garde no-store |
| R11-02 | Opérateur Platform Admin de fixture | Accueil → portrait/nom/identifiant, modules réels, Mon compte, changement de compte, Retour Makolo et POST logout ; GET logout refusé | HTTP + navigateur, CSRF/session |
| R11-03 | Curateur limité, rôle direct non staff | Accueil → Curation, aucun menu Operations/Système/Recognition non autorisé ; recherche seulement sources autorisées, accès direct refusé | HTTP + navigateur |
| R11-04 | Responsable Operations avec incident critique ouvert et organisme en vérification | Vue d'ensemble → file incidents/organisations, opérations → détail incident ; aucun faux bouton de traitement des autres signaux | HTTP + navigateur, vérifier owner |
| R11-05 | Observations inexistantes, worker en retard, échecs consommations bornés | Système → état non établi/retard/faits, détails techniques fermés puis consultables ; aucun payload, action de relance indisponible | HTTP + navigateur, no-secret, lecture seule |
| R11-06 | Opérateur Operations, 21 orgs synthétiques, deux pages | Investigation nom ou slug, pagination bornée, détail, retour ; aucune PII ajoutée | HTTP + navigateur |
| R11-07 | Deux traces organisation de même intervention non corrélées de façon fiable | Journal → deux lignes conservées, action humaine, auteur, date, motif connu ; disclosure technique accessible ; détail cible reprend même journal | HTTP + navigateur, historique préservé |
| R11-08 | Trust reviewer direct, autre rôle sans droit | Ouvrir claims/reports/disputes actifs et historiques ; décision admissible, report→dispute existant, preuve restreinte owner, révocation/refus après ouverture | HTTP + navigateur, SQLite/PG |
| R11-09 | Curateur source only / merge authorisé | Modifier selon droit, vérifier faux signal terminal absent, refus de fusion non autorisée et confirmation exacte pour autorisé | HTTP + navigateur, SQLite/PG |
| R11-10 | Comptes review-only, grant-only, support et catalogue distincts | Accéder aux files réellement accessibles ; décision owner ; retour file si support absent ; grant-only voit/révoque fin légitime, pas droit de chercher ou créer une cible arbitraire | HTTP + navigateur, SQLite/PG |
| R11-11 | Recognition view/manage/publish/audit distincts | Simulation ≠ publication, confirmation/version et reprise/refus, économie selon droit, aucune mutation Payment | HTTP + navigateur, SQLite/PG |
| R11-12 | Opérateur multi-responsabilités et mandat révoqué après chargement | Correspondance navigation/autorité, action sensible refuse même depuis lien historique ; aucune conservation hors contexte | HTTP + navigateur, concurrence/rejeu |
| R11-13 | Support/finance/qualité/réseau selon capacités actuelles | Aucun écran ou autorité implicite ; incident/support et abonnements utilisables où autorisés ; limites R8 compréhensibles sans exposer données privées | Inspection + navigateur |
| R11-14 | Grand écran, compact, zoom texte, clavier et lecteur d'écran | Sidebar persistante desktop, tous menus en compact, focus visible, régions scrol­lables nommées, pas de débordement page, contraste accessible | Playwright + axe et captures |
| R11-15 | Deux décisions concurrentes, changement même état/version, revue indépendante lorsque contractuelle | Refus des confirmations périmées/rejouées, aucune fausse réussite, audit owner exact, aucune hypothèse d'autorité indépendante non implémentée | SQLite/PG propriétaires ciblés |
| R11-16 | Compte opérateur financier légitime recherché | Vérifier inexistence de capacité financière Platform autonome au lieu d'inventer un profil test ; traiter comme non qualifiable tant que mandat n'est pas défini | Décision métier §201.12 |

## 6. CI et état vérifiable de réception

**Base distante f76df285**, lecture GitHub Actions sur ce SHA : 12 workflows achevés, 11 réussis et 1 échoué (Security supply chain [52941870845](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52941870845), job [163909823694](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52941870845/job/163909823694), étape Audit Python runtime dependencies échouée). Le workflow [CI 52941870825](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52941870825) a dix jobs applicatifs réussis, agrégateur main ignoré, dont [Django](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52941870825/job/163909824602) et [E2E](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52941870825/job/163909824430). Le nombre de tests exact n'a pas été extrait de ces logs par cet agent ; ne pas recopier celui d'a6acb7d. La sécurité échouée n'est pas qualifiée, aucun affaiblissement autorisé.

**Candidats du cycle R :** validation synthétique locale limitée décrite §3. Les preuves HTTP, PostgreSQL, migrations, captures, axe et CI exactes du SHA réellement intégré seront ajoutées par l'intégrateur après convergence. Aucun résultat de f76df28, a6acb7d ou d'un candidat indépendant ne certifie la convergence finale.

**Décisions ouvertes :** §201.12 gouvernance d'autorité (attribution indépendante, portée et délégation), owner Support, rétention/audit de lecture sensible, finance et rapprochement, métriques de réussite et couverture territoriale, récupération exceptionnelle ; R7 fraîcheur de simulation à confirmer par propriétaire. Pas de nouveau droit, IA, stockage ou domaine inventé. Pas de [RECEPTION] finale avant fermeture des portes de qualification ; les limites autorisées restent explicites. Aucun merge dans main, aucune production modifiée et aucun déploiement.

## Convergence intégrateur

Le shell et les projections ont été réunis en conservant les méthodes
propriétaires. La file Trust est raccordée à la route habituelle (À traiter et
Historique), les retraits de curation ne confondent plus démarches terminées
et actives, et la gestion des droits exceptionnels d'abonnement reste
strictement distincte du support. La publication Recognition exige la
configuration réellement simulée puis confirmée ; les anciennes confirmations
ne sont pas recyclées lors d'une modification suivie d'une resimulation.

Le navigateur réel Chromium 158 en mode headless a rendu les réponses HTTP
réelles des clients Django synthétiques (pas de TCP ni données de production).
Onze scénarios : quatre largeurs opérateur (390, 820, 1280, 1680), curateur,
trois périmètres limités (opérations, confiance, droits exceptionnels),
utilisateur ordinaire et administrateur technique sans mandat, puis opérateur
révoqué. Les trois derniers refus pertinents donnent HTTP 403, les huit
surfaces autorisées HTTP 200. Les parcours menu/opérations et navigation
compacte sont vérifiés, absence de débordement horizontal aux tailles
examinées, aucune erreur JavaScript. Le menu mobile et les actions de compte
réduisent la hauteur initiale, sans créer de seconde navigation ni masquer
l'identité. Les résultats et captures synthétiques sont consultables :

- [Résultat machine](platform-operator-revision-2026-12-31/captures/results.json).
- [Vue d'ensemble 1280](platform-operator-revision-2026-12-31/captures/admin-1280.png),
  [390](platform-operator-revision-2026-12-31/captures/admin-390.png).
- [Opérations](platform-operator-revision-2026-12-31/captures/operations.png),
  [Confiance limitée](platform-operator-revision-2026-12-31/captures/trust-limite.png),
  [Droits exceptionnels](platform-operator-revision-2026-12-31/captures/grants-limite.png).
- [Script de recette](platform-operator-revision-2026-12-31/platform_visual.py),
  à copier comme module de test dans une copie isolée ; nécessite Playwright,
  Chromium et les variables NOW_CHROMIUM et PLATFORM_VISUAL_OUTPUT.

Les mutations métier ont été vérifiées séparément par tests Django synthétiques ;
aucune donnée réelle modifiée. Pas de recette finance autonome : ce rôle ne
dispose pas d'un contrat d'autorité séparé suffisamment établi. Le R8 reste
borné aux données agrégées et parcours existants. La sécurité des dépendances,
PostgreSQL et les workflows complets du nouveau commit restent à qualifier.

Qualification intégrée finale locale : **72/72 tests réussis**, 67,045 s,
aucune erreur ni ignoré, Django check sans anomalie. Le lot inclut les
tests de route, sécurité/autorité, investigations, Trust, abonnements,
Recognition, frontière Admin, curation et le scénario navigateur ci-dessus.
Il utilise SQLite au schéma courant avec les données du catalogue d'autorisation
issues des migrations canoniques (les migrations historiques ne sont pas
simulées comme exécutées par cette suite). À part, les trois tests historiques
du shell au candidat b7dd0b9 passent après déroulement normal des migrations
SQLite, 3/3, 1,147 s hors migrations. Les suites se recouvrent, ne pas additionner.
`npm ci` et `npm run build` réussis sur la convergence : les artefacts
versionnés dans static/dist sont identiques à f76df28. Pas de modification
de dépendances ni de workflow.


## Correctif R11 — nom accessible de la région tableau Système

La recette GitHub du candidat `eac8845`, [run 52983305828, job E2E 164047521138](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52983305828/job/164047521138), a signalé une ambiguïté stricte dans `e2e/specs/platform-operator.spec.mjs` (région « Services observés »). La section `aria-labelledby=services-heading` et la région du tableau `aria-label=Services observés` possédaient le même nom accessible. Le défaut est fonctionnel pour le lecteur d'écran et pour le ciblage clavier : il ne s'agit pas de contourner le test.

Base de correction : HEAD distant vérifié de #539 `2c3efc7ecfdaa7562c61c0e7be61d2c0000df7a2` (préserve le complément documentaire §213 parallèle). Correction `templates/platform/_system.html` : la section conserve son titre « Services observés », le tableau défilable et focusable reçoit le nom distinct « Tableau des états de service ». Le test Playwright vérifie explicitement l'unicité de chacune des deux régions, conserve la visibilité du tableau, le focus, Axe et le contrôle de débordement. Le test Django `core/test_platform_accessibility.py` vérifie le libellé de la section et celui distinct de la région clavier.

Vérification locale réellement exécutée : rendu Django 5.2.20 du partial exact avant/après avec données synthétiques (URLconf minimale), analyse HTML identifie avant 2 régions « Services observés », puis après 1 section et 1 région « Tableau des états de service », cinq noms de régions distincts et `tabindex=0` maintenu. Syntaxe du test Python (AST) et du scénario JavaScript (Node) conformes. Il s'agit d'un contrôle sémantique HTML, pas d'un PASS du test HTTP de l'application. Lancement réel Playwright/Chromium système tenté sur les deux rendus ; échec avant démarrage du navigateur : `EROFS` (profil temporaire Playwright impossible à créer sur l'environnement de lecture seule). Aucun contournement, aucun test navigateur revendiqué. Restent à exécuter le scénario Playwright ciblé et la suite distante sur le SHA effectivement convergé ; aucune qualification Axe ni overflow n'est déduite du contrôle HTML.

Aucun changement de contrat, de permission, de workflow, de dépendance ou de déploiement.

## Compléments F04/F06/F17 — continuité propriétaire et convergence ciblée

Base commune exacte : `c2c3f2c71f644d775f06865408ad974aaa039caa` (#539), historique et qualifications ci-dessus conservés.

| Tranche | Candidat détaché de réalisation | Résultat et preuve |
|---|---|---|
| F04 | `6faaa2e90369ede3c14ead947a874f433d415a31` | [Catalogue des définitions et offres](platform-operator-f04-feature-catalogue-2026-12-31.md) : consultation réelle des définitions, versions associées courantes/historiques/préparation, pagination, autorité propriétaire de catalogue. 11/11 SQLite. Aucun enforcement déclaré du seul fait d'une définition. |
| F06 | `72214e537b124af95f4f88cccfad8f101ba51d7e` | [Continuité du support](platform-operator-f06-support-history-2026-12-31.md) : transitions, obligations, examens et droits exceptionnels paginés séparément ; seules les décisions encore admissibles par l'owner alimentent la file de travail, historique préservé. 17/17 SQLite. |
| F17 | `2c046fc7b494e49b644def94a40bf4c46bceb89f` | [Atelier des attestations](platform-operator-f17-proof-workshop-2026-12-31.md) : continuité dans Platform, parcours intégral de la file, recherche et filtres owner, retrait et historique, frontières F10/F12/F19 confirmées. 13/13 SQLite. |

Les trois candidats possèdent des périmètres de fichiers disjoints. Le regroupement local conserve exactement leurs 15 blobs, tous confrontés au SHA de leur contenu renvoyé par GitHub (15/15 conformes). Seule la présente synthèse est ajoutée. Le rapprochement entre les copies locales n'a identifié aucun changement de source autre que les chemins attendus, hors caches de test. Les droits, données et services owners sont inchangés. Aucun nouveau provider, IA, fonctionnalité fictive, paiement, migration ni dispositif de gouvernance supplémentaire.

**Qualification commune réellement exécutée : 36/36 tests SQLite réussis, aucun échec ni ignoré, 6,319 s hors migrations.** Base synthétique neuve, chaîne de migrations exécutée, destruction de la base de test ; `manage.py check` sans problème, `makemigrations --check --dry-run` aucune modification. Modules rejoués :

- `operations.test_subscription_features_workshop`, `operations.test_subscription_support_history`, `operations.test_subscription_catalog_workshop`, `operations.test_subscription_grant_queue`
- `core.test_platform_subscription_review_handoff`, `core.test_platform_subscription_observation`, `subscriptions.test_f2_billing`
- `trust.test_platform_proof_workshop`, `trust.test_security_m4`, `core.test_platform_trust_queue`, `core.test_platform_trust_noop`.

Les tests isolés se recouvrent : ne pas additionner les effectifs des trois premières qualifications ou les attribuer à un autre SHA. La qualification PostgreSQL, navigateur réel et CI de cette union restent à exécuter ; aucune recette physique ni donnée réelle, aucune fusion vers main, aucun déploiement ni déplacement de ref. La convergence avec les domaines owners #522 et les arbitrages de référentiels/interopérabilité documentés demeurent nécessaires.

## Convergence F05, correctif compact F8 et qualification T32

La chaîne candidate reste issue de `c2c3f2c71f644d775f06865408ad974aaa039caa` : `1f85fc0bfe2c5f3918cfa016c7d94683c3ef7e31` (F04/F06/F17), `a885b13f5b87ae78bddb884807325d4794f3d84b` ([F05, retrait confirmé](platform-operator-f05-version-retirement-2026-12-31.md)), `7399adeb45c25838e415f4b65a07014b9db18dc2` ([F8 compact atelier](platform-operator-f8-compact-workshop-2026-12-31.md)). Le candidat indépendant `65dd964fd89b4a86b8345a699c0675d2f9e7e30a` ([T32 qualification Curation](platform-curation-t32-qualification-2026-12-31.md)) réconcilie la preuve avec la projection paginée réelle, sans changement source métier.

Les 25 chemins distincts de la chaîne ont été confrontés au contenu GitHub au dernier SHA, et les 2 chemins de T32 ne se recouvrent pas (le test correspondait encore exactement au blob de base c2c3f avant intégration). L'union locale conserve les 27 blobs de ces candidats, vérifiés sans dérive. La seule modification complémentaire est le présent registre. Aucune réécriture du contrat ni aucune suppression de preuve historique.

**59/59 tests Django SQLite réussis sur l'union locale**, sans erreur ni ignoré, migrations appliquées sur base synthétique neuve et base détruite, 9,033 s hors migrations. Tests exécutés :

- `operations.test_subscription_features_workshop`, `operations.test_subscription_support_history`, `operations.test_subscription_catalog_workshop`, `operations.test_subscription_grant_queue`, `operations.test_subscription_version_retirement`
- `core.test_platform_subscription_review_handoff`, `core.test_platform_subscription_observation`, `subscriptions.test_f2_billing`
- `trust.test_platform_proof_workshop`, `trust.test_security_m4`, `core.test_platform_trust_queue`, `core.test_platform_trust_noop`
- `services.test_task32_opportunities`, `core.test_platform_curation_queue`, `opportunities.test_t35_staff_web`.

`manage.py check` PASS, `makemigrations --check --dry-run` aucune modification. `npm run build` exécuté avec les dépendances existantes : SHA-256 de tous les fichiers versionnés de `static/dist` et package-lock identiques avant/après. Syntaxe Node de la spec F8 : PASS. La correction du débordement à 820 px est basée sur le diagnostic de CI réel ; **le navigateur local demeure indisponible et la nouvelle mesure n'est pas revendiquée.** Le test de largeur n'a pas été assoupli, Axe est conservé. PostgreSQL et CI restent à qualifier sur cette convergence exacte. Aucune fusion vers main, déploiement, modification de ref ou de données réelles.
