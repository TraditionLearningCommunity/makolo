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

## L8 — Réemploi Web, qualification sémantique et limite navigateur

Candidat `b156ed362ae0e5afff2a7181fee1e80d385f1a41`, parent `a5d3514654636ca09fbe089e420b4574971cdb76`. Le shell unique est conservé, sans duplication d'owner ni modification des parcours Profile/Space. Navigation compacte sans défilement horizontal imposé, liens d'ouverture par capacité nommés explicitement, focus visible des selects/textareas et régions de tableaux défilables, nommées et accessibles au clavier. Vérification directe : 23 tests existants + 2 tests sémantiques nouveaux, **25/25 SQLite**, **25/25 PostgreSQL 16.2** sur cinq modules ciblés (schéma courant + seeds propriétaires). Rendu Django de trois routes de test (accueil, système, investigation), assertions sémantiques des éléments et régions accessibles. Syntaxe Node du scénario E2E ajouté validée, **aucun E2E réellement exécuté** : binaire Chromium système manquant ; téléchargement Playwright officiel 403, arrêté sans contournement. Ni mesures de viewport, ni focus réel en navigateur, ni axe/contrastes ne sont certifiés.

## L9 — Matrice de couverture transversale et limites

Référence d'implémentation `b156ed362ae0e5afff2a7181fee1e80d385f1a41`. Schéma synthétique actuel, données de test isolées, Django 5.2.20 : **84/84** tests agrégés SQLite avec seeds d'autorité/abonnements propriétaires ; **14/14** tests Admin supplémentaires distincts. Aucun skip. PostgreSQL exact candidat **25/25** sur les cinq modules Web/observation/investigation/abonnement/accessibilité (les 84 SQLite n'ont pas tous été rejoués en PostgreSQL). Résultats ciblés par lots restent attachés à leurs SHA, et ne sont pas additionnés comme des suites indépendantes. `manage.py check` sans problème, `manage.py makemigrations --check --dry-run` : aucun changement détecté avec les paramètres ordinaires, sans override de migrations.

| P / lot §201 | Observation qualifiée | Limite ou décision restante |
|---|---|---|
| P1 / L0,L8 | Shell réemployé, parcours Web nommés, rendu et sémantique HTML | Recette graphique, repères, accessibilité et viewport réels non exécutés |
| P2 / L1 | Mécanismes canoniques de mandat, capacité, refus staff seul, révocation, réattribution | Politique de délégation indépendante, seuils sensibles et territoire non définis |
| P3 / L3 | Décisions Space/Event avec fraîcheur actor/cible/version, audit, refus d'état périmé/rejeu | Assistance persistante sans owner, autres variantes et concurrence opérationnelle intégrale non certifiées |
| P4 / L4 | Trust : no-op terminal refusé, maintien de décision et audit, cadres de vérification/rapport/litige et confidentialité Evidence contrôlés | Parcours rétablissement et concurrence de toutes variantes non attestés |
| P5 / L4 | Curation staff Web et fusion versionnée propriétaire qualifiées | Aucun nouveau workflow ni certification de tous conflits concurrents |
| P6 / L5,L7 | Reviews Subscription avec destination selon capacité ; agrégat support borné au contrat, état courant et faits historiques distincts, grants en vigueur, refus reviewer-only | Pas de facturation client, de réconciliation financière, de nouvelle autorité ni de couverture Analytics garantie |
| P7 / L5 | Simulation/confirmation, permissions et non-publication testées dans suite Web ; 14/14 tests Recognition/Staff/Web avec migrations historiques réelles | Pas de qualification exhaustive du domaine ni de toute variante concurrente |
| P8 / L6 | Interopérabilité à états observés/dégradés/vides sans valeur secrète, permissions et frontières | Pas de fournisseur réel, ni nouvelle IA, ni qualification runtime de toutes connexions |
| P9 / L2 | Recherche bornée nom/slug de Space, pagination et exclusion des cibles hors portée, handoffs existants | Pas de recherche universelle Profile/Payment/Access/Evidence ni mesure complète de performance |
| P10 / L6 | Workers, Domain Events, consommateurs et échecs : counts, observation honnête, troncature, absence de payload brut, aucune mutation ni requeue générique | Observations non globales ; requeue technique exceptionnel seulement selon owner existant |
| P11 / L8,L9 | Navigation commune du shell, noms accessibles, focus CSS et régions tables ; tests sémantiques | E2E, axe, responsive mesuré, non-régression visuelle Profile/Space et qualification finale complète non réalisés |

### Chaîne historique SQLite et qualification Recognition

Sur le même arbre de code (cinq blobs L8 vérifiés par hash), base SQLite vierge explicitement isolée : `manage.py migrate --noinput`, **237 migrations appliquées avec succès**, code de retour 0, dont Recognition 0001 à 0004 avec les modèles historiques réels. Le registre `django_migrations` contient 237 entrées, `PRAGMA integrity_check` retourne ok et `PRAGMA foreign_key_check` ne retourne aucune anomalie. Aucun appel de migration avec les modèles vivants ni contournement d'immutabilité. Dans une copie de cette base qualifiée, exécution avec `--keepdb` (seuls le nom de base test et le hasher de tests configurés, sans MIGRATION_MODULES désactivé) : `recognition.test_platform`, `recognition.test_staff_config`, trois tests Web `test_recognition_simulation_is_readonly_and_requires_permission`, `test_recognition_publication_requires_confirmation_and_rejects_replay`, `test_recognition_simulation_records_owner_audit_without_publishing` ; **14/14 réussis**, aucune omission. Ce groupe chevauche les trois Web de la suite 84 ; ne pas les sommer comme tests nouveaux. Chaîne historique complète PostgreSQL non exécutée dans cette tranche. Environnements exclusivement synthétiques.

### Frontière Admin

Tests propriétaires existants `core.test_admin_boundary` (14/14 SQLite) : matrice read-only des modèles canoniques, restriction Evidence et artefacts privés, reprise exceptionnelle de Domain Event avec autorité technique, raison, audit et budget conservé. Analyse statique : PlacementPlan/PlacementUnit conservent une configuration technique ModelAdmin ; Recognition conserve les actions de gouvernance à permissions explicites (lifecycle et économie) et les définitions éditables selon owner. Aucun changement Admin dans ce candidat, aucune revendication d'absence universelle de toute mutation technique. Pas de nouvelle interface concurrente à l'owner.

### Porte finale §201.11

Ne pas confondre les tests locaux avec une qualification intégrale : restent nécessaires les gates GitHub sur le HEAD effectivement publié, Security/API Contract, E2E navigateur complet (y compris axe, mobile/tablette/desktop et clavier), recette utilisateurs et non-régression partagée ainsi que toutes les variantes de concurrence/échec et décisions sensibles non couvertes. Aucun déploiement ni fusion de main. Les décisions §201.12 (autorité indépendante, délégation/territoire, assistance, audit de lecture, finance, qualité et récupération exceptionnelle) restent ouvertes sans inventer de nouvelle capacité.

### Complément du 31 décembre : migrations PostgreSQL réelles

Sur l'archive exacte `b156ed362ae0e5afff2a7181fee1e80d385f1a41`, PostgreSQL 16.2 synthétique neuf, paramètres ordinaires : `manage.py migrate --noinput` terminé avec **237 migrations appliquées**, registre `django_migrations` 237, 893 contraintes FK constatées dans le catalogue ; `manage.py check` 0 problème. Dans la base de test fraîche créée avec les migrations historiques ordinaires : `recognition.test_platform recognition.test_staff_config` **11/11 réussis** (1,363 s, aucune omission). Aucun modèle vivant substitué aux migrations, aucune immutabilité contournée, aucune donnée réelle. Cluster arrêté après tests. Ce complément lève seulement la réserve de chaîne historique PostgreSQL sur ce code ; E2E navigateur, CI finale, recette utilisateurs et décisions §201.12 demeurent ouvertes. Pas de fusion/déploiement.

### CI et réconciliation sélective des dépendances — 31 décembre

Référence effectivement publiée **a6acb7dd5cc283cdd03ab3c20174d160d6f3f68e**. Dix workflows pull_request terminés, **9 réussis, 1 échoué**. [CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52932989810) : dix jobs applicatifs réussis, agrégation main non exécutée (skipped) ; [Django](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52932989810/job/163880128522) : 3 210 tests recensés, OK avec 71 ignorés ; [E2E](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52932989810/job/163880128256) : 118 réussis, 2 ignorés, huit scénarios Platform dont navigation opérateur compacte. Les six jobs PostgreSQL core/ops et les deux jobs rapides/intégrité sont passés. Les workflows Orchestrator Actor 5, Beta seed validation, Observer PostgreSQL, Conversation PostgreSQL, Funding PostgreSQL, Recognition, API Contract et Subscriptions sont également réussis. Cela lève la réserve d'absence de qualification E2E du précédent rapport au périmètre effectivement exécuté sur **a6acb7d** ; ni appareil physique ni recette utilisateur ne sont déduits de ces résultats.

[Security supply chain](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52932989830/job/163880127937) reste rouge : le résumé de l'audit signale 80 vulnérabilités connues dans quatre paquets (61 lignes d'avis relevées dans les logs transmis) sur les anciennes versions Django 5.2.17, DRF 3.17.2, Pillow 12.3.0 et pypdf 6.19.0. L'installation et les références d'Actions sont passées ; l'audit runtime a échoué. Dans ce workflow historique, l'audit agent qui suit dans la même étape, Bandit et l'audit frontend ne doivent pas être considérés réussis : les étapes correspondantes ne sont pas parvenues à s'exécuter. Aucun avis ignoré, aucune protection affaiblie.

Le référentiel parallèle #522, **4447aa634e6e955f8099adeaa51ce99383c1ee5b**, contient déjà les quatre pins révisés. Sa [qualification sécurité](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316046/job/163874590386) indique 1 avis restant sur Pillow 13.0.0 dans chacun des audits Python runtime et agents ; aucune correction disponible affichée pour cet avis. Les autres étapes de sécurité (références, test SQLite, Bandit, npm) sont réussies **sur #522**, pas sur #539. Aucun transfert de preuve entre branches.

Réconciliation proposée uniquement dans `requirements.txt` : Django 5.2.20, djangorestframework 3.18.2, pypdf 7.4.2 ; Pillow 13.0.0 pour Python ≥ 3.11, pin 12.3.0 maintenu pour Python < 3.11 (compatibilité historique). Cette compatibilité **n'est pas** une certification de sécurité des anciens environnements. Aucun ajout de dépendance d'un autre chantier, aucun changement agents/dev ni workflow, Python 3.13 conservé. Les marqueurs ont été évalués localement pour 3.10 / 3.11 / 3.12 / 3.13 : un seul pin Pillow actif par version, 13.0.0 sélectionné en 3.13. Vérification locale avec Python 3.12 et les quatre versions effectivement installées : `pip install --dry-run --no-index -r requirements.txt` réussi ; `pip check` sans incohérence. La résolution agents/dev complète sans index est bloquée par l'absence de paquet tldextract dans l'environnement local ; `pip_audit` n'y est pas installé. Aucun audit local favorable n'est revendiqué.

Régression locale : 76/76 tests réussis (aucun échec ni ignoré), schéma SQLite synthétique courant et seeds propriétaires, sur le code b156ed36 identique au code a6acb7d (comparaison GitHub : seuls deux commits documentaires séparent les deux références) avec le nouveau manifeste et les versions effectivement utilisées. Modules : `core.test_platform_web`, `core.test_platform_accessibility`, `core.test_platform_investigation`, `core.test_platform_subscription_observation`, `core.test_platform_subscription_review_handoff`, `core.test_platform_system_observation`, `core.test_platform_trust_noop`, `core.test_admin_boundary`, `core.test_product_branding`, `accounts.test_operational_hardening`, `conversations.test_j6_media`, `sharing.test_p4_documents`. Django check sans problème. Pas de recette globale PostgreSQL ou CI sur le nouveau candidat à ce stade.

**Porte §201.11 encore ouverte :** le résidu Pillow demeure bloquant, un nouvel audit réel doit établir la situation de #539 après réconciliation. Aucun verdict final de réception, aucune dérogation, fusion, distribution ou déploiement.

## Révision opérateur du 31 décembre 2026

La recette de la référence #539 du 31 décembre a ouvert le programme R0–R11,
sans annuler les qualifications L0–L9. Voir le
[rapport de révision](platform-operator-revision-2026-12-31.md) et le
[rapport métier complémentaire](platform-operator-r4-r8-revision.md).
La convergence distingue code, recettes synthétiques, qualification CI et
recette humaine. Le périmètre reste exclusivement Django/Web ; les lacunes
d'autorité et de politique produit de §201.12 ne sont pas comblées par des
interfaces inventées. Aucun déploiement ni fusion dans main.


## Fabrique du produit — F0 à F9, mandat du 31 décembre 2026 à 21 h 03

**Référence normative :** [contrat Platform intégral, section 213](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md#213-contrat-normatif-de-la-fabrique-et-de-lexploitation-du-produit--31-décembre-2026) (2c3efc7). HEAD de départ #539 `3b042e56c5cea4bb038f3de3955c431743e7ce76`, #522 `0c1e126c86a42eae0a238dacb8807139b0990ceb`, main `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Les sept blobs de contrat, routes, projection et vues principales vérifiés par GitHub correspondent à la copie d'inspection. Le SHA 3b042e56 dispose de 11/12 workflows verts (CI 52999353524, 3 226 collectés Django dont 71 ignorés, 118 E2E + 2 ignorés, PostgreSQL vert) ; Security supply chain 52999353583 échoue sur Pillow. Ce n'est pas la qualification d'une future modification.

### Matrice d'ouverture F0 (à compléter par parcours et preuves)

Les états décrivent la couverture repérée, pas une réception. Le contrat §213.3 garde les définitions complètes et les frontières. Ne pas inventer de permission, de politique de publication, d'adaptateur ni de statut. Un lot avec un arbitrage ouvert n'empêche pas les autres d'avancer.

| F | Lot | Propriétaire / sources et entrée observée | État initial / travail et preuve à obtenir |
|---|---|---|---|
| F01 | F1/F6 | Accounts `accounts/web_views.py`, Authorization `platform_services.py`, `core/platform_presentation.py` | Identité opérateur, session et gate existants P1/P2. Assistance ciblée compte/sécurité non qualifiée en parcours ; droits et révocation à examiner. |
| F02 | F1/F4 | Organizations, Groups, Authorization ; `core/platform_web_views.py` opérations/détail Space et `operations/services.py` | Revue lifecycle Space existante P3/R. Gouvernance des règles communes et recours par archétype à rapprocher, pas de gestion quotidienne du Space. |
| F03 | F1 | `authorization/platform_services.py` grant_platform_role, Mandate/Role ; route Platform home | Attribution propriétaire présente, aucune route dédiée de workflow opérateur démontrée par `core/platform_web_urls.py`. Politique de délégation/autorité d'attribution à établir avant mutation. |
| F04 | F2 | Subscriptions FeatureDefinition, `subscriptions/entitlements.py`, catalogue Operations | Capacité et enforcement owners à distinguer, catalogue atelier à qualifier. Ne pas créer de feature sans enforcement. |
| F05 | F2 | `operations/subscription_views.py`, `operations/urls.py`, `subscriptions/services.py` publish/retire, `subscriptions/web_views.py` titulaire | Plan/version/bénéfices/entitlements/requirements déjà raccordés. Recherche/couverture et termes de facturation publication→titulaire à qualifier verticalement. |
| F06 | F2 | Operations review/grant/support/transitions, `subscriptions/transition_services.py` et billing | P6/L5 et R8 preuves partielles. Parcours complet de souscription, état/droits, suivi opérateur et version historique à tester sans paiement réel. |
| F07 | F3 | `interoperability/api_views.py`, `intelligence/interoperability.py`, PlatformInteroperabilityView, `templates/platform/_connections.html` | GET scope Platform vérifié. Nulle preuve de catalogue de publication distribué aux titulaires ; inventorier adaptateurs réels et distinguer configuration, autorisation d'usage/consentement. |
| F08 | F3 | `interoperability/{registry,actions,extensions,webhooks,projections}.py` | Primitives M7 présentes ; aucun registry installé passé au constructeur de projection Platform observé. Pas de fausse extension ni exécution arbitraire. |
| F09 | F4 | Opportunities, Discovery, Topics, `core/platform_curation_views.py`, `opportunities/services.py` | P5/R6 files, décisions et fusion owner. Provenance et cycle des référentiels communs à vérifier. |
| F10 | F4/F7 | `geography/{models,views,services,selectors}.py` | Géographie propriétaire présente, aucune surface Platform dédiée dans routes observées. Lieux des Spaces restent privés ; couverture territoriale et droits à définir. |
| F11 | F6/F7 | Activity/Journey/Preparation/Discovery ; `core/platform_web_views.py` investigation et `operations/product_overview.py` | Investigation bornée existante, pas de gouvernance individuelle des intentions ; cas de blocage autorisés à qualifier. |
| F12 | F4 | `requirements/domain_services.py`, `requirements/readiness.py`, `questionnaires/services.py`, Preparation | Owners présents ; aucune route Platform commune démontrée, périmètre des définitions Makolo à établir sans toucher aux pièces des tiers. |
| F13 | F4/F6 | Activity et verticales ; PlatformOperationsView, EventDecision, EventInvestigation | Modération Event et Space existante (P3), ne pas assimiler Event à Activity ni étendre implicitement aux huit métiers. |
| F14 | F6 | `operations/{occurrence_live,incident_services,queue_services,checkpoint_services,placement_services}.py`, Access/Capacity | Opérations terrain owners existantes. Supervision agrégée et diagnostic borné à qualifier, aucune mutation de file sans mandat approprié. |
| F15 | F5 | Commerce, `payments/{financial_services,financial_selectors,providers}.py` | Capacités owners présentes, pas d'autorité financière globale déduite. Arbitrage économie/rapprochement et moyens supportés avant nouvel atelier. |
| F16 | F5 | Recognition `governance_services.py`, `simulation.py`, PlatformRecognitionView | Simulation/publication/fingerprint et availability qualifiés P7/R6. Couverture catalogue et conséquences réelles à confirmer ; Loyalty/Partners Space restent propriétaires. |
| F17 | F4 | Trust `services.py`, `core/platform_trust_views.py`, `platform_trust_queue.py` | Files et décisions P4/R6, historique et litiges. Recours, audience et rétablissement selon contrats à vérifier. |
| F18 | F6 | Notifications/Conversations/Automation, `automation/{scheduler,services,subscription_deadlines}.py` | Owners existants et système observes P10. Paramétrage global et suivi à distinguer des messages/règles privées. Pas de lecture générale des conversations. |
| F19 | F4 | `presentations/{catalog,library_services,views}.py`, `sharing/{passport,document_services}.py` | Rendu et documents owners existent ; politique des modèles officiels Makolo à différencier du contenu appartenant aux utilisateurs. |
| F20 | F6 | `operations/incident_services.py`, investigation `core/platform_web_views.py` | Incidents SUPPORT et orientation ciblée existants ; owner/contrat d'une file Support persistante et délais non établis. |
| F21 | F7 | `analytics_app/{canonical,subscription_metrics,permissions,growth}.py` | Mesures Activity/Space et agrégat Subscription autorisé existants R8. Pas d'extrapolation globale ; dénominateur, couverture et autorité à établir. |
| F22 | F6 | `operations/product_overview.py`, `core/platform_system_projection.py`, vues System/Audit | R0–R11 états observés bornés et navigation qualifiés sur 3b042e56. Diagnostic et traitement réel de chaque incident à qualifier ; pas de relance générique. |
| F23 | F1/F5 | Authorization, Trust, Subscriptions, Recognition ; Platform modules | Plusieurs politiques et décisions owners déjà visibles. Raccorder workflow et audit par owner ; délégation non implicite. |
| F24 | F1/F6 | Accounts/Authorization/Trust et droits owners ; `core/platform_web_views.py` no-store, autorisation | Isolation/permissions couvertes partiellement P/L/R ; protection et procédures d'incident à préciser. Ne pas exposer information privée ni modifier droits réels. |
| F25 | F4/F7 | `promotions/{canonical_services,services}.py`, `partners/{services,management_views}.py`, `analytics_app/growth.py`, `automation/crm_services.py` | Owners présents. Déterminer exclusivement campagnes/relations Makolo, pas de reprise des opérations commerciales des Spaces. |
| F26 | Hors Platform | Django Admin, infrastructure, maintenance | Préserver frontière §213 : secrets/migrations/outils techniques, pas de CRUD de convenance. |
| F27 | Reporté | Intelligence et systèmes auxiliaires | Aucun ajout d'IA, préserver acquis et interfaces ; ne bloque pas les capacités ordinaires. |

### Exécution et réconciliation

F2 et F3 sont engagés comme tranches prioritaires distinctes. F0 demeure ouvert jusqu'au rapprochement de tous les parcours et de leurs tests. Les autres tranches seront poursuivies selon les dépendances ; F1/F4/F5/F6/F7 ne rouvrent pas des arbitrages métier non établis. F8 assemble le shell existant, non une refonte ; F9 exige qualification réellement exécutée, recette humaine, stratégie comparée de convergence avec #522 et accord avant fusion.

Seul un nouveau lot réellement qualifié entraîne publication applicative. Les sources de preuve P1–P11, L0–L9 et R0–R11 restent les rapports ci-dessus et la CI historique, sans addition de tests recouvrants. Pas de déploiement ni de fusion dans main ou #522 ; pas d'application Flutter Platform.


### Première convergence F1–F8 — 31 décembre, 21 h 29 CAT

Base exacte 3b042e56, aucune intégration dans #522/main à ce stade. Rapprochement de 69 chemins de contributions (dont atelier F8) ; `core/platform_web_views.py` réconcilié par 16 hunks non chevauchants relatifs à la base (Interopérabilité, Curation, Recognition, Journal). Les autres chemins sont les blobs exacts des candidats, sauf reconstruction unique de `static/dist/makolo.css` et correction F6 après exécution réelle. Aucun modèle, migration ou workflow ajouté/modifié, aucun Flutter Platform.

| Lot | Candidat / rapport | Réalisation qualifiée localement et reliquat |
|---|---|---|
| F1 | `b1aa56103370558fa770ca5b46fea2c6def11729` [preuve](platform-f1-autorites-operateur.md) | Mes responsabilités : mandats propres au compte et droits du resolver, état/durée/origine/historique. 15/15 SQLite. Liste globale, délégation et révocation par opérateur restent à établir selon owner ; aucune nouvelle autorité. |
| F2/F8 | `c6b11cc96625625ccb89ff04f9e231a3fbab8745` puis `e2a492f42de65fff9cdf365aa5ee2b2dca6b239c` [preuve](platform-operator-revision-2026-12-31/F2-offres-abonnements.md) | Catalogue et publication versionnée, tarifs owner, bénéfices/entitlements, parcours synthétique Profile payant et Space gratuit, droits calculés, support, cache privé et retour. 59/59 puis 25/25 SQLite. Fiche publication→usage owner complet non certifiée : en particulier #522 contient des contrôles entitlement absents de #539, à réconcilier sans duplication. Shell atelier commun reste tranche suivante. |
| F3 | `20b0e231f59e8b82fc7e8820c868e03f6240416f` [preuve](platform-f3-owner-connections-2026-12-31.md) | Connexions administratives séparées des configurations Accounts/notifications réellement déclarées, sans secret, test externe ou fausse publication. Intégrateur 55/55 SQLite en essai isolé. Catalogue distribué/consentement et politique owner/use/manage à établir ; aucune intégration Drive ou Tavily présumée active. |
| F4 | `92ddf0ded98f1f978c9f52aad89b4ffafb5d874e` [preuve](platform-operator-f4-curation-referentiels-2026-12-31.md) | Curation owner : recherche, pagination, création/revision/source, publication puis même objet visible Profile. 10/10 SQLite. Référentiels officiels, périmètre Makolo distinct des utilisateurs ; F10/F12/F19 ouverts. |
| F5 | `45eda614bddfce73478cabda7661cddeae1aa73d` [preuve](platform-f5-recognition-gouvernance.md) | Simulation owner exacte associée à la confirmation Web et au secours Admin, effet de politique vérifié sans crédit attribué fictif ; 47/47 SQLite. Préparation/pagination catalogue et finance globale selon contrats restent. |
| F6 | `9f70b55b54e48207e80d757f6eeb4418dfeac907` [preuve](platform-f6-incidents-operations-2026-12-31.md) | Registre incident owner paginé et filtré, retour précis du signal et assistance, suivi depuis création. Première convergence 190 nominaux : 184 réussis, six erreurs dues à sélection ORM de `Event.title` qui est une propriété Activity. Corrigée vers `event__activity__title` et jointure owner, ajout d'un scénario d'incident lié à Event (nom canonique) ; rejeu intégré ci-dessous. Aucun nouveau ticket/support SLA, aucun travailleur relancé. |
| F7 | `7fc0f9efb8bc58944e7cf442916b2f67c2dad79a` [preuve](platform-f7-pilotage-journal-2026-12-31.md) | Historique ciblé borné d'organisation/événement, cible et pagination, faits et permissions propriétaires : 23/23 SQLite. Pas d'agrégation globale/territoriale ni de nouveaux droits implicites. |
| F8/F9 | Suite | Shell commun des ateliers, UX responsive et accessibilité de chaque parcours, tests PG, CI exacte, recette opérateur réelle et conséquences Profile/Space. Pas de fermeture de F0–F9 à ce stade. |

Les nombres ciblés ci-dessus se rapportent aux candidats propres et se recouvrent. Les résultats de convergence suivants concernent l'union effectivement testée, pas une addition. Le contrat §213, le plan ratifié MC-1–4 du 31 décembre et l'instruction de convergence unique #522 s'appliquent : aucun ancien chantier réintroduit ; pas de fusion #539 vers main ni déploiement sans accord. Converger #539 vers #522 seulement après qualification de ses apports réels, en préservant les owners plus avancés de #522.


Le candidat [F8 atelier commun](platform-operator-f8-workshop-shell-2026-12-31.md), `7daac80aedff0fac184ed1e1393843501cf725b9` (successeur de e2a492f), raccorde les huit routes owner abonnements au shell Platform partagé, sans navigation/runtime personnel. 14/14 SQLite dans cette tranche ; autorité, URL et contrôles de confidentialité conservés. Trois hunks non chevauchants dans page.html préservent la Curation F4. Les quatre E2E nouveaux ou adaptés ont passé le contrôle de syntaxe Node, non l'exécution navigateur locale.

**Preuve de l'union finale** : vraie base SQLite synthétique neuve, migrations Django normales, check sans anomalie, makemigrations --check --dry-run aucune dérive. Première union 190 cas, 6 erreurs de projection Event.title ; corrigée et nouveau test owner Event/Activity ajouté. Rejeu 191/191 avant intégration du shell ; **191/191 tests sur l'union finale incluant le shell F8** (13,606 s hors migration, zéro échec, erreur ou ignoré), base de test détruite. Modules `core.test_platform*`, `core.test_admin_boundary`, `core.test_w8_personal_interoperability`, `interoperability.test_platform_owner_services`, `interoperability.test_z16_api`, `operations.test_platform_incident_handoffs`, `operations.tests`, `operations.test_product_overview`, `operations.test_subscription_catalog_workshop`, `operations.test_subscription_grant_queue`, `recognition.test_governance_freshness`, `recognition.test_platform`, `recognition.test_staff_config`, `subscriptions.test_f2_billing`, `subscriptions.test_s6_product_ux`, `subscriptions.test_s2_runtime`, `subscriptions.test_s3_eligibility`, `subscriptions.test_s4_validation`. Ne pas cumuler essais et rejeux. Build Web versionné réussi, CSS SHA256 `38393597f3875debf15495c28ebf94eb046ae47c89071f1dc3c33db8be581`, les autres neuf bundles identiques à leur base de construction ; lockfile inchangé. Aucun nouveau paquet, migration ou workflow. PostgreSQL, navigateur réel/CI, accessibilité visuelle, recette opérateur réelle et F9 restent requis. Aucun secret, accès externe, donnée réelle, IA, application Flutter Platform ou mise en production.

**Porte de sortie :** cette convergence ne clôt ni F0–F9 ni tous F01–F27. Les politiques manquantes sont explicites ; ne pas transformer une page, un test ciblé ou une offre publiée en preuve de distribution utilisable. Conserver les travaux #539 séparés jusqu'à qualification, puis réconcilier les apports effectifs vers #522, sans modifier main ni déclencher de déploiement.
