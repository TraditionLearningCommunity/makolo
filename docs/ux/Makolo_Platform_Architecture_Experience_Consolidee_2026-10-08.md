# Makolo Platform — Architecture & expérience opérateur consolidées
## Contrat UX, autorité, surfaces, opérations, gouvernance et système

**Date :** 2026-10-08  
**Statut :** contrat consolidé de référence pour la cible Makolo Platform ; consolidation normative Web/backend du 30 décembre 2026 en section 201 (prioritaire pour le périmètre du cycle).  
**Base runtime vérifiée :** `main@52eced16a35d779f98eb8d43bbea405fd7f7b4b0`  
**État GitHub vérifié :** PR ouverte `#501 — feat: close Moi and Nous mature surfaces` au moment de l’étude  
**Portée :** expérience opérateur interne Makolo, principalement Web/desktop responsive  
**Hors portée :** redesign de l’application Makolo Profile/Space, remplacement complet de Django Admin, nouvelle application mobile Platform  
**Promesse opérateur :** **Faire fonctionner Makolo sans contourner Makolo.**

---

# 0. Décision structurante

Makolo possède trois niveaux distincts :

```text
MAKOLO
→ expérience Profile / Space
→ vivre, découvrir, préparer, accomplir, opérer une réalité métier

MAKOLO PLATFORM
→ expérience opérateur interne
→ superviser, investiguer, gouverner, modérer et maintenir Makolo

DJANGO ADMIN
→ outil technique profond
→ inspecter / maintenir directement des objets Django lorsque cela reste justifié
```

Ils utilisent le même backend canonique.

Ils ne doivent pas devenir trois sources de vérité.

---

# 1. Platform n’est pas un Space

Invariant :

```text
Platform
≠ Space
```

Platform ne possède pas :

- Activity ;
- Occurrence ;
- Journey ;
- Access ;
- Payment ;
- Capacity ;
- Profile ;
- Space ;
- Trust ;
- Subscription ;
- Recognition ;
- Opportunity.

Ces domaines restent propriétaires de leurs vérités.

---

# 2. Platform n’est pas un acteur métier global

L’opérateur reste un Profile humain authentifié.

Conceptuellement :

```text
VIEWER / ACTOR OF PLATFORM ACTION
→ Profile humain

OPERATING CONTEXT
→ Platform

TARGET
→ Profile / Space / Activity / Payment / etc.
```

Exemple :

```text
Jean suspend Mulykap via Makolo Platform
```

La vérité d’audit doit rester :

```text
actor = Jean
target = Mulykap
action = suspend
reason = ...
```

et non :

```text
actor = Platform
```

---

# 3. Platform Context ≠ Actor Context Space

Dans Makolo utilisateur :

```text
Agir comme
→ Moi / Space
```

Dans Platform :

```text
opérateur
→ agit avec autorité platform.*
→ sur une cible explicite
```

Platform ne doit jamais utiliser un Space comme masque pour une action globale.

---

# 4. Autorité Platform existante

Le runtime courant possède déjà des Permissions globales :

```text
platform.manage
platform.trust.review

platform.subscriptions.catalog.view
platform.subscriptions.catalog.manage
platform.subscriptions.view
platform.subscriptions.manage
platform.subscriptions.grants.manage
platform.subscriptions.reviews.manage

platform.recognition.view
platform.recognition.policy.manage
platform.recognition.policy.publish
platform.recognition.economy.manage
platform.recognition.achievements.manage
platform.recognition.audit.view

opportunities.manage
opportunities.review_submissions
opportunities.sources_verify
opportunities.merge
```

Ces permissions sont une base réelle.

Platform doit les consommer.

Elle ne doit pas recréer un deuxième système RBAC.

---

# 5. Rôles existants

Le runtime possède notamment :

```text
makolo-platform-admin
opportunity-curator
```

Les personas UX sont des projections de Permission sets.

Ils ne justifient pas automatiquement de nouveaux modèles Role.

---

# 6. `is_staff` ≠ autorité Platform

Invariant majeur :

```text
Django is_staff
≠ Platform Permission
```

Les domaines Makolo doivent continuer à utiliser les contrats d’autorisation canoniques.

Django Admin peut exiger `is_staff` pour son accès technique.

Platform doit exiger les Permissions Platform appropriées.

---

# 7. `is_superuser` ≠ design produit

Un superuser peut conserver un rôle de maintenance exceptionnelle.

Mais Platform ne doit pas être conçue en supposant :

```text
tous les opérateurs = superusers
```

Les permissions fines existantes doivent rester visibles dans l’architecture.

---

# 8. Pourquoi Platform existe

Platform répond à des questions qu’un utilisateur Makolo ne doit pas avoir à traiter :

> **Est-ce que Makolo fonctionne correctement ?**

> **Quelle situation nécessite une intervention opérateur ?**

> **Pourquoi cette personne / ce Space rencontre-t-il ce problème ?**

> **Quelle vérité propriétaire dois-je inspecter ?**

> **Ai-je l’autorité d’intervenir ?**

> **Quelle action est sûre et auditée ?**

> **Le système s’est-il réellement rétabli ?**

---

# 9. Platform ≠ application utilisateur

Les objectifs diffèrent.

Makolo Profile/Space optimise :

```text
accomplissement humain
+
réduction de friction
+
action réelle
```

Platform optimise :

```text
diagnostic
+
gouvernance
+
intégrité
+
récupération
+
contrôle explicable
```

---

# 10. Platform ≠ Django Admin

Django Admin pense naturellement :

```text
App
→ Model
→ Row
→ Field
→ CRUD
```

Platform pense :

```text
Situation opérateur
→ comprendre
→ relier les réalités
→ vérifier authority
→ agir via owner
→ vérifier la conséquence
→ audit
```

---

# 11. Platform ≠ ERP interne générique

Platform ne doit pas devenir :

- task manager ;
- Jira clone ;
- CRM interne ;
- BI générique ;
- SIEM complet ;
- observability SaaS clone ;
- CMS ;
- data warehouse UI ;
- shell de tous les modèles Django.

---

# 12. Platform est capability-driven

Le runtime possède déjà :

```text
GET platform/capabilities
```

avec des modules calculés selon Permissions.

Cette idée doit devenir le socle du shell :

```text
permission
→ capability
→ module visible
```

et non :

```text
menu complet
→ 403 après clic
```

---

# 13. Modules réellement démontrés dans le runtime

La projection Platform courante expose ou relie déjà :

```text
operations
trust_review
subscriptions
recognition_governance
opportunity_curation
interoperability
```

Ce sont les premières briques de la Platform cible.

---

# 14. Frontière de portée

Le payload courant affirme :

```text
space_modules_included = false
personal_modules_included = false
```

Cet invariant est important :

```text
Platform
≠ agrégation de tous les menus Space + Personal
```

---

# 15. Shell cible

Makolo Platform doit avoir un shell distinct.

Candidate :

```text
┌──────────────────────────────────────────────────────────────┐
│ Makolo Platform     Recherche opérateur        [Operator]    │
├───────────────┬──────────────────────────────────────────────┤
│ Vue d’ensemble│                                              │
│ Investiguer   │                 CONTENT                      │
│ Opérations    │                                              │
│ Confiance     │                                              │
│ Curation      │                                              │
│ Gouvernance   │                                              │
│ Système       │                                              │
└───────────────┴──────────────────────────────────────────────┘
```

Les items invisibles par Permission disparaissent.

---

# 16. Navigation candidate

## Vue d’ensemble

Question :

> **Qu’est-ce qui mérite l’attention de la plateforme ?**

## Investiguer

Question :

> **Que se passe-t-il réellement pour cette personne, ce Space ou cette opération ?**

## Opérations

Question :

> **Quel incident, backlog, worker ou problème opérationnel faut-il traiter ?**

## Confiance

Question :

> **Quelle vérification, plainte, preuve ou dispute doit être revue ?**

## Curation

Question :

> **Quelle connaissance ou possibilité doit être revue, sourcée ou réconciliée ?**

## Gouvernance

Question :

> **Quelles politiques, abonnements, droits contractuels ou économies doivent être administrés ?**

## Système

Question :

> **Les mécanismes techniques de Makolo fonctionnent-ils et sont-ils correctement connectés ?**

Ces catégories sont Presentation.

Elles ne créent aucun bounded context.

---

# 17. Pourquoi pas `Maintenant`

Platform peut avoir une vue d’attention actuelle.

Mais elle ne doit pas réutiliser automatiquement le mot `Maintenant` comme si l’opérateur se trouvait dans le shell Makolo utilisateur.

La distinction cognitive doit être visible.

---

# 18. Pourquoi pas Makolo Mark central

Le Makolo Mark appartient à l’expérience d’intake/orchestration Profile/Space.

Platform peut avoir :

- recherche ;
- commande opérateur ;
- assistance ;
- outils contextualisés.

Mais il ne doit pas avoir un Mark central uniquement pour conserver la symétrie visuelle.

---

# 19. Identité visuelle

Décision :

> **Platform doit être immédiatement identifiable comme hors de l’expérience Makolo utilisateur.**

Base :

```text
#0F172A
→ fond principal sombre

#2B176E
→ surfaces / profondeur violette

#5232DB
→ action / focus

#FF704D
→ attention forte lorsque sémantiquement correcte

#FAF7F5
→ texte / surfaces claires ponctuelles
```

---

# 20. Noir + violet

L’idée noir + violet est retenue comme direction cognitive.

Mais :

```text
dark
≠ cyberpunk
≠ terminal hacker
≠ décor technologique
```

Le but est :

```text
institutionnel
+
concentré
+
opérationnel
+
distinct
```

---

# 21. Continuité de marque

Platform reste Makolo.

Conserver :

- Makolo Mark officiel ;
- typographie / langage Makolo ;
- violet canonique ;
- qualité de motion ;
- accessibilité.

Mais afficher explicitement :

```text
Makolo Platform
```

pour éviter la confusion.

---

# 22. Le Mark devient marque, pas action

Dans Platform :

```text
Makolo Mark
→ identité de marque
```

Dans Makolo utilisateur :

```text
Makolo Mark
→ identité + action centrale
```

Ne pas confondre ces rôles.

---

# 23. Densité

Platform peut être plus dense que Makolo.

Mais :

```text
professionnel
≠ tout afficher
```

Densité candidate :

```text
Vue d’ensemble   moyenne-élevée
Investiguer      élevée structurée
Opérations       élevée
Confiance        moyenne-élevée
Curation         élevée structurée
Gouvernance      élevée structurée
Système          élevée / technique
```

---

# 24. Progressive disclosure

N1 explique :

- état ;
- queue ;
- problème ;
- cible ;
- prochaine action.

N2 explique :

- contexte ;
- owners ;
- relations ;
- preuves ;
- historique.

N3 peut exposer :

- IDs ;
- payloads sûrs ;
- before/after ;
- logs ;
- détails techniques.

---

# 25. Vue d’ensemble

La Vue d’ensemble est le point d’entrée Platform.

Elle ne doit pas être un dashboard vanity.

Elle doit répondre :

```text
CRITIQUE
→ qu’est-ce qui peut casser l’action réelle ?

À TRAITER
→ quelles files attendent une décision ?

SYSTÈME
→ quels mécanismes sont dégradés ?

RÉCEMMENT
→ quelles interventions significatives ont eu lieu ?
```

---

# 26. Runtime Operations Overview

Le runtime actuel possède déjà :

```text
health
metrics
signals
organization_queue
incidents
workers
recent_audit
```

C’est une excellente fondation de Vue d’ensemble.

---

# 27. Signals-first

Préférer :

> **Un worker déclaré actif n’émet plus de heartbeat.**

à :

```text
stale_workers = 1
```

La métrique reste en support.

---

# 28. Health

Le runtime dérive actuellement :

```text
healthy
degraded
critical
```

Platform peut utiliser cette synthèse.

Elle ne doit pas devenir un score opaque.

---

# 29. Santé globale ≠ vérité de tous les domaines

`healthy` signifie seulement :

```text
aucun signal critique/haut selon la couverture actuelle
```

Pas :

```text
tout Makolo fonctionne parfaitement
```

Coverage doit rester compréhensible.

---

# 30. Files opératoires actuelles

Le runtime sait déjà signaler notamment :

- incidents critiques ;
- webhooks de paiement invalides ;
- webhooks bloqués ;
- taux d’échec paiement ;
- paiements bloqués ;
- remboursements échoués ;
- scans rejetés / invalides ;
- automation failures ;
- CRM actions en retard ;
- notification deliveries en échec ;
- backlog notifications ;
- workers sans heartbeat ;
- organisations à vérifier.

Ces signaux doivent être réutilisés.

---

# 31. Investiguer

`Investiguer` est la surface qui manque le plus aujourd’hui comme expérience unifiée.

Elle répond :

> **Je connais une personne, un Space, une référence ou un problème : montre-moi la réalité reliée sans me faire naviguer modèle par modèle.**

---

# 32. Investiguer ≠ nouveau domaine

L’unité UX est une **Investigation operator projection**.

Pas de modèle `Investigation` obligatoire.

Elle peut être éphémère.

---

# 33. Search Platform

Recherche globale opérateur candidate :

```text
Profile
Space
Activity
Occurrence
Journey
Dossier
Order
Payment
Access
Trust case
Subscription
Opportunity
Incident
...
```

uniquement si les owners possèdent un selector sûr.

---

# 34. Search Platform ≠ Search Makolo

La Search Platform :

- est interne ;
- peut utiliser des identifiants techniques en profondeur ;
- a des permissions globales spécifiques ;
- peut diagnostiquer.

Elle ne doit pas être réutilisée directement comme Search utilisateur.

---

# 35. PII dans Search

Rechercher par PII ne doit être possible que si :

- cas réel ;
- permission adaptée ;
- journalisation appropriée ;
- affichage minimal.

Ne jamais exposer des listes de PII par défaut.

---

# 36. Investigation bundle

Une investigation peut composer :

```text
TARGET
→ Profile / Space / Activity / ...

RELATIONS
→ owners liés

CURRENT STATE
→ état owner-backed

RECENT SIGNIFICANT EVENTS
→ audit / domain history

RISKS
→ incidents / trust / payment / sync

AVAILABLE ACTIONS
→ owner services only
```

---

# 37. No giant JSON first

Le détail opérateur commence par le sens.

Le raw payload est profondeur technique.

---

# 38. No arbitrary edit

Depuis Investiguer :

```text
modifier directement status = X
```

est interdit si un service métier existe.

Toujours préférer :

```text
action nommée
→ validation
→ service owner
→ audit
```

---

# 39. Profile investigation

Peut permettre de comprendre :

- identité minimale nécessaire ;
- subscriptions ;
- Journeys visibles selon authority Platform réelle ;
- Trust cases ;
- Access concernés ;
- incidents ;
- relations utiles au cas.

Il ne devient pas une page “voir toute la vie de cette personne”.

---

# 40. Space investigation

Peut composer :

- identité ;
- lifecycle ;
- Trust ;
- Subscription ;
- Activities ;
- incidents ;
- moderation ;
- platform interoperability ;
- permissions pertinentes ;
- recent operator actions.

---

# 41. Activity investigation

Peut composer :

- owner Space ;
- Occurrences ;
- Access/Capacity ;
- Payments/Commerce ;
- Operations incidents ;
- visibility/moderation ;
- related Journey counts si autorisés.

---

# 42. Payment investigation

Doit préserver :

```text
Payment
≠ Order
≠ fulfillment
```

Ne pas afficher un paiement réussi comme succès métier final.

---

# 43. Access investigation

Préserver :

```text
Access
≠ AccessCredential
≠ AccessUse
```

Ne jamais exposer un secret credential complet dans une vue générale.

---

# 44. Opérations

Le runtime possède déjà un vrai Operations Center backend.

Il couvre notamment :

```text
overview
organizations
organization lifecycle decisions
events
event moderation
incidents
moderation cases
worker health
audit
```

Platform doit l’absorber visuellement.

---

# 45. Operations ne devient pas tout Platform

`platform.manage` est actuellement large.

Mais conceptuellement :

```text
Operations
≠ Trust Review
≠ Subscription Governance
≠ Recognition Governance
≠ Opportunity Curation
```

La Platform les compose sans les fusionner.

---

# 46. Incidents

Incident N1 :

- titre ;
- sévérité ;
- état ;
- owner/context ;
- âge ;
- assignee ;
- prochain geste.

N2 :

- symptômes ;
- impacts ;
- timeline ;
- relations ;
- resolution ;
- audit.

---

# 47. Incident ≠ ticket support générique

`OperationsIncident` est un owner technique/opérationnel.

Il ne doit pas devenir automatiquement un modèle SupportCase universel.

---

# 48. Organisation lifecycle

Actions réelles déjà présentes :

```text
suspend
archive
restore
```

via services owner.

Platform doit exiger :

- cible ;
- conséquence ;
- reason ;
- confirmation ;
- audit.

---

# 49. Modération Event

Actions actuelles :

```text
unlist
private
cancel
restore_public
```

Le contrat Platform doit les présenter avec leur conséquence réelle.

---

# 50. Reason obligatoire

Le runtime exige déjà une justification pour plusieurs actions Operations.

Cette règle devient un invariant Platform :

```text
action opérateur à forte conséquence
→ reason obligatoire
```

---

# 51. Before / After

Les mutations critiques doivent présenter, lorsque utile :

```text
AVANT
→ état connu

ACTION
→ conséquence

APRÈS
→ résultat confirmé
```

Le backend audit existe déjà pour certaines actions.

---

# 52. Worker Health

Worker health est une surface technique légitime de Platform.

Afficher :

- worker ;
- instance ;
- state ;
- last seen ;
- last cycle ;
- erreur bornée ;
- stale.

Pas de log infini en racine.

---

# 53. Payments health

Operations peut synthétiser :

- failure rate ;
- stale pending ;
- invalid webhooks ;
- stuck webhooks ;
- failed refunds.

Mais Payment reste owner des opérations financières spécifiques.

---

# 54. Scanner health

Operations peut montrer des tendances :

- rejected ;
- duplicate ;
- invalid ;
- wrong context.

Un Scan rejeté n’est pas automatiquement fraude.

---

# 55. Automation health

Operations peut montrer :

- failed runs ;
- overdue runs ;
- backlog.

La configuration métier Automation reste son owner.

---

# 56. Notification delivery health

Platform peut montrer :

- failed deliveries ;
- overdue deliveries ;
- provider/config state safe.

Ne jamais afficher secrets/provider credentials.

---

# 57. Confiance

Le runtime possède déjà une file Platform Trust.

Elle compose :

```text
verification claims
reports
disputes
proof review / revoke
evidence access
```

---

# 58. Trust Review ≠ Space Trust

Space Trust console :

```text
acteur Space
→ gérer sa propre Trust
```

Platform Trust :

```text
opérateur global
→ revoir / décider selon platform.trust.review
```

Ne pas fusionner.

---

# 59. Verification queue

N1 :

- sujet ;
- claim type ;
- requested_at ;
- status ;
- risk/context minimal.

N2 :

- evidence protégée ;
- historique ;
- requester ;
- subject ;
- décisions possibles.

---

# 60. Evidence

Le runtime protège déjà Evidence par Permission et `private, no-store`.

Platform doit conserver :

```text
Evidence
→ ouverture explicite
→ no-store
→ aucun preview public
```

---

# 61. Reports

Report N1 :

- category ;
- subject/context ;
- age ;
- status ;
- assignment.

N2 :

- description ;
- evidence ;
- parties ;
- owner facts ;
- resolution actions.

---

# 62. Disputes

Une dispute doit rendre visibles :

- parties ;
- sujet ;
- état ;
- demandes d’information ;
- décision ;
- remedy ;
- audit.

Sans score automatique de culpabilité.

---

# 63. Trust decision

Les actions actuelles incluent :

```text
review
verify
reject
revoke
triage
investigate
resolve
dismiss
open dispute
request info
decide
close
```

Le langage Platform doit rester humain et conséquence-first.

---

# 64. Curation

Le runtime possède déjà une expérience staff Opportunity.

Elle couvre :

```text
dashboard
create
submission review
detail
revision
publish revision
source create
source check
lifecycle
merge
```

---

# 65. Opportunity Curation

Question :

> **Quelle possibilité mérite d’être admise, corrigée, sourcée, fusionnée ou publiée ?**

---

# 66. Curation ≠ Discover

Discover montre des Possibilités aux utilisateurs.

Curation gouverne ce qui peut devenir une possibilité fiable.

---

# 67. Source ≠ vérité

Une source vérifiée reste une source.

La curation doit conserver :

```text
source
observation
interpretation
admission
```

comme concepts distincts.

---

# 68. Merge

Fusionner deux Opportunities est une action à forte conséquence.

Platform doit présenter :

- survivant ;
- doublon ;
- données affectées ;
- redirections/handoffs si owner ;
- confirmation.

---

# 69. Mayele et curation

Mayele possède sa propre architecture de connaissance.

Platform pourra éventuellement exposer des opérations Mayele lorsque le runtime les démontre.

Ne pas inventer aujourd’hui :

```text
Knowledge Admin
AI Control Center
Agent Fleet
```

sans owner actuel.

---

# 70. Gouvernance

Gouvernance regroupe des politiques et capacités globales existantes.

Premiers domaines démontrés :

```text
Subscriptions
Recognition
```

---

# 71. Subscriptions

Le runtime distingue déjà :

```text
catalog view/manage
subscription view/manage
grants manage
reviews manage
```

Platform doit préserver cette granularité.

---

# 72. Subscription ≠ Payment

Une Subscription peut avoir une dimension billing.

Mais :

```text
Subscription
≠ Payment
```

Platform doit conserver la séparation.

---

# 73. Entitlement ≠ Permission

Invariant :

```text
Entitlement
→ capacité contractuelle

Permission
→ autorité d’action
```

Platform ne doit jamais les fusionner.

---

# 74. Entitlement Grant

Le runtime précise que Grant detail est une préoccupation interne Platform.

C’est un excellent candidat Platform.

Pas un écran utilisateur Makolo générique.

---

# 75. Subscription reviews

Les transitions et Requirement assessments doivent être présentés comme workflow owner.

Pas comme édition brute de lignes.

---

# 76. Recognition Governance

Une partie importante de Recognition est actuellement administrée via Django Admin.

Elle utilise déjà les Permissions Platform.

C’est le principal candidat de migration progressive vers Platform.

---

# 77. Recognition policy workflow

Le runtime a déjà :

```text
DRAFT
SIMULATED
SCHEDULED
ACTIVE
SUPERSEDED
```

et des actions :

```text
simulate
publish / schedule
```

Platform doit représenter ce workflow explicitement.

---

# 78. Recognition simulation

Simulation N2 :

- policy ;
- fenêtre ;
- projected credits ;
- signals ;
- matches ;
- comparaison ;
- warnings.

La simulation ne doit pas être confondue avec publication.

---

# 79. Recognition publish

Publication est à haute conséquence.

Elle doit présenter :

- policy/version ;
- effective boundary ;
- policy actuellement active ;
- impact simulé ;
- confirmation ;
- audit.

---

# 80. Recognition audit

Les Signals, Ledgers, Evaluations et Grants sont plutôt des profondeurs audit.

Pas des objets de navigation primaire.

---

# 81. Achievements

AchievementDefinition est Platform governance.

Mais :

```text
Achievement
≠ credit balance
```

Le runtime le teste déjà.

---

# 82. Rewards / economy

RewardDefinition et économie Recognition doivent rester séparées des Payments.

Une récompense n’est pas un remboursement ou une monnaie bancaire.

---

# 83. Interopérabilité

Le runtime possède :

```text
PlatformInteroperabilityAPIView
```

avec connections Platform `manageable=true`.

---

# 84. Interop Platform ≠ Space Interop

Les contexts sont séparés :

```text
personal
space
platform
```

La Platform doit préserver cette frontière.

---

# 85. Connections

Une connexion Platform peut représenter un provider/connecteur global.

Afficher :

- identité ;
- état ;
- capabilities ;
- configuration status ;
- dernière vérification utile.

Ne jamais exposer :

- secret ;
- token ;
- clé complète.

---

# 86. Système

Système regroupe les capacités techniques qui ne sont pas un workflow métier utilisateur.

Candidate :

```text
Health / Readiness
Workers
Domain Events
Background queues
Interop
Runtime capability states
Audit technique
```

---

# 87. Health / Readiness

Les endpoints `/health` et `/readiness` peuvent nourrir Platform.

Ils ne doivent pas être confondus avec Readiness métier.

---

# 88. Runtime Readiness ≠ domain Readiness

Invariant :

```text
server readiness
≠ Journey Readiness
```

Le mot visible peut être :

```text
État du runtime
```

pour éviter l’ambiguïté.

---

# 89. Domain Events

Django Admin expose aujourd’hui :

```text
DomainEventOutbox
DomainEventConsumption
```

en lecture, avec requeue ciblé des failed events.

Platform peut à terme fournir une surface système mieux contextualisée.

---

# 90. Requeue Domain Event

Cette action est technique et risquée.

Si déplacée dans Platform :

- montrer idempotency key ;
- consumer ;
- attempts ;
- dernière erreur ;
- cible owner ;
- raison opérateur ;
- confirmation.

Sinon, elle peut rester Django Admin.

---

# 91. Système ≠ secrets

Platform ne doit jamais être un viewer `.env`.

Elle peut afficher :

```text
configured
missing
healthy
degraded
```

Pas la valeur sensible.

---

# 92. Système ≠ hébergeur

PythonAnywhere reste actuellement un environnement bêta.

Platform ne doit pas hardcoder un provider d’hébergement.

---

# 93. Configuration

Une configuration Platform n’est exposée que si :

- owner clair ;
- mutation sûre ;
- validation ;
- Permission ;
- audit.

Sinon :

→ Django Admin ou environnement opérateur.

---

# 94. Recherche opérateur globale

Le header peut fournir une recherche globale.

Elle doit être permission-first.

Résultats possibles :

```text
Spaces
Profiles
Activities
Occurrences
Journeys
Payments
Incidents
Trust cases
Subscriptions
Opportunities
```

selon owners démontrés.

---

# 95. Pas de Search brute DB

La Search ne doit pas :

```text
SELECT * across all models
```

ou indexer des secrets.

---

# 96. Raccourcis clavier

Platform desktop peut privilégier :

- `/` ou raccourci Search ;
- navigation results ;
- shortcuts de queue ;
- retour focus.

Le mapping exact reste à valider.

---

# 97. Actions bulk

Bulk est permis seulement quand :

- owner possède une opération bulk sûre ;
- prévisualisation ;
- count exact ;
- scope clair ;
- confirmation ;
- audit.

---

# 98. Bulk delete

Pas de bulk delete générique Platform.

---

# 99. Actions destructives

Doivent être :

- nommées ;
- ciblées ;
- motivées ;
- confirmées ;
- auditables ;
- réversibles lorsque le domaine le permet.

---

# 100. Undo

Ne pas inventer un Undo si le domaine ne peut pas annuler réellement.

---

# 101. Feedback

Exemples :

```text
Space suspendu.
Raison enregistrée.

Policy planifiée pour la prochaine frontière Recognition.

Signalement passé en investigation.

Connexion revalidée.
```

Pas :

```text
Success
```

---

# 102. Erreurs

Une erreur opérateur doit répondre :

1. qu’est-ce qui a échoué ?
2. l’action a-t-elle été appliquée ?
3. l’état connu actuel ?
4. que faire ensuite ?
5. existe-t-il un audit / incident ?

---

# 103. Concurrence

Les mutations à forte conséquence doivent anticiper :

- stale form ;
- state changed ;
- double decision ;
- double publish ;
- double refund ;
- concurrent moderator.

Le owner décide du verrouillage/idempotence.

---

# 104. Freshness

Platform doit montrer la fraîcheur quand elle compte.

Particulièrement :

- worker health ;
- payment state ;
- incident ;
- queue ;
- connection ;
- runtime health.

---

# 105. Offline

Platform est **online-authoritative**.

Elle ne doit pas promettre un mode offline opérationnel comparable à Flutter Makolo.

---

# 106. Cached read

Un snapshot de lecture peut être conservé techniquement.

Mais :

```text
stale cached Platform data
≠ autorité actuelle
```

Toutes les mutations sont revalidées à distance.

---

# 107. Local-first Makolo ≠ Platform offline

L’architecture local-first de l’application installée ne doit pas être appliquée aveuglément à Platform.

Platform peut être web-first et connectée.

---

# 108. Web-first

Recommandation :

```text
Platform v1
→ Web/desktop responsive
```

Pourquoi :

- opérations denses ;
- tables ;
- preuves ;
- comparaison ;
- audit ;
- multi-pane ;
- clavier.

---

# 109. Pas d’app Flutter Platform maintenant

Le runtime mobile contient des répertoires `platform/*` pour des **device platform capabilities** :

- Location ;
- Camera ;
- Scanner ;
- Files ;
- Sharing ;
- Biometrics.

Cela n’a rien à voir avec Makolo Platform opérateur.

Invariant de vocabulaire :

```text
mobile platform capability layer
≠ Makolo Platform product
```

---

# 110. Responsive

Platform doit fonctionner sur :

```text
Medium
Wide
Very Wide
```

Compact peut supporter :

- consultation ;
- triage ;
- actions simples sûres.

Il ne doit pas forcer toutes les opérations denses sur téléphone.

---

# 111. Layout Wide

Candidate :

```text
RAIL       220–260
LIST       360–440
FOCUS      flex
```

3 panes seulement si les trois rôles cognitifs existent.

---

# 112. Compact

Candidate :

```text
top app bar
drawer / compact rail
single pane
sticky contextual actions
```

---

# 113. No dashboard drift

Wide ne doit pas devenir une mosaïque de 24 widgets.

---

# 114. Tables

Platform peut utiliser davantage de tables que Makolo utilisateur.

Mais une table doit répondre à un travail réel :

- comparer ;
- trier ;
- filtrer ;
- décider.

---

# 115. Inspector

Un Inspector technique peut exister en N3.

Il peut montrer :

- ID ;
- owner ;
- timestamps ;
- before/after ;
- safe metadata ;
- links.

Pas secrets.

---

# 116. Environment indicator

Platform devrait pouvoir rendre visible l’environnement **lorsque le runtime le sait de manière sûre**.

But :

éviter une action opérateur dans le mauvais environnement.

Ne pas hardcoder de nom d’environnement.

---

# 117. Production protection

Lorsqu’une vraie production existera, les actions sensibles peuvent avoir une friction visuelle plus forte.

Le contrat n’invente pas aujourd’hui de production finale.

PythonAnywhere reste bêta/test selon le runbook courant.

---

# 118. Audit

Platform doit considérer l’audit comme une conséquence native des actions à risque.

---

# 119. Audit ≠ Historique utilisateur

Audit Platform répond :

```text
qui a fait quoi
sur quelle cible
quand
pourquoi
avant/après
```

Historique Makolo répond à une expérience humaine passée.

---

# 120. OperationsAuditLog

Le runtime possède déjà :

```text
actor
action
target_type
target_id
summary
before
after
metadata
created_at
```

C’est une bonne base pour les actions Operations.

---

# 121. Audit cross-domain

Les domaines possèdent aussi leurs traces.

Platform ne doit pas recopier tout dans `OperationsAuditLog`.

Une vue d’audit peut fédérer.

---

# 122. Private notes

Les notes opérateur privées doivent rester :

- permissionnées ;
- non publiques ;
- non renvoyées aux utilisateurs sauf contrat explicite ;
- minimales.

---

# 123. Support

Le besoin de Support est réel.

Mais le runtime inspecté ne démontre pas un bounded context `SupportCase` universel.

Donc Platform v1 doit supporter :

```text
investigation
+
handoff owner
+
incident si besoin
```

sans inventer un nouveau ticketing système.

---

# 124. Future SupportCase

Créer un SupportCase seulement si un besoin irréductible apparaît :

- assignation ;
- SLA ;
- conversation support ;
- statut ;
- escalade ;
- historique propre.

Pas uniquement parce que Platform a une page Support.

---

# 125. Sécurité

MUST :

- canonical Permissions ;
- CSRF ;
- sessions sûres ;
- no-store pour données sensibles appropriées ;
- IDOR tests ;
- audit ;
- reason sur actions fortes ;
- revalidation avant mutation ;
- aucune exposition de secrets ;
- PII minimale.

---

# 126. Impersonation

Platform ne doit pas permettre une impersonation silencieuse.

Si une capacité future d’assistance “voir comme” devient nécessaire :

- explicitement séparée ;
- read-only par défaut ;
- très auditée ;
- bannière persistante ;
- aucune mutation comme l’utilisateur sans contrat fort.

Elle n’est pas requise par le runtime actuel.

---

# 127. Passwords

Platform ne doit jamais permettre de lire un mot de passe.

Les opérations compte utilisent les services d’auth adaptés.

---

# 128. AccessCredential

Ne jamais afficher un token/QR complet en vue générale.

---

# 129. Provider secrets

Ne jamais afficher :

- OAuth secret ;
- webhook secret ;
- API key ;
- private key ;
- token complet.

---

# 130. Evidence Trust

Evidence est sensible.

Accès explicite, tracé et permissionné.

---

# 131. Logs

Les logs Platform doivent être filtrés de PII inutile.

Le runbook impose déjà cette direction.

---

# 132. Observability

Platform peut représenter l’état d’observabilité.

Elle ne doit pas devenir le stockage primaire des logs.

---

# 133. External observability provider

Aucun SaaS n’est imposé.

Platform doit rester provider-neutral.

---

# 134. Navigation capability-driven

Exemple :

```text
User A
platform.manage
→ Vue d’ensemble
→ Investiguer
→ Opérations
→ Système
→ Interop

User B
platform.trust.review
→ Confiance

User C
Opportunity curator
→ Curation
```

Pas de pages interdites visibles inutilement.

---

# 135. Cross-capability operator

Une personne avec plusieurs permissions peut voir plusieurs modules dans le même shell.

Pas plusieurs apps.

---

# 136. Platform Admin

`makolo-platform-admin` est le rôle global actuel.

Il ne doit pas devenir un raccourci vers `is_superuser`.

---

# 137. Opportunity Curator

`opportunity-curator` est spécialisé.

Il doit pouvoir utiliser Platform sans accéder aux Operations globales.

---

# 138. Subscription operators

Les Permissions existantes permettent de créer des responsabilités Platform plus fines sans changer le modèle d’autorité.

---

# 139. Recognition operators

Même principe :

- view ;
- policy manage ;
- publish ;
- economy ;
- achievements ;
- audit.

---

# 140. Trust reviewer

`platform.trust.review` reste séparé du platform admin général.

---

# 141. Capabilities endpoint

La Platform Web doit pouvoir s’amorcer à partir de la projection de capabilities.

Le client ne hardcode pas tous les modules comme disponibles.

---

# 142. Current gap — capabilities

`PlatformCapabilitiesAPIView` ne donne actuellement des liens explicites qu’à certains modules.

La cible devrait progressivement fournir des handoffs cohérents, sans transformer l’API en route registry universelle.

---

# 143. Current gap — shell

Il n’existe pas de shell Platform Web consolidé démontré.

Les expériences sont dispersées :

- `/operations/...`
- `/trust/staff/...`
- `/opportunities/staff/...`
- Django Admin ;
- API Platform.

Le chantier doit d’abord les unifier visuellement et cognitivement.

---

# 144. Current gap — Recognition

Recognition Governance dépend encore fortement du Django Admin.

C’est acceptable comme runtime actuel.

C’est une dette UX Platform à réduire.

---

# 145. Current gap — Subscriptions

Les Permissions et owners sont riches.

L’expérience Platform doit composer catalogue, subscriptions, reviews et grants sans exposer les modèles bruts.

---

# 146. Current gap — Investigation

Aucune surface transverse d’investigation complète n’a été démontrée.

C’est une capacité Platform importante.

---

# 147. Current gap — Search

La Search opérateur globale n’est pas démontrée.

Elle doit être owner-federated et permission-safe.

---

# 148. Current gap — Audit federation

Operations possède son Audit Log.

Recognition / Subscription / Trust possèdent d’autres vérités.

Une vue fédérée peut être utile sans créer un nouveau propriétaire.

---

# 149. Current gap — UX consistency

Les staff views actuelles sont des expériences domain-locales.

Platform doit fournir :

- shell ;
- breadcrumbs ;
- global search ;
- permissions ;
- tables ;
- confirmations ;
- audit ;
- deep links ;
- visual language.

---

# 150. Current gap — Django Admin dependence

Certains workflows réels sont encore portés par Django Admin.

Ils doivent être classés :

```text
KEEP IN ADMIN
MIGRATE TO PLATFORM
DUAL DURING TRANSITION
REMOVE / DISALLOW
```

Le document frontière associé fixe cette matrice.

---

# 151. Surface Golden — Platform Overview

```text
Makolo Platform

État
Dégradé

À traiter
Worker Observer sans heartbeat          CRITIQUE
3 webhooks paiement non traités         ÉLEVÉ
2 organisations en attente              MOYEN

Incidents
2 ouverts

Système
Observer       Dégradé
Automation     Stable
Notifications  Stable

Récent
Jean a suspendu Space X · motif…
```

---

# 152. Golden — Investigation Space

```text
Mulykap

État
Actif

Confiance
Vérifié

Subscription
Active

Activités
8

Incidents
1 ouvert

Interventions Platform
Suspension levée · 4 oct.

[Ouvrir Trust] [Ouvrir Operations]
```

---

# 153. Golden — Trust Queue

```text
Confiance

Vérifications
12 à revoir

Signalements
4 ouverts

Disputes
2 actives

Sélection
Space X
Vérification identité
Demandée il y a 2 h
```

---

# 154. Golden — Recognition Publish

```text
Policy network-utility v3

État
Simulée

Simulation 30 jours
Signals: ...
Projected credits: ...

Activation prévue
Prochaine frontière Recognition

[Planifier la publication]
```

---

# 155. Golden — Opportunity merge

```text
Fusionner

Conserver
Opportunity A

Fusionner depuis
Opportunity B

Sources
...

Conséquences
...

[Confirmer la fusion]
```

---

# 156. Golden — Worker Health

```text
Workers

Observer
instance default
Dernier heartbeat · 37 s
Healthy

Resolver
instance default
Dernier heartbeat · 4 min
Stale
```

---

# 157. Golden — Platform limited role

Opportunity curator voit :

```text
Makolo Platform
Curation
```

et ne voit pas :

```text
Operations
Trust
Recognition
Subscriptions
```

sans Permission.

---

# 158. Golden — High consequence

```text
Suspendre Mulykap

Conséquence
Le Space ne pourra plus opérer normalement.

Raison *
[____________________________]

[Annuler] [Suspendre le Space]
```

---

# 159. États UX Platform

```text
loading
content
empty
no_permission
partial
stale
degraded
critical
action_pending
action_failed
action_confirmed
conflict
```

---

# 160. Empty

Une queue vide doit être calme :

```text
Aucune vérification en attente.
```

Pas de métrique marketing.

---

# 161. No permission

```text
Vous n’avez pas l’autorité Platform requise pour cette surface.
```

Ne pas révéler counts/détails.

---

# 162. Conflict

Si l’objet a changé :

```text
Cette réalité a changé depuis son ouverture.
Actualisez avant de décider.
```

---

# 163. Stale

Affichage explicite de la dernière actualisation lorsque nécessaire.

---

# 164. Degrade locally

Une panne Trust n’empêche pas Operations si indépendante.

---

# 165. Accessibility

MUST :

- clavier complet ;
- focus visible ;
- tables accessibles ;
- headings structurés ;
- modals/confirmations correctement annoncés ;
- contrastes élevés ;
- couleurs non exclusives ;
- text scale ;
- Reduce Motion ;
- densité configurable si nécessaire.

---

# 166. Data density

L’utilisateur opérateur peut préférer une densité élevée.

Mais le produit doit conserver :

- lisibilité ;
- hiérarchie ;
- erreurs locales ;
- no accidental click.

---

# 167. Destructive action affordance

Les actions destructives ne doivent pas être icon-only.

---

# 168. Mobile narrow screen

Sur petit écran :

- consultation ;
- triage ;
- acknowledgement ;
- petites actions sûres.

Pour workflows denses :

- préserver possibilité ;
- ne pas tronquer irréversiblement ;
- guider vers un viewport plus adapté si nécessaire.

---

# 169. Visual distinction from Makolo

Recognition test :

en 500 ms, un utilisateur doit savoir :

```text
je suis dans Makolo Platform
≠ Makolo Profile
≠ Makolo Space
```

---

# 170. Visual distinction from Django Admin

Platform doit être reconnaissable comme un produit Makolo :

- navigation par travail opérateur ;
- contexte humain ;
- actions owner-backed ;
- design system Makolo.

Django Admin garde son apparence technique ou une customisation minimale.

---

# 171. Pas besoin de rethémer Django Admin en Platform

Retoucher l’Admin pour le faire ressembler à Platform serait dangereux :

- confusion de responsabilité ;
- faux sentiment de workflow sûr ;
- CRUD direct restant derrière le thème.

---

# 172. Entrée vers Django Admin

Platform peut fournir un lien `Administration technique` seulement aux personnes autorisées.

Il doit être explicitement séparé.

---

# 173. Sortie vers Makolo

Un opérateur qui possède aussi un compte Makolo peut avoir :

```text
Retour à Makolo
```

sans transporter automatiquement une cible Platform dans le contexte utilisateur.

---

# 174. Deep links

Un deep link Platform doit :

- exiger authentification ;
- exiger Platform Permission ;
- résoudre la cible ;
- ne pas fuiter par 403 différencié si cela est sensible.

---

# 175. Session

Platform peut partager l’auth de Makolo.

Elle ne doit pas partager implicitement l’Actor Context Space courant comme autorité Platform.

---

# 176. CSRF / mutations

Toutes les mutations Web suivent les protections Django appropriées.

---

# 177. No hidden GET mutation

Aucune action sensible via GET.

---

# 178. POST / PATCH owner-backed

Les mutations passent par services/serializers owner.

---

# 179. Tests d’autorité

Minimum :

```text
anonymous
authenticated no platform permission
opportunity curator
trust reviewer
subscription viewer
subscription manager
recognition viewer
recognition publisher
platform admin
superuser technical admin
```

---

# 180. Tests IDOR

Chaque détail Platform doit être testé avec un opérateur :

- sans permission ;
- permission partielle ;
- bonne permission.

---

# 181. Tests destructive flows

Tester :

- stale state ;
- double submit ;
- concurrent decision ;
- missing reason ;
- invalid transition ;
- rollback transaction.

---

# 182. Tests audit

Toute action forte doit laisser la trace owner attendue.

---

# 183. Tests privacy

Vérifier absence de :

- secrets ;
- credential complet ;
- Evidence sans permission ;
- PII inutile ;
- données privées Space/Profile non liées au cas.

---

# 184. Tests Platform/Django Admin divergence

Une action métier importante ne doit pas avoir :

```text
Platform workflow sûr
+
Admin save brut qui le contourne
```

sans justification explicite.

---

# 185. Doctrine de migration

Ne pas tout réécrire.

Ordre :

```text
1. Shell Platform
2. Capability navigation
3. Operations existant
4. Trust staff existant
5. Opportunity staff existant
6. Subscriptions owner workflows
7. Recognition governance hors Admin
8. Interop
9. Investigation/Search
10. System/Audit
11. réduction progressive de Django Admin
```

---

# 186. Étape 1 — Shell

Construire :

- layout sombre ;
- operator identity ;
- capability nav ;
- global search placeholder seulement si endpoint réel ;
- error/permission states ;
- links vers modules existants.

Aucune migration métier.

---

# 187. Étape 2 — Operations

Réutiliser :

- `build_operations_overview`;
- selectors ;
- services ;
- `OperationsAuditLog`;
- APIs existantes.

Pas de second Operations engine.

---

# 188. Étape 3 — Trust

Réutiliser :

- current staff queue ;
- decision services ;
- evidence permissions.

Changer shell/Presentation progressivement.

---

# 189. Étape 4 — Opportunity

Intégrer les staff views dans shell Platform.

Ne pas réécrire la curation.

---

# 190. Étape 5 — Subscriptions

Créer Presentation sur services/authorization existants.

---

# 191. Étape 6 — Recognition

Déplacer progressivement les workflows de policy/economy/achievement qui vivent dans Django Admin.

Conserver admin comme fallback temporaire.

---

# 192. Étape 7 — Investigation

Ajouter read models/selectors fédérés.

Pas de nouvelle vérité persistante.

---

# 193. Étape 8 — System

Worker health, Runtime status, Domain Events et Interop.

---

# 194. Étape 9 — Admin hardening

Réduire les modèles mutables exposés.

Passer certains admins en :

```text
read-only
deep inspection
emergency-only
```

---

# 195. Collision audit

Avant implémentation, re-check :

- `main`;
- PR #501 ou son statut final ;
- base templates ;
- authorization ;
- operations ;
- trust ;
- subscriptions ;
- recognition ;
- opportunities ;
- shared navigation.

Platform shell ne doit pas entrer en collision avec la fermeture Moi/Nous.

---

# 196. Aucune migration UX obligatoire

Le shell Platform et l’intégration des workflows existants ne nécessitent pas par principe de nouvelles tables.

---

# 197. Migration seulement si vérité irréductible

Avant un nouveau modèle Platform :

1. owner existe-t-il ?
2. audit existe-t-il ?
3. read model suffit-il ?
4. operations incident suffit-il ?
5. domain event suffit-il ?
6. relation suffit-elle ?

---

# 198. PlatformCase interdit par défaut

Ne pas créer :

```text
PlatformCase
PlatformTask
PlatformObject
PlatformAction
PlatformEntity
```

comme fourre-tout.

---

# 199. Anti-features Platform

Platform ne doit jamais devenir :

- Django Admin rethémé ;
- clone de Retool ;
- ERP universel ;
- task manager ;
- super-Space ;
- impersonation silencieuse ;
- viewer de secrets ;
- bypass Permission ;
- raw DB browser ;
- system where `is_staff` = all access ;
- collection de boutons destructifs ;
- giant dashboard ;
- AI control room décorative ;
- second Trust engine ;
- second Subscription engine ;
- second Recognition engine ;
- second Opportunity engine ;
- second Operations engine.

---

# 200. Invariants gelés

1. Platform est distincte de Makolo Profile/Space.
2. Platform est distincte de Django Admin.
3. Même backend canonique.
4. Même owners métier.
5. Profile humain reste actor des actions Platform.
6. Platform n’est pas un Space.
7. Platform n’est pas un acteur métier.
8. `is_staff` ≠ Platform Permission.
9. `is_superuser` ≠ rôle produit normal.
10. Navigation capability-driven.
11. Platform ne contient pas les modules Personal/Space.
12. Operations existe déjà et doit être réutilisé.
13. Trust staff existe déjà et doit être réutilisé.
14. Opportunity staff existe déjà et doit être réutilisé.
15. Subscription Platform permissions existent déjà.
16. Recognition Platform permissions existent déjà.
17. Interop Platform existe déjà.
18. Platform est Web/desktop-first.
19. Mobile `platform capability` ≠ Makolo Platform.
20. Noir + violet = identité cognitive Platform.
21. Le Mark est branding, pas action centrale Platform.
22. Progressive disclosure.
23. Reason obligatoire pour actions fortes lorsque le domaine le requiert.
24. Mutation via owner service.
25. Pas d’édition brute de lifecycle sensible.
26. Before/after lorsque pertinent.
27. Audit obligatoire pour actions critiques.
28. No secrets.
29. PII minimale.
30. Evidence protégée.
31. Cache ≠ autorité.
32. Platform online-authoritative.
33. Search opérateur permission-first.
34. Investigation est une projection, pas un nouveau domaine.
35. SupportCase non inventé.
36. Bulk seulement si owner-safe.
37. No bulk delete générique.
38. Entitlement ≠ Permission.
39. Subscription ≠ Payment.
40. Recognition ≠ Payment.
41. Trust ≠ score global.
42. Opportunity source ≠ vérité.
43. Runtime Readiness ≠ Journey Readiness.
44. Platform doit fonctionner avec plusieurs rôles spécialisés.
45. Django Admin reste disponible pour maintenance profonde.
46. La migration hors Admin est progressive.
47. Aucune nouvelle table Platform sans vérité irréductible.
48. Platform doit être reconnaissable en moins de 500 ms.
49. Platform ne doit pas refaire les surfaces Makolo utilisateur.
50. Toute capacité Platform doit pouvoir dire quel owner elle utilise.

---

# 201. Critères de sortie UX

Platform est UX-mature lorsque :

- identité distincte immédiate ;
- modules permissionnés ;
- queues compréhensibles ;
- actions conséquence-first ;
- recherche/investigation cohérentes ;
- no raw CRUD comme chemin normal ;
- audit visible ;
- erreurs récupérables ;
- desktop dense mais structuré ;
- responsive honnête.

---

# 202. Critères de sortie backend

- capability endpoint ;
- owner services ;
- granular permissions ;
- no IDOR ;
- transaction safety ;
- audit ;
- reason ;
- no secret leakage ;
- selectors dédiés ;
- no direct unsafe model writes depuis Platform.

---

# 203. Critères de sortie sécurité

- tests Permission par module ;
- CSRF ;
- session ;
- audit ;
- evidence protection ;
- secret redaction ;
- cross-account isolation ;
- no impersonation silent ;
- destructive confirmation ;
- production/environment awareness lorsque disponible.

---

# 204. Critères de sortie Operations

- overview ;
- incidents ;
- org decisions ;
- event moderation ;
- worker health ;
- moderation cases ;
- audit ;
- local failures.

---

# 205. Critères de sortie Trust

- verification ;
- report ;
- dispute ;
- evidence ;
- proof revoke ;
- private notes ;
- no leakage.

---

# 206. Critères de sortie Governance

Subscriptions :

- catalog ;
- subscriptions ;
- grants ;
- reviews.

Recognition :

- policies ;
- simulation ;
- publication ;
- economy ;
- achievements ;
- audit.

---

# 207. Critères de sortie Curation

- submissions ;
- revisions ;
- sources ;
- source checks ;
- lifecycle ;
- merge.

---

# 208. Critères de sortie System

- worker/runtime state ;
- connections ;
- Domain Event visibility adaptée ;
- safe configuration status ;
- no secrets.

---

# 209. Golden coverage candidate

```text
Platform Overview
Platform Limited Role
Investigation
Operations Incident
Organization Lifecycle Decision
Trust Verification
Trust Dispute
Opportunity Review
Opportunity Merge
Subscription Review
Recognition Simulation
Recognition Publish
Interoperability
Worker Health
System Partial Failure
```

Viewports :

```text
834×1112
1280×800
1440×900
1728×1117
```

Compact support :

```text
430×932
```

pour consultation/triage ciblé.

---

# 210. Références runtime principales

- `core/api/platform_views.py`
- `core/api/platform_urls.py`
- `authorization/constants.py`
- `operations/permissions.py`
- `operations/api/views.py`
- `operations/services.py`
- `operations/selectors.py`
- `trust/views.py`
- `trust/urls.py`
- `opportunities/staff_views.py`
- `opportunities/urls.py`
- `subscriptions/authorization.py`
- `recognition/admin.py`
- `interoperability/api_views.py`
- `core/admin.py`
- `config/urls.py`
- `docs/operations-runbook.md`

---

# 211. Références expérience

- `Makolo_Application_Behavior_Interaction_System_v1.1.md`
- `Makolo_UX_Presentation_Golden_Specification_v1.md`
- `Makolo_Space_Architecture_Experience_Mobile_Consolidee.md`
- contrats UX consolidés Profile/Space
- `Mayele_Systeme_Autonome_Intelligence_Molongo_Cadre_Consolide_V2_2026-09-30.md`

---

# 212. Formulation finale

> **Makolo Platform est l’expérience opérateur interne qui permet à des Profiles explicitement autorisés de superviser, investiguer, modérer, gouverner et maintenir Makolo à travers les domaines canoniques existants. Elle n’est ni un Space, ni un super-acteur, ni un Django Admin rethémé : l’opérateur humain reste l’acteur audité, les permissions `platform.*` déterminent les capacités, et chaque mutation retourne au service propriétaire de la vérité concernée. Platform consolide progressivement les capacités déjà présentes — Operations, Trust Review, Opportunity Curation, Subscriptions, Recognition Governance et Interoperability — sous un shell Web/desktop noir et violet immédiatement distinct de l’application Makolo. Django Admin reste une couche technique profonde pour inspection, configuration framework et maintenance exceptionnelle ; Platform devient le chemin normal pour le travail opérateur récurrent, contextualisé, sûr et auditable.**


---

# 201. Consolidation normative du 30 décembre 2026 — contrat de préparation backend et Web

**Décision produit :** Makolo Platform reste exclusivement une expérience opérateur interne Web, responsive, prioritairement desktop. Aucun chantier Flutter Platform, application mobile dédiée ou parité mobile native. Aucune intelligence artificielle nouvelle dans ce cycle. Les mécanismes déterministes et automatisations déjà présents restent utilisables. Les sections historiques 0–200 sont conservées comme référence de conception ; leurs constats runtime datent du 8 octobre et ne doivent pas être lus comme un inventaire actuel. En cas de divergence de périmètre, la présente consolidation prévaut. Le code actuel et les tests déterminent ce qui existe réellement. La [frontière Django Admin](Makolo_Platform_Django_Admin_Frontiere_Migration_2026-10-08.md) reste normative ; les [checkpoints P1–P11](../architecture/platform-operator-checkpoints.md) documentent des parcours à qualifier, non une certification.

**Base GitHub consultée :** main@c08012ae7684350d9a1e5dec42bd58ffba17f9fc. PR ouvertes observées : #522, #536, #538. Aucun changement applicatif dans cette consolidation. Refaire l'audit au démarrage du chantier, notamment les travaux parallèles non intégrés.

## 201.1 Mission et frontières

Promesse opérateur : **Faire fonctionner Makolo sans contourner Makolo.** Makolo aide le monde à agir ; Platform permet aux responsables du système de comprendre, gouverner, exploiter, protéger et améliorer Makolo. Sa finalité est la réussite des actions réelles, pas le temps passé ni la croissance artificielle des compteurs.

| Travail | Contexte propriétaire |
|---|---|
| Acheter des crédits si le produit les prévoit, payer, gérer son abonnement, consulter ses factures | Makolo personnel ou Space selon le titulaire et l'autorité |
| Administrer les ventes et dépenses d'un Space | Space, Commerce/Payment et owners contractuels |
| Gouverner les plans, politiques, droits et incidents financiers du système | Platform, via Subscriptions/Payment/Commerce selon compétence |
| Gérer les salariés, réunions, fournisseurs et projets de l'entreprise exploitante | Space de l'entreprise ou outils de gestion dédiés |
| Définir les conditions de fonctionnement de Makolo, examiner incidents, vérifier, modérer, arbitrer | Platform |
| Modifier code, migrations, infrastructure, secrets | Ingénierie / administration technique |
| Offrir une API à des intégrateurs externes | Éventuel portail développeur distinct ; hors cycle |

Platform n'est ni un Space, ni un acteur métier, ni un ERP, ni un second RBAC, ni un portail client, ni une base parallèle. Le terme « employé » ne confère aucune permission. Les utilisateurs et Spaces conservent leurs droits, responsabilités, ressources et vie privée. Les fonds d'un utilisateur ne deviennent pas des fonds de Makolo. Pas de nouveau portefeuille ni de produit de crédits déduit de ce contrat.

## 201.2 Personnes et responsabilités

Familles de travail possibles : direction et pilotage, gouvernance, exploitation, assistance, Trust, modération, curation, finances, qualité produit, recherche et évaluation, développement territorial, sécurité, ingénierie, audit. Ce sont des responsabilités humaines, non des rôles à créer systématiquement. Une même personne peut en cumuler plusieurs si les règles de séparation le permettent. Un prestataire mandaté n'accède qu'à sa mission ; une appartenance à une équipe ou à l'entreprise ne vaut pas autorité.

Profile humain authentifié + Mandate/Permission effectifs + cible explicite + contexte Platform. Réutiliser Authorization, les codes existants et le service de calcul effectif. Aucun transfert implicite d'autorité du Space actif, de is_staff ou du titre professionnel. Une autorité technique exceptionnelle n'est pas un rôle métier quotidien. Les périmètres temporels, territoriaux, par domaine ou par cible ne seront introduits qu'après vérification de leur support canonique ; ne jamais les simuler par un filtre UI. Une restriction de portée non supportée interdit l'octroi prétendument restreint.

Cycle d'autorité à qualifier : demande justifiée, approbation par autorité compétente, octroi, prise d'effet, changement, expiration/révocation, contrôle et audit. Interdire auto-élévation et délégation hors portée. En cas de conflit d'intérêt, prévoir une autorité indépendante lorsque le workflow le requiert. Les opérations de gouvernance d'autorité elles-mêmes restent contrôlées par Authorization ; l'interface ne confère aucune permission.

## 201.3 Décision, intervention et notification

Distinguer fait déduit, règle automatique autorisée, information, choix de la personne, assistance, arbitrage, validation indépendante et récupération exceptionnelle. La machine ne décide pas ce qui relève d'une autorité humaine ; inversement aucune approbation superflue pour un fait déterministe. Pour une fusion de comptes par exemple : réutiliser le contrat propriétaire ; distinguer rapprochement établi, choix des données à conserver, conflits de droits nécessitant intervention d'un tiers, et notification des autorités concernées. Ne jamais transférer automatiquement les droits ou les fonds par fusion.

Cycle de travail : détecter → comprendre → qualifier portée/urgence → décider → exécuter chez l'owner → vérifier conséquence → tracer et informer. Le cycle peut être raccourci selon la nature du travail ; pas de modèle générique d'intervention obligatoire.

Avant une mutation forte : cible, état/version courant, action nommée, conséquences réelles, motif, confirmation et réévaluation de l'autorité. Si besoin légitime, validation distincte ou authentification renforcée avec mécanisme réellement disponible. Après exécution : résultat owner confirmé, refus, conflit ou traitement en attente distincts. Notification owner-backed, destinataires autorisés, sans divulguer des preuves privées ; une notification n'est ni une décision ni une confirmation du succès. Ne pas notifier tous les opérateurs indistinctement. Pas d'usurpation de Profile pour assister un utilisateur.

## 201.4 Catalogue fonctionnel et propriétaires

Les sept familles du contrat historique restent le modèle mental. La navigation réelle dépend des parcours disponibles, des permissions et du travail ; pas de menu vide ou fictif. Les noms techniques ci-dessous sont des points d'entrée à auditer, pas des garanties de couverture.

| Famille / capacité | Travail attendu | Source / réemploi | Limite |
|---|---|---|---|
| Vue d'ensemble | Situations prioritaires, décisions attendues, incidents, couverture observée | Operations product_overview et files owner autorisées | Aucun score global ni compteur non autorisé |
| Investiguer | Recherche bornée, identité de cible, relations, état, historique, actions | core.platform_web_views, selectors owners | Pas de recherche globale PII sans contrat ; couverture partielle explicite |
| Opérations | Incidents, continuité, lifecycle Space et modération Event | operations.services, operations.selectors, events.services | Event ne devient pas Activity ; étendre via owner Activity uniquement si contrat disponible |
| Assistance | Comprendre une demande, orienter, transmettre, vérifier résolution | Conversations/Notifications et parcours owners si leur contrat le permet | Pas de nouveau CRM support ni impersonation ; définir owner avant persistance |
| Confiance | Vérifications, reports, disputes, recours et rétablissement selon règles | trust.services, formulaires et endpoint Evidence protégé | Suspicion ≠ violation ; pas de copie Evidence |
| Curation | Sources, submissions, révisions, vérification, fusion | opportunities.services, attention selectors, éditeur owner | Provenance et conséquences ; ne pas inventer une connaissance vérifiée |
| Gouvernance / autorité | Droits des opérateurs, politiques et contrôle | Authorization Role/Mandate/Permission | Audit du workflow d'octroi/révocation avant extension |
| Gouvernance / abonnements | Plans, catalogue, reviews, grants, transitions | subscriptions.*, operations.subscription_views | Pas de deuxième moteur ni de facturation client Platform |
| Gouvernance / Recognition | Policies, simulation, publication, économie, rewards, achievements, audit | recognition.governance_services, simulation et models | Simulation ≠ publication ; crédits ≠ argent |
| Gouvernance / finance | Investiguer anomalies, rapprochements, décisions justifiées | Payment/Commerce/Subscriptions et Operations | Pas de CRUD monétaire, ni remboursement sans owner et droit |
| Système | Workers, Domain Events, notifications, connexions, état observable | core.platform_system_projection, Operations, interoperability | Pas de secrets ni de requeue générique |
| Qualité produit / réseau | Identifier blocages, couverture territoriale, utilité réelle | Analytics et projections agrégées autorisées si disponibles | Pas de surveillance individuelle ni métriques inventées |
| Recherche / mécanismes | Évaluer versions, règles et algorithmes déterministes lorsqu'ils existent | Domaine propriétaire et Analytics ; outils scientifiques externes | Pas de moteur IA, registre IA ou écran spéculatif dans ce cycle |

Une nouvelle surface autonome (Assistance, Finance, Pilotage, Recherche) n'est retenue que si des parcours récurrents réels, des owners, une autorité et une densité de travail la justifient. Le regroupement visuel ne modifie pas les permissions. Les parcours existants Abonnements, Recognition, Interopérabilité et Audit Operations peuvent rester accessibles directement tant qu'une composition Gouvernance/Système cohérente n'est pas qualifiée.

## 201.5 Contrat de données et de serveur

Django possède les faits, les permissions, les transitions, la concurrence, les calculs métier. Platform compose, ne duplique pas. Une lecture passe par un selector/read model propriétaire autorisé ; une mutation passe par le service propriétaire. Les projections peuvent agréger sans devenir source de vérité. Ne pas créer de modèle Platform générique pour stocker des copies d'objets, d'états ou d'audit. Une nouvelle persistance exige une responsabilité non couverte, contrat owner, invariants, migration, tests et justification.

Contrat minimal d'une projection opérateur, à adapter aux DTO et routes existants :
- identité typée et référence stable de la cible ; libellé humain ;
- état provenant de l'owner, date d'observation et couverture si utiles ;
- relations autorisées, faits nécessaires, provenance et liens owner ;
- actions réellement disponibles selon permission et état ; aucune capacité fictive ;
- pagination/tri/filtres serveur pour les collections non exhaustivement acquises ;
- résultat partiel, non observé, périmé, interdit et vide réel distincts.

Les counts, facettes, suggestions, exports et aperçus sont soumis aux mêmes restrictions que les objets. Borner les requêtes et éviter N+1 ; pas de fédération exhaustive ni d'export automatique de PII. Les identifiants transmis ne confèrent aucun droit. La recherche peut utiliser un filtre local uniquement sur le corpus effectivement chargé, en indiquant sa portée lorsqu'elle est importante.

Réutiliser GET platform/capabilities et la projection core.platform_presentation.platform_modules_for ; vérifier les routes et noms réellement montés. Aucun nouvel endpoint si la vue Django ou le contrat owner satisfait le besoin. Pour les commandes Web : GET sans mutation, POST et CSRF (PATCH seulement si contrat API réel), validations owner, transaction et verrouillage/version selon risques, idempotence selon nature de l'opération, réponse et audit cohérents. Aucun appel HTTP interne artificiel pour atteindre un service Python disponible. Aucun contrat générique « set status » ou « execute action » universel. Les transitions sensibles ne sont pas des updates de champs.

Pour chaque workflow avant implémentation, produire une fiche : problème, acteur et autorité exacte, owner, données lues et interdites, entrée/route existante, service/transition, préconditions, concurrence, effet, notification, audit, erreurs et tests. Si un owner ou une autorité manque, documenter l'écart et traiter à sa source avant d'afficher la fonctionnalité.

## 201.6 Expérience Web et réutilisation obligatoire

Web Django uniquement. Responsive desktop/tablette/navigateur étroit ; pas de projet Flutter, pas de code Dart, pas de stockage mobile ni de Sync Kernel Platform. Réutiliser authentification et sessions Makolo avec contexte opérateur explicite. Les pages privées sensibles ne doivent pas être mises en cache ni persistées localement. Les commandes à conséquence exigent le serveur disponible ; pas d'outbox opérateur ni de succès optimiste. En cas de perte réseau : préserver une saisie non sensible en mémoire lorsque possible, signaler seulement la conséquence utile, empêcher une décision sur état incertain, proposer une revalidation. Ne pas persister de preuves, de secrets ni de dossiers sensibles dans localStorage.

Shell distinct sombre/violet, identité officielle Makolo Mark, titre Makolo Platform, opérateur, navigation autorisée, accès retour Makolo et lien Admin technique seulement si habilité. Utiliser la palette #0F172A, #2B176E, #5232DB, #FF704D, #FAF7F5 avec contraste suffisant. Pas de Mark central d'intention ni imitation du shell personnel.

Réemploi avant fabrication :
1. Inventorier templates/partials, styles, tokens, icônes, JS, formulaires Django, composants de navigation, listes, tableaux, recherche, filtres, menus, confirmations, dialogues, états et feedback déjà disponibles sur main et sur les branches parallèles.
2. Vérifier notamment templates/platform/page.html, partials/brand_head.html, static/css/platform.css et les primitives Web partagées effectivement intégrées. Les fondations Interaction Grammar de #522 ne sont pas supposées présentes sur main ; réconcilier avant adoption.
3. Mutualiser structure et comportement ; spécialiser densité, couleurs, contexte et composition Platform par tokens/classes scoped. Une apparence différente n'impose pas de recréer le composant. Éviter la duplication de CSS/JS et les régressions des shells Profile/Space.
4. Conserver un composant spécifique seulement si le travail est réellement distinct (investigation, file opérateur, décision forte, audit). Une extraction commune doit préserver les contrats des consommateurs existants.
5. Ne pas introduire de framework frontend, librairie ou bundle parallèle sans besoin démontré. Les assets générés restent alignés avec le toolchain du dépôt.

Navigation : Vue d'ensemble = attention ; Investiguer = recherche et contexte ; Opérations = incidents et continuité ; Confiance = vérification/litiges ; Curation = sources/opportunités ; Gouvernance = politiques/économie ; Système = mécanismes. N1 signale et oriente, N2 examine un objet et ses relations, N3 donne accès à la profondeur autorisée et au workflow owner. Respecter l'historique navigateur, liens profonds, filtres et position lorsque cela ne conserve pas de données sensibles.

Listes : recherche/tri/filtre utiles, pagination, statut lisible, action principale claire, menu contextuel pour les secondaires. Icônes sémantiques différenciées ; libellé obligatoire pour les décisions fortes. Pas de select à une option sans justification, pas de titres répétés, de cartes artificielles ou de texte d'architecture dans l'interface. Vocabulaire français naturel ; ne pas afficher les noms internes de contracts ou owners comme explication produit ordinaire.

États : chargement, contenu, vide établi, résultat partiel, absence d'autorité, périmé, indisponible, attente, refus, conflit, succès confirmé. Un module dégradé n'empêche pas les autres de fonctionner. Un état inconnu n'est pas sain. Afficher fraîcheur et couverture quand elles influencent une décision. Ne pas présenter un tableau vide comme la preuve de l'absence de problèmes.

Accessibilité : clavier, focus, retour focus, headings, labels, tables accessibles, contraste, zoom, réduction de mouvement, annonces ciblées, alternatives aux gestes, confirmations compréhensibles. Tester plusieurs viewports Web ; sur narrow, permettre la consultation et les décisions sûres sans masquer des conséquences. Pas d'exigence de parité Flutter.

## 201.7 Sécurité, audit, récupération

Refus par défaut ; vérifier chaque route, cible, champ, téléchargement et action côté serveur. Tester accès direct, droits partiels et révocation après ouverture de page. CSRF, sessions, no-store des réponses sensibles, validation des redirections, minimum disclosure. Aucun secret, QR complet, token, payload brut ou donnée privée non nécessaire dans DOM, logs, audit, analytics ou exports. Evidence uniquement par endpoint owner protégé, ouverture explicite, accès minimal. Pas de lecture générale des conversations.

Audit owner : acteur réel, autorité, cible, action, motif, état/version utile avant/après, résultat, date, référence de corrélation, conséquences connues. Pour une automatisation déjà autorisée, identifier le mécanisme et la règle sans inventer un acteur humain. La fédération d'audit reste une projection limitée et ne remplace aucun journal. La consultation d'éléments particulièrement sensibles doit être traçable selon le contrat propriétaire. Préserver les politiques de conservation et l'accès indépendant lorsqu'exigé.

Django Admin reste inspection technique et récupération exceptionnelle. Inventorier les mutations directes qui contournent des services ; limiter progressivement après preuve d'équivalence et runbook. Aucune suppression massive de ModelAdmin. Pas de requeue générique dans Platform ; toute relance future exige owner, contexte consumer, idempotence, conséquence, revalidation et audit. La récupération exceptionnelle n'est pas une autorité permanente.

## 201.8 Intelligence et mesure : limites du cycle

Aucun ajout de modèle IA, fournisseur IA, agent autonome, entraînement, embeddings, prompt management, évaluation de LLM, écran IA fictif ou budget IA dans ce chantier. Ne pas confondre le package intelligence/interoperability existant avec une preuve d'IA active. Préserver ses contrats et les connexions existantes. Les algorithmes de pertinence et de rapprochement reportés restent reportés ; Platform ne doit pas les inventer pour remplir un écran.

Prévoir la possibilité future de gouverner des mécanismes versionnés, mesurer erreurs, coût, qualité, biais, déploiement progressif et retour arrière lorsque ces mécanismes auront leurs propres contrats. L'autorité d'un futur agent devra être explicite, limitée et révocable ; ses propositions ne seront pas des faits. Cette orientation n'autorise aucune implémentation IA maintenant.

La mesure immédiate se limite aux données établies : fiabilité opérationnelle, files et délais lorsqu'observables, qualité des sources, progression ou couverture agrégées lorsque les owners les exposent. Pour toute nouvelle métrique : question utile, définition, population, fenêtre temporelle, dénominateur, données manquantes, provenance, accès, rétention, limites et tests. Pas de score global d'utilité ni d'indicateur fictif. Les analyses scientifiques, la comptabilité générale et l'observabilité spécialisée restent dans leurs outils dédiés ; Platform peut en projeter des états sûrs si cela sert un workflow.

## 201.9 Inventaire vérifié et écarts à qualifier

Les lectures effectuées sur main montrent :
- core/platform_presentation.py : modules calculés à partir des permissions effectives, Operations, Trust, Subscriptions, Recognition, Opportunity Curation, Interoperability.
- core/platform_web_views.py : PlatformView authentifiée, contrôle de modules, projection Operations, System et Audit, recherche et autres parcours à examiner en détail.
- authorization/platform_services.py : validation des rôles système Platform et grant transactionnel de Mandate ; ne pas présumer que toutes les procédures de délégation/révocation sont couvertes.
- templates/platform/page.html : shell, liens nommés, recherche bornée, état observé, navigation modules, handoffs owners, tables, confirmations ; présence de libellés techniques et regroupements à évaluer selon l'expérience cible.
- docs/architecture/platform-operator-checkpoints.md : P1–P11 documentés, limites explicites sur recherche Profile/Payment/Access/Evidence, requeue et audit.
- e2e/specs/platform-mature.spec.mjs et platform-operator.spec.mjs : fichiers identifiés dans l'inventaire antérieur ; existence ne prouve pas succès.

Les constats de manque des sections historiques 142–150 ne sont donc pas des ordres de reconstruction. Requalifier chaque surface : existante et validée / existante à corriger / partielle / absente et justifiée / hors périmètre. Ne pas confondre les fichiers de tests, leur exécution et leur résultat. Les parcours de finance, assistance, qualité produit, portée territoriale, gouvernance d'autorité et mesure élargie sont des besoins à instruire, non des fonctionnalités attestées.

## 201.10 Programme backend puis Web

| Lot | Livrable attendu | Réemploi / gate |
|---|---|---|
| L0 | Audit HEAD, PR, migrations, tests, CI, routes, permissions, owner services, templates et assets ; matrice P1–P11 et écarts | Aucun code dupliqué ; contrat par workflow |
| L1 | Autorité opérateur, capacités, scopes supportés, cycle de mandats | Authorization ; tests rôles limités, octroi, révocation et accès direct |
| L2 | Projections de lecture, attention, recherche et investigation | Selectors owners ; limites, pagination, disclosure, performance |
| L3 | Opérations, assistance et continuité ; commandes lifecycle/modération | Services existants, incidents, notifications, audit ; aucune nouvelle vérité |
| L4 | Confiance et curation | Trust/Opportunity ; preuve protégée, transitions, fusion, conflits |
| L5 | Gouvernance, abonnements, Recognition, finance justifiée | Subscriptions/Recognition/Payment/Commerce ; séparation des économies |
| L6 | Système, interopérabilité, audit et sécurité | Operations/System ; observation sans secrets ni requeue générique |
| L7 | Qualité produit et réseau, métriques réellement supportées | Analytics/owners ; définitions et agrégats ; aucune IA |
| L8 | Consolidation Web et réemploi des composants, parcours complets | Shell existant, primitives partagées, accessibilité, responsive ; zéro Flutter |
| L9 | Qualification transversale et runbook | Tests, PostgreSQL, CI, recette et contrôle des bypass Admin |

Ordre de principe : contrats propriétaires et backend avant une nouvelle présentation ; livrer des tranches verticales complètes lorsque les owners sont prêts. Les surfaces existantes restent utilisables. Les lots ne sont pas des obligations de créer dix systèmes. L0 détermine les corrections réelles et les dépendances ; une lacune non justifiée n'est pas un chantier. Pas de branche d'implémentation concurrente sur les mêmes fichiers.

## 201.11 Critères de recette et clôture

Matrice minimale :
- anonyme, authentifié sans mandat, staff technique seul, opérateur limité Trust/Curation/Subscription/Recognition, opérateur multi-capacités, administrateur Platform, mandat révoqué ; menus et routes cohérents, aucune fuite de count ;
- décision valide, motif absent, transition interdite, état périmé, double soumission, concurrence, échec transactionnel, audit et notification ; refus sans effet ;
- recherche vide/partielle, donnée ancienne, cible inaccessible, panne locale d'un module, absence de heartbeat ; aucun faux état sain ;
- Evidence et données privées : accès direct non autorisé, révocation, no-store, absence de secrets dans page/log/export ;
- parcours owner et Platform cohérents, absence de mutation brute Admin contournant la règle ou exception explicitement documentée ;
- desktop, tablette, narrow Web, clavier, focus, contrastes, navigation et formulaires ; non-régression Profile/Space et assets partagés.

Tests Django ciblés puis élargis, manage.py check, makemigrations --check, PostgreSQL pour concurrence et contraintes, Security/API Contract, E2E navigateur et accessibilité, build Web si assets modifiés. Aucune migration sans besoin owner ; sauvegarde/rollback si destructive. CI verte avant merge, vérification main après intégration, recette runtime selon environnement autorisé. Aucun test Flutter ajouté par ce chantier ; ne pas désactiver les gates existantes du dépôt.

Un lot est livré seulement si son parcours, ses permissions, effets, audit, erreurs et tests sont établis ; un rapport de qualification cite le HEAD, commandes, résultats, limites et prochaine action. Une route ou un document ne vaut pas certification. Aucun succès fictif.

## 201.12 Décisions encore ouvertes, sans bloquer le périmètre établi

À instruire avec le besoin réel : seuils et autorités indépendantes pour décisions sensibles ; portée territoriale et délégation ; owner d'une éventuelle file assistance persistante ; règles d'audit de lecture sensible et conservation ; périmètre financier et rapprochement ; métriques de réussite et couverture ; regroupements finaux de navigation ; procédure de récupération exceptionnelle. Aucun modèle, permission ou UI fictive pour les anticiper. Les extensions IA et portail développeur nécessitent un nouveau contrat et une décision explicite.

**Décisions closes pour ce cycle :** Web uniquement ; aucune IA nouvelle ; paiement/facturation client hors Platform ; réutilisation prioritaire des composants et services ; autorité canonique ; Django Admin technique distinct ; pas de reconstruction des P1–P11 sans audit. Ce contrat est la base de préparation de l'implémentation, pas une autorisation de modifier main sans revue et gates.


---

# 213. Contrat normatif de la fabrique et de l'exploitation du produit — 31 décembre 2026

**Statut : spécification de cible à relire avant implémentation ; complément normatif aux sections historiques et à la consolidation du 30 décembre.** En cas de divergence de périmètre, cette section prévaut. Le rapport de révision du 31 décembre reste une preuve bornée des travaux déjà effectués ; il ne ferme pas la présente spécification. Ne pas confondre les deux sections historiques numérotées 201 : la consolidation datée du 30 décembre est celle qui concerne la préparation backend/Web.

## 213.1 Mission : fabriquer, distribuer, gouverner et maintenir les moyens d'action

Makolo Personnel et Espace sont la cafétéria où les personnes et les organisations utilisent les services ; Makolo Platform est la boulangerie où les responsables préparent et font évoluer l'offre ; Django Admin et l'infrastructure technique sont le four et ses commandes de maintenance.

Platform doit permettre la gestion du produit Makolo, pas seulement sa supervision. Les travaux normaux récurrents de configuration métier, publication, distribution, entretien, contrôle et assistance doivent être accessibles aux autorités compétentes. Il ne s'agit ni de l'ERP de la société exploitante, ni d'un Space, ni d'un second moteur métier.

**Une seule BDD Django par environnement**, mêmes identifiants, mêmes modèles propriétaires, mêmes transactions, mêmes invariants et services. Aucun transfert, import/export ou synchronisation entre une prétendue BDD Platform et une BDD Makolo. SQLite de développement et PostgreSQL de déploiement sont des environnements distincts, jamais des répliques implicites. Les données de test sont isolées de la production. Les projections et caches autorisés ne deviennent pas des vérités concurrentes. Une BDD commune ne confère aucun accès global aux opérateurs ; les secrets restent sous contrôle technique.

Platform : Web uniquement. Les utilisateurs continuent à utiliser Web/Flutter ; aucune application Flutter Platform et aucune nouvelle IA dans ce cycle. Les intégrations non IA sont dans le périmètre si leur usage est justifié. Les mécanismes Intelligence existants sont préservés sans activer de nouvelles capacités IA.

## 213.2 Audit daté et limites de preuve

Dépôt TraditionLearningCommunity/makolo, PR #539, base examinée eac884528d83cbab9f9ea84b7281d66c495ebe63 ; main c08012ae7684350d9a1e5dec42bd58ffba17f9fc. PR ouvertes #522, #536, #538, #539. Refaire la réconciliation avant toute écriture applicative. Sources directes : config/settings.py et base_settings.py ; core/platform_presentation.py, platform_web_urls.py, platform_web_views.py ; authorization/constants.py et models.py ; subscriptions/models.py, runtime_models.py, billing_models.py, transition_models.py, services.py, billing_services.py, entitlements.py, web_urls.py ; operations/subscription_views.py et urls.py ; intelligence/models.py, capabilities.py, credentials.py, interoperability.py, admin.py ; interoperability/{registry,connections,actions,extensions,webhooks,projections}.py ; modèles accounts, organizations, activities, opportunities, payments, trust, automation, notifications, topics, geography, presentations, sharing, requirements, funding, obtention, growth, recognition, personal_assets, journeys, access, capacity, commerce, services ; analytics_app/canonical.py ; recognition/governance_services.py. Références : blueprint, Z16 interoperability consumable contracts, frontière Admin et rapport platform-operator-revision-2026-12-31. Les modèles et signatures ont été inspectés pour établir les propriétaires ; cela ne constitue pas un examen exhaustif de chaque service, migration, test ou contrat utilisateur. Les chemins supposés intelligence/services.py et core/platform_api_views.py n'ont pas été trouvés ; ne pas en déduire l'absence des fonctions concernées.

Constats : une seule configuration DATABASES.default (SQLite/PostgreSQL) ; six familles de modules projetées par platform_modules_for ; routes Web de consultation, décisions, Trust, Curation, Subscriptions, Recognition, Système, audit, investigation et interopérabilité. Subscriptions possède déjà des commandes de catalogue détaillées dans Operations. Interoperability Platform est essentiellement GET : elle appelle build_interoperability_payload sans passer de registries installés et projette les connexions de scope PLATFORM. Le modèle Intelligence contient des protocoles Tavily/Exa et LLM, un credential chiffré et des routes de capacités. Ce n'est pas un catalogue général d'adaptateurs : les capacités persistées actuelles sont génération, embeddings, rerank et recherche Web ; Drive n'y est pas démontré. Les registries M7 savent décrire providers/actions/extensions/webhooks ; Z16 documente l'absence historique de catalogue installé hors tests. Aucun droit distinct use/manage pour Intelligence dans ce contrat historique ; l'autorité Platform ne donne pas accès aux connexions Space. La publication d'une capacité globale aux utilisateurs est un besoin distinct de l'accès administratif à la connexion.

Qualification rapportée par intégrateur : 72/72 SQLite au schéma courant, 11 scénarios navigateur synthétiques, build Web réussi ; non reproduite ici. GitHub Actions du SHA eac8845 : API Contract, Subscriptions, Recognition et plusieurs suites PostgreSQL réussies ; CI principale en cours lors de la lecture ; Security supply chain échoué (run 52983305779). Aucun merge autorisé sur ce résultat. Les pièces jointes UX locales n'ont pas été intégralement relues dans cet audit ; les références GitHub et le rapport précédent constituent la base disponible. Les études métier ci-dessous sont des scénarios contractuels, pas des entretiens empiriques.

## 213.3 Inventaire de couverture : partir de l'offre utilisateur

Légende : E = mécanisme propriétaire observé ; P = couverture Platform partielle ou à qualifier ; S = spécification nécessaire avant développement ; X = reste chez l'utilisateur ou dans l'administration technique. E ne signifie pas opérationnel ni testé.

| ID | Service rendu / matière à gouverner | Owner(s) | Travail Platform attendu et frontière | État |
|---|---|---|---|---|
| F01 | Identité, inscription, compte, session | Accounts, Authorization, Trust | Politiques d'accès, assistance ciblée, sécurité et investigation autorisée ; le compte reste à la personne | E/P |
| F02 | Organisations, équipes, groupes, huit archétypes métier | Organizations, Groups, Authorization | Gouvernance des règles communes, vérification, lifecycle et recours ; pas de gestion quotidienne du Space | E/P |
| F03 | Responsabilités internes Makolo | Authorization | Demande, attribution, durée, révocation, revue et audit des mandats Platform | E/S |
| F04 | Fonctionnalités et limites du produit | Subscriptions FeatureDefinition et owners d'enforcement | Catalogue des capacités natives et réellement installées ; définition des droits et limites ; pas de feature fictive | E/P |
| F05 | Offres et abonnements | Subscriptions | Préparer, versionner, composer, tarifer, publier, retirer et suivre les offres Profile/Space | E/P |
| F06 | Acquisition et changements d'offre | Subscriptions, Requirements, Payment | Reviews, exceptions, transitions, support, conséquences et audit ; achat et paiement restent chez le titulaire | E/P |
| F07 | Connexions externes | Interoperability, Intelligence, adapters propriétaires | Installer par livraison technique, configurer, tester, publier, distribuer, suspendre et observer ; consentement individuel hors Platform | E/S |
| F08 | Actions, extensions, webhooks | M7 registries, owners, Domain Events | Gouverner le catalogue installé, surfaces autorisées, déclenchements et conséquences ; pas d'exécution arbitraire | E/S |
| F09 | Découvrir, recherche, opportunités | Opportunities, Discovery, Topics, Geography | Sources, qualité, provenance, curation, taxonomies communes si owner et autorité établis ; pas d'IA nouvelle | E/P |
| F10 | Territoires et lieux | Geography | Référentiels partagés légitimes, couverture observée ; les lieux propres à un Space restent sous son autorité | E/S |
| F11 | Now, En cours, Mark, Démarches | Activity, Journey, Preparation, Discovery | Observer les blocages agrégés, diagnostiquer un cas autorisé ; ne pas décider les intentions d'un Profile | E/S |
| F12 | Prérequis, formulaires, ressources et readiness | Requirements, Questionnaires, PersonalAssets, Preparation, Proof | Gouverner seulement les définitions communes dont Makolo est propriétaire ; aucune copie de documents privés ni readiness parallèle | E/S |
| F13 | Activités et occurrences, huit métiers | Activity et verticales Events, Services, Transport, Funding, Obtention et autres owners | Politiques communes, modération et investigation ; la configuration métier de chaque activité reste à son porteur | E/P |
| F14 | Jour J, Live, accès, scanners, capacité et placement | Operations, Access, Capacity, Scanner et owner Placement | Incidents et fiabilité globale, investigation bornée ; ne pas gérer une file terrain sans mandat du porteur | E/P |
| F15 | Commerce, commandes et transactions | Commerce, Payment | Politiques communes applicables, disponibilité des moyens de paiement, anomalies et rapprochement légitime | E/S |
| F16 | Reconnaissance, avantages et récompenses | Recognition, Loyalty, Partners selon propriété | Politiques, simulation, publication, catalogue Makolo et audit ; pas de confusion argent/crédits ni programme local absorbé | E/P |
| F17 | Confiance, vérifications, preuves, signalements | Trust | Files, décisions, conséquences, recours selon contrat ; preuves ouvertes explicitement et seulement au besoin | E/P |
| F18 | Conversations, notifications et automatisations | Conversations, Notifications, Automation | Paramétrer les mécanismes globaux réellement propriétaires ; superviser livraisons, incidents et règles ; pas de lecture générale des messages | E/P |
| F19 | Partage, passeports, présentation, documents | Sharing, Presentations, PersonalAssets | Gouverner les modèles publics officiels si propriétaire ; ne pas modifier les thèmes ou pièces privés de tiers | E/S |
| F20 | Assistance | Operations, owners concernés, Conversations si contrat | Incident existant, recherche autorisée, orientation, suivi ; une file de demandes support distincte exige son contrat | E/S |
| F21 | Qualité produit et pilotage réseau | Analytics, Growth, Geography et owners | Mesures de réussite et blocages avec population, période, couverture et droit établis | E/S |
| F22 | Système et continuité | Operations, Domain Events, providers, infrastructure | État, incidents, disponibilité, diagnostic et procédures sûres ; pas de relance générique | E/P |
| F23 | Gouvernance et contrôle | Authorization, Trust, Subscriptions, Recognition, autres owners | Politiques versionnées, décisions, responsabilités, audit et recours | E/P |
| F24 | Sécurité et protection des données | Accounts, Authorization, Trust, owners, infrastructure | Sécurité des accès, incident et droits de protection selon procédure établie ; pas d'extraction générale de données | E/S |
| F25 | Publications, promotions, partenariats et CRM | Promotions, Partners, Growth, CRM, owners | Gérer uniquement les campagnes et relations dont Makolo est responsable, si contrat Platform ; celles des Spaces restent chez eux | E/S |
| F26 | Configuration framework, secrets, migrations et forensic | Django Admin / ingénierie | Maintenance technique, procédures exceptionnelles, aucun CRUD métier de convenance | X |
| F27 | IA et agents intelligents | Intelligence et futurs owners | Préserver acquis et frontières, aucune nouvelle intégration IA maintenant | X |

Ce catalogue est la matrice cible de couverture, pas un ordre de créer 27 modules. F10/F12/F19/F25 nécessitent de distinguer un référentiel ou un service officiel Makolo d'un contenu appartenant à un utilisateur. L'existence du modèle seul ne justifie ni écran ni droit Platform. Pour chaque F, compléter la fiche : parcours utilisateur source, opérateur responsable, données, service owner, routes, permission exacte, tests, migration éventuelle, couverture effective et preuve de recette. Lorsque le contrat propriétaire n'est pas établi, ne pas implémenter une mutation spéculative.

## 213.4 Spécification détaillée : atelier Offres et abonnements

Réutiliser FeatureDefinition, SubscriptionPlan, PlanVersion, PlanBenefit, PlanEntitlement, PlanVersionBillingTerms, Subscription, SubscriptionItem, EntitlementGrant, SubscriptionTransition, SubscriptionRequirementAssessment et SubscriptionBillingObligation. Services publish_plan_version/retire_plan_version et resolve_effective_entitlements/resolve_entitlement ; routes Operations subscriptions/catalog, versions/edit/publish/retire, benefits, entitlements, requirements, support, reviews et grants. Les écrans ne doivent pas exposer ces noms comme langage de travail.

Parcours catalogue : liste recherchable et filtrable par cible, statut, type ; ouvrir une offre et ses versions ; créer un brouillon Profile/Space, offre principale ou complément selon types supportés ; nom et description, présentation, avantages, fonctionnalités et valeurs typées, conditions, mode d'acquisition, prix/devise/période et règles de facturation réellement supportées ; aperçu tel que le titulaire le verra ; validation complète par owner ; confirmation, publication, retrait et historique. La définition technique d'une feature (enforcement, type, agrégation, usage provider) n'est pas un simple texte commercial modifiable librement. N'exposer la création de nouvelles features qu'avec enforcement réellement implémenté et procédure owner ; pas de droit fictif.

Avantage présenté ≠ droit effectif. Prix ≠ paiement. Éligibilité ≠ possession d'une preuve. Un brouillon ne peut être souscrit. Une version publiée reste immuable selon owner ; nouvelle version pour changement structurel. Ne jamais changer rétroactivement les conditions d'un abonné ni le faire migrer sans transition contractuelle. Avant publication, vérifier la prochaine version, les dépendances, conditions de facturation, droits, compatibilité et conséquences. Ne pas inventer une obligation de validation indépendante si non contractualisée ; proposer une séparation lorsque risque justifié.

Parcours gestion : recherche bornée des abonnements par référence et titulaire autorisé ; état actuel et version, historique, droits effectifs et provenance, conditions non satisfaites, obligation de paiement et résultat owner ; décision de review, attribution/révocation d'un droit exceptionnel, traitement des transitions selon permissions distinctes. Le grant-only n'hérite pas de la recherche globale ni de la création arbitraire. Les listes bornées de 30/40 objets du hub actuel sont des aperçus, pas le catalogue complet ; raccorder pagination, recherche et destinations de travail réelles. Vérifier les formulaires de facturation et de création de features plutôt que supposer leur couverture à partir des classes.

Autorités existantes : platform.subscriptions.catalog.view/manage, platform.subscriptions.view/manage, platform.subscriptions.grants.manage, platform.subscriptions.reviews.manage. Ne pas confondre ces droits avec SPACE_SUBSCRIPTION_MANAGE. Les achats, paiement, résiliation et factures personnels/collectifs restent chez le titulaire. L'obligation et le paiement canonique sont liés, jamais dupliqués par Platform.

Recette verticale obligatoire : un opérateur prépare et publie une offre test ; la même version apparaît au Profile/Space éligible dans son catalogue ; l'utilisateur souscrit par son parcours existant ; le droit effectif est calculé par Subscriptions ; le changement est observable par l'opérateur autorisé ; retrait/version suivante n'altère pas les droits historiques hors transition ; refus de publication invalide, concurrence, double commande, droit insuffisant, version périmée et conditions non remplies. Aucune transaction réelle en recette. Les clients Web et Flutter existants doivent consommer le même contrat ; pas de développement Flutter Platform.

## 213.5 Spécification détaillée : atelier Connexions, services et extensions

### Concepts à distinguer

- Définition technique d'un fournisseur/adaptateur : code effectivement livré et enregistré, fonctions supportées, domaine propriétaire.
- Capacité : service rendu à un utilisateur ou au système (rechercher, lire un document, importer, synchroniser selon contrat). Une capability M7 technique n'est pas automatiquement une feature commerciale Subscriptions.
- Configuration globale : instance d'une connexion administrée pour Makolo, environnement, état, paramètres et références de secrets ; persistance chez l'owner.
- Publication/distribution : politique rendant une capacité réelle accessible à un public, territoire ou offre, selon droits supportés ; distincte de la configuration de credential.
- Connexion individuelle : consentement et compte d'un Profile ou d'un Space. Le credential et le contenu restent chez leur titulaire/owner.
- Action : contrat d'exécution autorisé, entrée/sortie, effet, idempotence et audit. Extension : composition de surfaces/actions déclarées. Webhook : livraison d'événements explicitement autorisée, sans exposition des payloads privés.
- Entitlement : condition d'accès/limite calculée par Subscriptions, pas une permission d'administration et pas un consentement externe.

M7 reste provider-neutral. Intelligence.ProviderConnection / ProviderCredential / IntelligenceRoute restent propriétaires de leurs protocoles actuels, pas une table universelle pour Drive, paiement ou calendrier. Les adapters Payments, géocodage, notifications et autres restent chez leurs owners. Ne pas ajouter un type dans ProviderProtocol pour faire croire à une intégration. Réutiliser ConnectionRef, scopes, registries et Z16. Vérifier le catalogue effectivement installé au runtime. L'enregistrement d'un adaptateur nécessite une livraison de code revue, pas l'exécution de scripts ou URLs arbitraires saisis dans Platform.

### Parcours opérateur

1. Catalogue : distinguer installé, configurable, configuré, testé, publié, suspendu et indisponible. Ces états sont sémantiques, à composer à partir des faits owners ; pas d'enum ou table imposée.
2. Ouvrir une intégration : description humaine, usages possibles, public, owner, état, configuration existante, fonctions réellement supportées, dépendances et coût/quota si mesurés.
3. Configurer : paramètres non sensibles validés par l'adaptateur, environnement, référence de credential, options permises, scope ; création/édition seulement par service owner et permission. Réutiliser le mécanisme chiffré lorsque pertinent. Rotation/révocation par workflow protégé, jamais lecture du secret. Les secrets d'infrastructure demeurent hors UI métier.
4. Vérifier : test non destructif borné et observable, sans données privées ni appel payant non approuvé ; résultat daté, erreur sûre, distinction test réussi et service publié.
5. Distribuer : préparer une politique d'éligibilité et exposition Profile/Space ; relier aux FeatureDefinitions existantes si le domaine possède un enforcement réel ; vérifier territoire/offre/public, quotas, consentement et effets ; publier une capacité uniquement si son adaptateur et son parcours utilisateur sont réellement disponibles.
6. Utiliser : l'utilisateur découvre uniquement les capacités disponibles à son contexte et peut autoriser sa connexion personnelle/collective lorsque nécessaire. Une capacité gérée avec credential global peut être utilisée via le service owner au bénéfice d'un utilisateur sans révéler la connexion administrative ni lui accorder platform.manage.
7. Superviser : disponibilité observée, consommation/quota/coût si enregistrés, erreurs, incidents, version, état de consentement minimal lorsque légitime. Pas de lecture des documents, recherches ou messages individuels sans besoin et autorité.
8. Suspendre/retirer : distinguer retrait du catalogue, révocation individuelle, indisponibilité technique et désactivation globale ; évaluer travaux en cours, obligations et repli ; notifier les personnes concernées selon contrat ; conserver les références et historiques nécessaires. Pas de transfert automatique de données entre fournisseurs.

### Autorité et sécurité

L'autorité actuelle platform.manage couvre la projection administrative de connexions Platform ; Z16 ne sépare pas use/manage. Ne pas étendre ce droit à tous les utilisateurs. Spécifier et faire approuver des permissions fines de consultation, configuration, publication et exploitation lorsqu'elles sont réellement nécessaires ; Authorization reste le seul owner. Un droit d'usage effectif dépend de la disponibilité de la capacité, du contexte, du droit métier, de l'entitlement éventuel, de la connexion et du consentement, vérifiés côté serveur à chaque action. Un opérateur Platform ne peut administrer la connexion privée d'un Space du seul fait de son mandat Platform. La capacité globale publiée ne doit pas exposer ses credentials ni son endpoint interne.

Les connexions externes doivent utiliser des adaptateurs approuvés, politiques réseau et destinations contrôlées, validation des entrées, limites de temps/consommation, sécurité OAuth et révocation, minimum disclosure et audit des mutations. Ne pas créer de proxy HTTP ou webhook générique ouvert. Protection contre les fuites de secrets, redirections et accès réseau non autorisés ; sécurité testée sans divulgation de détails sensibles. Les credentials sont écrits via un canal protégé et jamais renvoyés au navigateur, logs ou exports. Les réponses privées sont no-store.

### Cas concrets et statut

Tavily : protocole TAVILY_SEARCH déclaré, WEB_RESEARCH dans Intelligence ; vérifier adaptateur, routage, disponibilité, coût et contrat d'usage avant publication. Une recherche Web non IA peut être étudiée sans déclencher de génération, embeddings ou agents. Ne pas supposer que le provider est actif ou financé. Si l'usage requiert une IA reportée, rester hors cycle.

Google Drive : besoin de mobilisation de documents externes dans les ressources/préparation/démarches ; vérifier d'abord si un adaptateur existe réellement. Sinon écrire contrat propriétaire d'import/référence, OAuth consentement, portée minimale, droits d'accès, révocation et synchronisation avant implémentation. Un document disponible dans Drive ne satisfait pas automatiquement un Requirement. Pas d'accès aux fichiers privés depuis Platform. Ne pas annoncer Drive actif tant que la tranche complète n'est pas démontrée.

Autres intégrations : calendrier, paiement, cartographie, notifications, stockage, services métiers — auditer leurs adapters et propriétaires, ne pas les absorber dans Intelligence. Priorité à celles déjà utilisées par Makolo et dont l'administration produit est justifiée. Aucun catalogue commercial externe ni marketplace arbitraire dans ce cycle.

### Contrats de données et recette

Étendre les projections Z16 sans casser leur scope : catalogue publié autorisé distinct des connexions privées ; disponibilité, connected, usable, manageable demeurent distincts. Une action doit être liée à sa capacité, à son owner, à la connexion pertinente (pas simplement « n'importe quelle connexion utilisable »), à l'autorité, à l'entitlement si applicable, à la fraîcheur et au consentement. Les DTO ne sérialisent ni handler, callable, credential ni payload privé. Les registries génériques actuels peuvent être vides ; le frontend ne fabrique aucune ligne. Le besoin éventuel de persistance de politique de distribution et versionnement doit être justifié par le domaine propriétaire et comparé aux relations/entitlements existants avant migration.

Recette verticale : adaptateur réellement installé en environnement de test, configuration par opérateur autorisé, vérification non destructive, publication à un public test, apparition dans le catalogue Profile/Space éligible, consentement si requis, action owner avec résultat vérifiable, refus autre Profile/Space, droit révoqué, entitlement absent, secret invalide, désactivation et absence de fuite. Tester quotas et coûts seulement lorsqu'un contrat les définit. Aucun accès réseau externe payant non approuvé. Une maquette, un registre in-memory ou un statut vert ne suffit pas.

## 213.6 Autres ateliers métier et parcours de travail

**Gouvernance des autorités.** Liste des opérateurs autorisés, identité, mandat actuel, portée, origine, expiration et historique ; parcours demande/octroi/révocation via Authorization, pas de simple modification Role. Distinguer responsabilité Assignment et autorité Mandate ; Team/Group sans autorité implicite. Exiger règles d'attribution, interdiction auto-élévation, indépendance si nécessaire, revalidation immédiate sur POST. Le service grant_platform_role existant est une fondation, non preuve d'un workflow complet. Définir la politique de délégation et les permissions manquantes avant mutation.

**Recognition et économie.** Règles, conditions, avantages, récompenses, achievements, simulation, version, calendrier de publication, effets sur utilisateurs, audit. Réutiliser recognition.governance_services, fingerprint exact de configuration et preuve de simulation ; aucune réutilisation d'une ancienne confirmation. Les crédits de Recognition ne sont pas de l'argent ni des crédits achetés d'un produit futur. Les programmes Loyalty/Partners propres aux Spaces restent à leurs owners.

**Finance et moyens de paiement.** Séparer économie Makolo, fonds des utilisateurs et des Spaces, facturation de la société. PaymentObligation, Payment, Refund, PaymentEvent, FinancialAllocation/Line, LedgerEntry et FundsCustody existent ; ne pas déduire de leur présence un droit financier global. Étudier configuration des moyens de paiement effectivement supportés, tarifs et commissions contractuels, rapprochement, obligations, anomalies, remboursements autorisés, séparation des responsabilités et audit. Aucun changement direct de solde, remboursement ou allocation dans Platform sans service et autorité explicitement définis. Comptabilité générale et secrets techniques hors Platform. Les utilisateurs continuent leurs transactions dans leur expérience.

**Référentiels et contenu commun.** Topics, Geography, modèles officiels de présentation, définitions communes de Requirements et autres ressources dont Makolo est réellement propriétaire. Étudier création, révision, publication, fusion, retrait, dépendances et traductions selon chaque owner. Ne pas faire un CMS générique ; ne jamais administrer un document, formulaire, lieu ou thème d'un Space à sa place. Les référentiels techniques immuables restent dans code/migrations lorsque c'est leur contrat.

**Curation et réseau.** Opportunités, sources, provenance, vérification, révisions, submissions, rapprochement, fusion et retrait ; distinguer fait déclaré/observé/vérifié/déduit. Préserver Journey en cours et historique lors de révision selon owner. Étudier couverture territoriale et sujets avec dénominateur et données manquantes ; ne pas confondre nombre de lieux et couverture. Aucun algorithme IA nouveau.

**Confiance et modération.** Files de vérification, signalements, litiges, preuves protégées, décisions admissibles, recours et rétablissement lorsque owner le prévoit. Distinguer suspicion et constat. Event n'est qu'une verticale ; toute extension de modération Activity nécessite son propre contrat. Un opérateur ne possède pas l'autorité du Space. Pas de suppression de données comme sanction implicite.

**Assistance et investigation.** Partir d'un problème concret : identifier la cible et contexte autorisés, examiner les faits et conséquences, orienter vers l'owner, créer/suivre un incident lorsque justifié. OperationsIncident SUPPORT existe mais n'est pas un ticket universel. Une file Support persistante, assignation, délais, communication et escalade nécessitent décision propriétaire. Pas de lecture générale des conversations, impersonation, recherche PII universelle ni accès à des preuves sans permission.

**Opérations et système.** Signaux→situations→traitement et suivi. Incidents, notifications, automatisations, workers, Domain Events, services externes, disponibilité. Afficher l'origine d'un signal critique ; distinguer inconnu et sain. Les volumes ont période, population et provenance lorsqu'établies. Ne pas inventer une relance ou une file : raccorder au parcours owner, ou identifier l'écart. Les paramètres de règles globales doivent être distingués des automatisations propres aux Spaces. Infrastructure, déploiements, migrations, secrets, logs profonds et réparations rares restent dans leurs outils.

**Pilotage produit et territoire.** Mesurer les actions effectivement accomplies, obstacles, délais, qualité des sources et disponibilité ; pour chaque mesure définir question, population, dénominateur, fenêtre, couverture, droit, rétention. Réutiliser analytics_app.canonical (journey_funnel, access_summary, commerce_summary, payment_summary, capacity_summary), sans extrapoler une mesure activité/Space à tout Makolo. Pas de score global inventé, de surveillance individuelle ni de KPI décoratif. La définition des droits d'agrégation Platform et de la couverture territoriale est encore ouverte.

**Journal et contrôle.** Intervention humaine, cible nommée lorsque établie et autorisée, acteur, moment, motif, changement, résultat et conséquence. Conserver les traces owner ; regrouper seulement avec corrélation fiable. Pour les nouvelles interventions, auditer la corrélation existante avant ajout. Une trace historique sans nom peut afficher référence et lien autorisé ; un nom courant ne doit pas être présenté comme nom historique. Les deux traces de la recette ne doivent pas être supprimées ni fusionnées par heure. Le motif de démonstration « thhh » ne prouve pas à lui seul une règle de validation insuffisante ; tester la pertinence métier des exigences de motif.

## 213.7 Architecture de l'information et UX Web

Organiser le travail autour de quatre familles (proposition à qualifier par scénarios) : **Produit et services** (offres, capacités, connexions, référentiels et curation) ; **Gouvernance** (autorités, politiques, économie, confiance) ; **Exploitation** (assistance, opérations, système, journal) ; **Pilotage** (qualité et réseau). Vue d'ensemble et investigation sont transverses. Ce ne sont pas des menus obligatoires. Un opérateur limité ne voit que ses parcours réels, pas la taxonomie complète. Conserver les liens profonds existants et réutiliser les vues propriétaires ; intégrer les parcours Operations Subscriptions au shell Platform sans deuxième moteur.

Identité et session visibles ; distinguer nom/identifiant, responsabilités humaines établies, droits et navigation. Le bouton « Mes responsabilités » ne doit pas simplement répéter les modules techniques, et « Mes capacités » ne doit pas répéter la sidebar. Vue d'ensemble répond à ce qui demande attention, y compris revue de publication, vérification, incident ou décision selon droit ; ne pas reproduire les pages spécialisées. Offres et connexions sont des ateliers de préparation et publication, pas uniquement des tableaux de consultation. L'opérateur doit pouvoir accomplir son travail sans passer par Django Admin pour les opérations métier ordinaires.

N1 attention et orientation ; N2 compréhension et travail contextualisé ; N3 détail et action owner autorisés. Les titres et menus utilisent la même terminologie. Les codes, noms de modèles et justifications d'architecture restent dans documentation/profondeur technique. Montrer la fraîcheur et les limites lorsqu'elles changent une décision. Préserver les acquis de la révision : Mark, identité, gestion de session, navigation sticky, contrôles responsives et libellés humains. Traiter PL-001–036 avec déduplication ; notamment journal cible/corrélation, colonne stable, signal critique contextualisé, statistiques système, parcours des connexions, redondances et couverture réelle. Les données de démonstration restent identifiables.

Réemploi prioritaire des primitives et partials Web existants, design tokens scoped, pas de framework ou bundle concurrent. Les tables, listes, formulaires, filtres, dialogues, menus et confirmations suivent Interaction Grammar lorsqu'intégrée. Web desktop/tablette/compact, accessibilité clavier et focus. Présentation compose les données acquises ; serveur décide. Aucun stockage local de dossiers opérateur sensibles ni outbox de décision forte.

## 213.8 Contrat de livraison et qualification

| Lot | Objectif et dépendance | Acceptation |
|---|---|---|
| F0 | Inventaire exhaustif par parcours Personnel/Espace, matrice F01–F27, vérification des sources, tests et collisions | chaque service classé réutiliser/raccorder/corriger/compléter/hors périmètre/arbitrage ; preuve par fichier et parcours |
| F1 | Identité et autorité, contrat des permissions manquantes | acteurs et mandats vérifiables, aucun droit implicite, refus/révocation testés |
| F2 | Atelier Offres et abonnements, priorité | création/version/publication → même offre chez utilisateur → droit effectif et support ; propriétaires préservés |
| F3 | Atelier Connexions et capacités, priorité | catalogue réel, configuration sécurisée, publication et usage d'une capacité non IA de bout en bout ; décisions owner/autorité closes |
| F4 | Référentiels officiels, curation, confiance, modération | parcours versionnés et décisions owner, frontières Space respectées |
| F5 | Gouvernance, Recognition et économie | politiques, simulation, publication et audit ; finance uniquement après contrat de périmètre |
| F6 | Assistance, investigations, opérations, système | traitement et diagnostic contextualisés ; limites réelles et no-secret |
| F7 | Pilotage qualité/réseau et audit transversal | définitions et droits établis, aucune métrique ou corrélation fictive |
| F8 | Consolidation UX Web et raccordements de tous les ateliers | parcours réels, composants réutilisés, aucune duplication, recette représentative |
| F9 | Qualification et réception | tests, CI, PostgreSQL, sécurité, E2E, accessibilité, recette humaine et vérification main après merge autorisé |

Les lots sont des responsabilités et gates, pas une obligation de reconstruire. Les corrections indépendantes peuvent avancer pendant les arbitrages métier. Le travail actuel de #539 constitue l'acquis de départ ; ne pas effacer les modifications eac8845, ne pas interrompre les CI. Rapprocher les travaux #522/#536/#538 avant modification des surfaces communes. Chaque lot a un owner intégrateur, base SHA, scope, interdits, preuves et état. Aucun merge direct main, aucun déploiement ni changement des droits réels dans ce contrat documentaire.

Tests : catalogue/connexion publiée et visible dans la même BDD par le titulaire éligible ; version et transition contractuelles ; permissions use/manage séparées selon contrat ; refus d'un compte sans mandat, accès direct, IDOR, CSRF, révocation, concurrence, double soumission, état périmé, transaction rollback, secret absent, non-régression Profile/Space. Django check, makemigrations --check, migrations historiques, PostgreSQL selon contraintes, Security/API Contract, build Web, E2E et accessibilité. Fixtures multi-opérateurs distinctes, cas réels représentatifs mais synthétiques, environnement de recette isolé, aucun paiement/appel externe réel non approuvé. Les tests verts ne remplacent pas l'évaluation du travail utilisateur.

Décisions à arbitrer avant extension : permissions de gestion/publication des connexions et de leur usage distinctes ; owner et représentation de la politique de distribution ; quotas et facturation des services externes ; règles de délégation et attribution indépendante ; politique des référentiels communs ; finance/rapprochement ; owner Support et SLA ; métriques et autorité globale/territoriale ; rétention/audit sensible. Ne pas transformer ces besoins en placeholders. Les capacités déjà contractualisées peuvent être raccordées sans attendre.

**Critère fondamental de réception :** un responsable peut préparer et publier un moyen d'action, le titulaire autorisé peut effectivement l'utiliser dans Makolo, et les responsables peuvent en gouverner les conséquences, avec les mêmes faits et la même BDD, sans contourner les propriétaires métier ni Django Admin technique. La simple présence de pages de lecture ne constitue pas une Platform complète.
