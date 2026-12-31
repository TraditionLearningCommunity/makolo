# Makolo Platform — composition opérateur (branche feat/platform-mature)

**Contrat :** `docs/ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md`.

**Invariants :** le Profile humain est l'acteur ; un Mandate/Permission Makolo est l'autorité ; le domaine propriétaire exécute les transitions ; Platform n'est ni un Space, ni un second RBAC, ni Django Admin, ni une base métier parallèle.

## Parcours livrés pour validation

| Checkpoint | Surface Platform | Source canonique ou parcours owner |
|---|---|---|
| P1 | Shell sombre/violet, opérateur identifié, navigation et états | Templates Platform |
| P2 | Bootstrap capability-driven | `authorization.services.effective_permission_codes`, `core.platform_presentation` |
| P3 | Supervision Operations, décisions Space et Event explicites | `operations.product_overview`, `operations.services`, `events.services` |
| P4 | Files Trust et décisions vérification/report/dispute | `trust.models`, `trust.forms`, `trust.services`; Evidence ouverte seulement via endpoint owner protégé |
| P5 | Submissions, révisions, contrôle de sources, lifecycle, fusion | `opportunities.services` et `services.attention_selectors`; créations/édition détaillée via éditeur owner |
| P6 | Plans, Subscriptions et Requirement reviews projetés selon Permission | `subscriptions.*` ; mutations et Grants via `operations.subscription_views` qui réutilise services owner |
| P7 | Policies, simulation, schedule/publish, Rewards/Achievements availability, audit | `recognition.governance_services`, `recognition.simulation`, `recognition.models` |
| P8 | Connexions Platform et états bornés, sans secrets | Projection `intelligence.interoperability` |
| P9 | Recherche bornée + investigations Space/Event + handoff owners | Selectors Operations, Opportunity, Recognition, Trust/Subscriptions selon droit |
| P10 | Runtime Operations, workers, Domain Events et consommateurs sans payload | `operations.product_overview`, `core.platform_system_projection` |
| P11 | Thème, responsive, focus, clavier, tables, états, confirmation | CSS et templates Platform ; E2E dédiés sur quatre viewports |

## Opérations fortes

Les POST Platform demandent une cible, un motif et une confirmation. La Permission est réévaluée au serveur, et les mutations passent par les services de domaine ; les flux ajoutés vérifient également l'état/version d'origine pour refuser une action périmée. Les décisions significatives sont tracées avec l'acteur humain, la cible, la raison et le résultat. Leurs conséquences restent sous la responsabilité de l'owner.

## Frontières volontaires et non-fonctionnalités

- **Django Admin** conserve la maintenance technique et les workflows de secours. Ce chantier ne modifie pas les ModelAdmin.
- **Domain Event requeue** reste indisponible dans Platform : aucune relance sans contexte consumer, erreur, idempotence, conséquence, revalidation et audit owner complet.
- **Search Platform** n'invente pas de fédération Profile/Payment/Access/Evidence sans selectors owner-safe, Permission et besoin de PII explicites. La couverture est présentée comme partielle.
- **Subscriptions** conservent leur moteur, leurs Requirement/Grant decisions et leurs pages métier owners. Platform expose les files et handoffs permissionnés, pas une deuxième logique contractuelle.
- **Recognition** : la simulation n'est jamais une publication ; ni les Rewards ni les credits ne sont des Payments.
- **Système** : les états Domain Events n'affichent ni payload brut, ni credentials, ni logs sans limite ; une absence d'observation n'est pas déclarée saine.
- Aucun nouveau modèle persistant Platform ni migration.

## Gates avant merge

La présence des routes/fichiers ci-dessus **ne vaut pas PASS**. Vérifier le dernier HEAD avec les tests ciblés, `manage.py check`, `makemigrations --check`, Security/API Contract, PostgreSQL owners concernés, E2E navigateur, responsive Medium/Wide/Very Wide, clavier, axe, concurrence, IDOR et no-secret leakage. Réconcilier à nouveau `main` si celui-ci avance, puis squash merge seulement lorsque toutes les gates sont vertes. Après merge, vérifier le HEAD et les workflows `main`.

Ce document consigne les surfaces et limites ; il ne remplace pas un rapport de validation.

## L0 — Réconciliation au 30 décembre 2026 (mandat #539)

Référence : `218a10e4d78a8a8f259fb8420c5229cdac1a53b3`, main `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. #539 = un commit, un fichier canonique §201 (+168/-1), aucune migration. Relecture effective AGENTS.md, blueprint, runbook, §201. Branches ouvertes : #522 (réalisation personnelle), #536 (expérience Jour J empilée sur #522, brouillon), #538 (orchestration documentaire uniquement), #539 (Platform). Aucun état de fusion, déploiement ou qualification globale revendiqué.

### Matrice P1–P11 : état constaté par inspection des fichiers, pas par recette

| P | Existant vérifié | Écart / lot suivant | État |
|---|---|---|---|
| P1 | PlatformView, templates/platform/page.html, static/css/platform.css, partials de marque | Consolider shell et composants après réconciliation #522 | Existant à qualifier L8 |
| P2 | authorization/platform_services.py, core/platform_presentation.py, core/api/platform_views.py; capability-driven, refus staff seul | Cycle mandat réel, séparer bootstrap technique et délégation opérateur, pas de portée territoriale fictive | Partiel L1 |
| P3 | PlatformHomeView, PlatformOperationsView, PlatformSpaceDecisionView, PlatformEventDecisionView, operations.product_overview/services, events.services | Assistance sans owner établi reste à instruire; vérifier concurrence, refus, audit | Partiel L3 |
| P4 | PlatformTrustView/CaseView, trust.services/forms, Evidence owner protégé | Tester décision, refus, rétablissement et limite de données | Existant à qualifier L4 |
| P5 | PlatformCurationView, detail/review/merge et services opportunities | Vérifier transitions, provenance et concurrence | Existant à qualifier L4 |
| P6 | PlatformSubscriptionsView et handoffs operations.subscription_views | Pas de facturation client; qualifier grant/review, transitions owner | Existant à qualifier L5 |
| P7 | RecognitionView/Simulation/Action/Availability et recognition.governance_services | Distinguer simulation/publication, audit et économie | Existant à qualifier L5 |
| P8 | PlatformInteroperabilityView et API owner | États observés, aucune donnée secrète, pas de nouvelle IA | Existant à qualifier L6 |
| P9 | InvestigateView + Space/Event investigation, lecture bornée | Recherche Profile/Payment/Access/Evidence reste exclue sans contrat owner, tester portée et pagination | Partiel L2 |
| P10 | PlatformSystemView, PlatformAuditView, core.platform_system_projection | Pas de requeue générique; vérifier états non observés et frontières owner | Existant à qualifier L6 |
| P11 | E2E platform-mature et platform-operator et CSS dédié | Responsive, focus, accessibilité, intégrité UI réelle | Existant à qualifier L8–L9 |

L7 : qualité produit/réseau seulement sur données réellement observées chez Analytics et owners; aucune métrique inventée. L9 : contrôler les chemins réels, permissions, audit, migration, SQLite et PostgreSQL, E2E. Les contrôles existants `core/test_platform_web.py` (14 méthodes), `authorization/tests.py` (16 méthodes), E2E `e2e/specs/platform-mature.spec.mjs` et `e2e/specs/platform-operator.spec.mjs` existent; absence d'exécution locale à ce stade. À la lecture du connecteur GitHub, zéro workflow pull_request retrouvé pour HEAD #539 ou main de référence; ce n'est pas un PASS.

### Réservations et réconciliation

#522 (2 468 chemins changés lors de la lecture paginée) et candidat consolidé `084a51f3558a192735723be19a7efe94b0f8a482` contiennent des modifications sur authorization/models, services, constants, admin, tests et migrations (0018_project_scope/0019_merge_project_scope_recognition), core/platform_web_views, web_urls, api/platform_urls, templates/platform/page.html et privacy_request; operations/subscription_views et primitives Web communes. Ne pas importer #522 en bloc ni éditer ces fichiers concurremment. Lors de la comparaison des blobs du candidat avec #539, `authorization/platform_services.py` (783e5d9), `core/platform_presentation.py` (fb186c3) et `core/platform_system_projection.py` (dfce253) sont identiques. Le présent document n'est pas dans les chemins modifiés de #522. Réserver uniquement les fichiers nouveaux ciblés de qualification L1 et les trois modules ci-dessus si besoin démontré; demander réconciliation exacte des autres chemins avant changement. Les migrations Authorization sont distinctes : 0018_recognition_permissions existe sur main; ne jamais réintroduire un doublon.

### Fiche L1 première tranche indépendante

Objectif : qualifier l'autorité Platform déjà disponible, sans nouveau RBAC. Acteur de bootstrap technique de test uniquement, Profile synthétique, mandat system PLATFORM et permissions effectives. Sources : authorization/platform_services.py (grant transactionnel, vérification rôle système), authorization/services.py (résolution et révocation), core/platform_presentation.py (menus), core/api/platform_views.py (capacités authentifiées no-store). Les tests existants vérifient déjà staff sans autorité, anonyme, opérateur limité, révocation, refus direct et absence de secret. Première tranche additionnelle : vérifier grant idempotent, rejet rôle autre portée, révocation et réouverture explicite sans réactiver une ancienne ligne, sans exposer une route d'octroi; tests isolés dans un fichier réservé. Les appels de grant dans les fixtures/bootstrap ne sont pas preuve de délégation opérateur; la décision d'autorité indépendante demeure ouverte et ne sera pas inventée. Ne pas publier avant exécution réelle. Aucun modèle, nouveau droit, migration, production ou Flutter.

**Gate L0** : rapport d'inventaire et collision réconciliés, statut fonctionnel partiel explicite. L1–L9 restent ouverts; le passage à une surface partagée exige coordination #522. Pas de merge, push ou déploiement.

## Qualification ciblée L1 et L2 — 30 décembre 2026

- L1, référence `4825191a51be6040f06a20a0b08dc3cf736e102a` : **24/24 SQLite et 24/24 PostgreSQL 16.2**, trois tests nouveaux de cycle de mandat, suite Authorization et cinq contrôles Web d'autorité. Refus staff/anonyme/curateur hors portée, révocation et réattribution distinctes inclus. Pas de nouvelle route d'attribution opérateur ni de décision indépendante d'autorité supposée.
- L2, référence `21970ab6e1a3073f81c43257325cf8eef4cb38c8` : **5/5 SQLite et 5/5 PostgreSQL 16.2**, dont trois tests de pagination, recherche par nom/slug, frontières et révocation, avec deux contrôles Web existants. Limite de page 20 + un témoin de page suivante, horizon explicite de 100, pas de total fictif ni recherche d'un domaine non autorisé. La base d'investigation reste limitée aux sources réellement autorisées ; pas de recherche sensible ajoutée.
- Environnement : archive Git exacte de chaque candidat, base synthétique, Django 5.2.20, environnement test isolé, aucun fournisseur réel ni donnée réelle. Le schéma courant a été matérialisé sans migrations historiques et les seeds d'autorisation/subscription propriétaires ont été exécutées. Une première tentative full migrations a été interrompue à la création de la base ; une seed Recognition historique appelée sur les modèles vivants est refusée par la protection d'immutabilité et n'a pas été neutralisée. Recognition et qualification de la chaîne complète de migrations restent à exécuter séparément. Contrôles d'autorité et pagination limités aux tests nommés, pas de certification globale du Web, ni de recette visuelle.
- Tous les clusters PostgreSQL ont été initialisés uniquement pour la recette en boucle locale, les bases de test détruites et les serveurs arrêtés. Les échecs de préparation du banc ne sont pas assimilés à la réussite d'une suite. Pas de publication, fusion, Flutter ou déploiement.

## L3 — Fraîcheur des décisions Operations

Référence `e33223d42544214f6db69097f3b8c5ff6feb2144`. **4/4 SQLite et 4/4 PostgreSQL 16.2** : quatre tests de `core.test_platform_web.PlatformWebContractTests` (Space decision, Event decision, permission revocation, refus de confirmation après aller-retour état). Les décisions sont liées à l'opérateur, la cible, le type de vue et la version propriétaire observée ; l'état et la version sont revalidés sous le verrou existant, avec refus sans effet et conservation de l'audit lors d'une confirmation obsolète ou rejouée. Test des edits de même état et retour A→B→A par les mécanismes réels, cible/acteur distincts, révocation. Pas de garantie supposée pour une écriture brute hors contrat qui n'actualiserait pas updated_at. Aucun nouveau droit ni modèle. Tests en archive Git exacte, schéma courant/semences propriétaires comme L1, aucune qualification complète de migrations ni E2E graphique. L3 assistance et autres variantes restent distinctes.

## L4 — Trust et curation
test du candidat exact `c3a6a8ac88feabef10dbb6da147489e5b4382465` : **16/16 SQLite et 16/16 PostgreSQL 16.2**, schéma synthétique courant et seeds canoniques, mêmes limites de migrations que L1. Trois tests de résultat sans effet sur Trust, suites ReportsAndDisputes/VerificationWorkflow, staff web Opportunities et merge Owner avec motif/confirmation/révision. Le no-op d'un signalement terminal ne crée plus de faux succès ni nouvel audit de décision ; une ouverture légitime de litige distinct reste traitée par son propriétaire. Les transitions et refus existants sont conservés. Aucun nouveau droit, modèle, preuve privée ou règle de modération. Aucune recette visuelle, fournisseur réel, production ou qualification globale revendiquée. Base test détruite et cluster arrêté proprement.

## L5 — Handoffs Subscription

Candidat exact `7e4371f9a0c0759528a6e965dc73d8bdae8e06fb` : **20/20 SQLite et 20/20 PostgreSQL 16.2**. La file de revue et les liens de détail respectent la capacité de l’opérateur ; les décisions utilisent le résultat Transition retourné par le service owner, sans confondre ce dernier avec Assessment. Redirection conditionnée à la capacité, retour à la file pour un opérateur de revue uniquement. Tests synthétiques en archive exacte, même qualification du schéma courant et mêmes limites de migrations que L1. Aucun changement de facturation client, droits, modèle ou Flutter. Recognition et qualification complète restent à instruire ; aucun déploiement.

## L6 — Observation système, sans signal inventé

Candidat exact `e8c445b57ec81b18e6ebdfd262a7408a296029c8` : **8/8 SQLite et 8/8 PostgreSQL 16.2**. Deux nouveaux tests d'observation et tests existants Interoperability/permission/product overview. Compteurs complets des états consommés, liste bornée 30 avec témoin de troncature, ordre déterministe, sélection des seuls champs autorisés, sans charge brute, secret ou action de relance. Zéro écriture observée ; absence de faits et absence d'alerte distinguées. Banc synthétique schéma courant et seeds propriétaires, limites L1 inchangées ; aucune recette navigateur ni qualification globale. Aucun déploiement.

## L7 — Mesures Subscription : instantané et faits

Candidat `1648b030e55d5dcb61638fd6e3f250d13cc90bee` : **5/5 SQLite, 5/5 PostgreSQL 16.2** (trois nouveaux tests, deux Analytics propriétaires). Validité effective au temps de mesure (début atteint, fin non atteinte, non révoqué, feature active), états courants séparés des transitions/faits historiques, date du dernier fait observé, absence et couverture non démontrée explicites. Conditions non satisfaites/en attente ne sont pas toutes des blocages. Permission de support vérifiée : revue seule n'accède pas à l'agrégat ; aucun identifiant brut, métrique territoriale, nouveau droit ou agrégat hors contrat. Schéma courant synthétique avec semences propriétaires, chaîne historique et navigateur non qualifiés. Aucun déploiement.
