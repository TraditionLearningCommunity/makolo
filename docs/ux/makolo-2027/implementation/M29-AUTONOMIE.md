# M29.1/2/7/8 — qualification de l'autonomie runtime et des profils d'installation

**Base vérifiée** : PR [#522](https://github.com/TraditionLearningCommunity/makolo/pull/522), `59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0` ; main `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Le correctif est limité au garde de qualification et à ses tests ; les workflows sont réservés à M29.3–6, sans changement des services/applications, des contrats, des dépendances ni des migrations. Ce complément explicite les constats M29 du [plan directeur](README.md), pas une nouvelle architecture concurrente. Ne jamais confondre autonomie opérationnelle, autonomie de connaissance et séparation physique des bases.

Sources : [AGENTS](../../../../AGENTS.md), [README](../../../../README.md), [Mobile](../../../../mobile/README.md), [blueprint](../../../architecture/makolo-domain-blueprint.md), [runbook](../../../operations-runbook.md), [autonomie phase II](../phase-2/08-AUTONOMIE-ARBITRAGES.md), décisions D05/D17/D18, P2D09 et E09 de la [matrice](../10-MATRICE-DECISIONS.csv), [registre fonctionnel](../../../implementation/functional-completion-2026-12-28/ETAT-CONSOLIDE.md). Contrats [Prospecteur](../../../architecture/prospector.md), [Observer](../../../architecture/observer.md), [Interpréteur](../../../architecture/interpreter.md), [Résolveur](../../../architecture/resolver.md), [Orchestrateur](../../../architecture/orchestrator.md), [Projecteur](../../../architecture/projector.md), [Mayele V2](../../../architecture/mayele-intelligence-system.md). Le runtime et la migration priment sur les états historiques de ces textes.

## Frontières réellement constatées

Comparaison Git ciblée des répertoires actor/Mayele/recherche/Intelligence, `config/`, profils `requirements*.txt` et `core/personal_surface_orchestration.py` entre main et le HEAD étudié : aucun changement dans les packages des acteurs 1–5/7, Mayele, web_research, research_missions ni le profil agents/dev. Les deltas portent sur la configuration/ASGI/URLs, les connexions et contrôles du domaine Intelligence et les versions/deps du profil Web (Channels/Redis/Daphne, ReportLab/Babel notamment ajoutés ; pas de navigateur d'acquisition ajouté). Cette comparaison ne certifie pas tous les 2310 fichiers modifiés dans la PR.

| Frontière | Rôle et implémentation | Dépendance / déclenchement effectif | Stockage, autorité, limite |
|---|---|---|---|
| Makolo | Django domaine owner, API (`core/api/`, `discovery/api/`...), Web/templates, client Flutter | `manage.py`, `config/wsgi.py`, `config/asgi.py`, `config/settings.py`, `requirements.txt` ; HTTP sans Redis si realtime désactivé | SQLite dev/PythonAnywhere historique, PostgreSQL selon configuration ; Flutter propre store scoped, aucune vérité métier remplacée. |
| Molongo | Système formel de représentation/calcul distinct, pas de package `molongo/` suivi dans cette révision | `core/personal_surface_orchestration.py`: trois fonctions de passage **identitaire** Now/En cours/Découvrir ; appels depuis `core/api/personal_projections.py` et `discovery/api/composition.py` ; pas de calcul externe | L'autonomie de Makolo est conservée par les projections propriétaires. Pas de remplacement par un moteur fictif. |
| Mayele | Package séparé `mayele/`: acquisition, cognition, identity, knowledge, observation, common ; contrat V2 distinct du pipeline historique | `mayele/requirements.txt` est seulement commentaire stdlib ; aucun import Mayele provenant des autres packages dans l'inventaire AST ; aucun AppConfig Mayele | Ne pas inférer une base ou un runtime final Mayele d'un pipeline qui lui ressemble. Les travaux Mayele eux-mêmes restent hors mandat. |
| Intelligence | Gateway/routing/provider factory, gestion des connexions et API, `intelligence/runtime.py` | Import de contrats/runtime possible et réel depuis Discovery/Interoperability/Organizations/Core ; activation fournisseur seulement sur route activée, portée et secret valide via registry | `ProviderConnection`, `ProviderCredential`, `IntelligenceRoute` ; ces modèles/connexions restent disponibles. Importer Python n'est pas démarrer un fournisseur. Pas de nouvelle IA. |
| Prospecteur | `prospector/runtime.py`, adapters queue/domain scope ; cible/port vers Observer | `prospector/django_runtime.py` compose Crawlee et tldextract, appelé explicitement par outils acteur ; `prospector_frontier_plan`, `prospector_live_pilot` et autres commandes | 8 modèles `prospector_storage` (frontier, checkpoints, budgets, feedback). Port de handoff ; pas de fait métier déduit d'une cible. |
| Observateur | `observer/django_runtime.py`, ports acquisition, HTTP/browser/adaptive ; command `observer_worker` | Queue Crawlee et `observer/adapters/playwright_browser.py` ; Chromium explicitement installé pour profil Browser, non pour Web. Pas de worker au démarrage WSGI/ASGI | 8 modèles `observer_storage`: observations, attempts, blobs, artifacts, references, scope ; fichiers sous `MAKOLO_OBSERVER_ARTIFACT_ROOT`. Observation ≠ fait. |
| Interpréteur | `interpreter/django_runtime.py`, extraction déterministe + enrichissement d'intelligence optionnel | `interpreter_worker` explicite ; déréférence matériaux Observer, feedback Prospecteur ; profil Web suffit aux imports de ce programme (workflow dédié utilise base), pas de runtime acquisition | 3 modèles `interpreter_storage`; résultats candidats, non vérités ; registry vide ne fournit pas un fait inventé. |
| Résolveur | `resolver/django_runtime.py`, `DeterministicResolver`, catalog/normalization | `resolver_worker` explicite ; lecture Interpréteur/Observer et domaines canoniques, feedback Prospecteur ; profil Web en workflow dédié | 2 modèles `resolver_storage` : Résolution/assertions ; aucune écriture propriétaire par une assertion seule. |
| Orchestrateur | `orchestration/activity_owner.py`, `resolved_material.py` ; aucun AppConfig/worker général nouveau | Service applicatif distribué ; l'adapter Activity appelle le service owner sous Permission, verrou et autorisation explicite de provenance ; pas de correction automatique par le simple signal externe | Pas de base générale propriétaire ; refus/review sans source autorisée. Préserver outbox/Domain Events et Autopilot existants. |
| Projecteur | `projector/services.py`, mapping, `UniverseProjectionPort`, AppConfig | `projector_rebuild` explicite, projection depuis snapshot canonique d'Occurrence/change signal ; aucun moteur Molongo exigé | Traduit le fait canonique en snapshot/delta, ne modifie pas ce fait, pas de nouveau modèle de vérité. |
| Research missions / web research | `research_missions/contracts.py`, `web_research/` | Ports et services de recherche; Discovery Assistance peut solliciter ce dispositif, distinct du parcours déterministe owner | Ne pas supprimer une capacité assistée ni simuler une recherche en son absence. |

Inventaire AST des imports absolus de production (hors tests/migrations, docs, mobile et assets). Quatre fichiers seulement importent directement les bibliothèques auxiliaires : `observer/django_app/management/commands/observer_worker.py` et `prospector/adapters/crawlee_queue.py` (Crawlee), `observer/adapters/playwright_browser.py` (Playwright), `prospector/adapters/domain_scope.py` (tldextract). L'inventaire statique signale aussi les dépendances aval légitimes : Observer → contrats Prospecteur (4 fichiers), Interpréteur → Observer (3), Résolveur → Interpréteur/Observer (3/2), Orchestrateur → contrats Résolveur (2). Il ne prouve pas à lui seul l'absence d'import dynamique ; le test de démarrage ci-dessous exerce réellement les entry points.

### Pourquoi les apps de stockage restent installées

`config/settings.py` enregistre explicitement les labels prospecteur, observateur, interpréteur, résolveur et Intelligence. Leurs AppConfig ne possèdent pas de `ready()` démarrant un worker. Les migrations `interpreter/django_app/migrations/0001_initial.py` dépendent de `observer_storage.0003_http_scope_runtime` ; `resolver/django_app/migrations/0001_initial.py` dépend de `interpreter_storage.0001_initial`. Retirer des apps pour afficher « autonome » déformerait le graphe de migration et pourrait perdre l'accès aux données. Le probe conserve donc un modèle sentinelle de chaque app ; les 24 modèles des cinq apps ont été recensés après vrai démarrage (8+8+3+2+3=24).

## Installations : garder les profils existants, mesurer le delta

| Profil/outillage | Responsabilité | Décision |
|---|---|---|
| `requirements.txt` | Django Web/API, WSGI/ASGI, migrations et CI ciblée métier ; Vercel via `pyproject.toml` ; PythonAnywhere via runbook | Garder ; l'absence de moteur Browser est maintenant vérifiée dynamiquement. Aucun changement de versions, y compris marqueurs Pillow Python <3.11 / ≥3.11 ; sécurité M10 demeure distincte. Python 3.13 canonique, PythonAnywhere ancien 3.10 à vérifier avant tout changement de runtime ; pilote ici Python 3.12.16, pas certification de ces cibles. |
| `requirements-agents.txt` | Profil base + `tldextract==5.3.2`, `crawlee[playwright]==1.10.1` ; acteurs acquisition / suite Django globale couvrant leurs modules | Conserver le contrat partagé et ses qualifications. Les workflows des acteurs Interpréteur/Résolveur/Orchestrateur/Projecteur utilisent déjà le profil Web ; ne pas dupliquer un autre requirements par acteur faute de bénéfice. |
| `requirements-dev.txt` | Base + Bandit/pip-audit/ruff, contrôles de sécurité et dev | Garder séparé du serveur. Ne pas éteindre audits base/agents distincts ni modifier le blocage Pillow. |
| `package.json`, `package-lock.json` | Frontend build et **Playwright Node E2E** (dev @playwright/test/axe) | Ne pas confondre avec Python Playwright de l'acquisition ; tests web via `npm ci`/`npm run test:e2e`. Aucun besoin d'installer l'acquisition pour E2E. Le navigateur Chromium de recette ne prouve pas que le worker Observer tourne. |
| `mobile/pubspec.yaml` + lock | Flutter/Dart et dépendances natives (Dio, Drift, platform plugins), DEV natif | Aucun Python/Crawlee/Mayele/Molongo requis dans le client. IA/fournisseurs externes non nécessaires au cœur ; transport et vérité owner demeurent. La réussite d'un build APK ou P48 ne certifie pas l'autonomie de tout appareil. |

Mesure locale réelle : environnement Python 3.12.16 Linux neuf, uniquement `pip install -r requirements.txt`, **79 distributions installées dont pip**. La résolution `pip install --dry-run --report agents-dry-run.json -r requirements-agents.txt` sur ce même profil a annoncé **23 distributions supplémentaires** : tldextract, crawlee, apify_fingerprint_datapoints, async-timeout, browserforge, cachetools, colorama, filelock, impit, more-itertools, playwright, greenlet, Protego, psutil, pydantic, pydantic_core, annotated-types, pydantic-settings, requests-file, typing-inspection, yarl, multidict et propcache. Elles n'ont pas été installées ; aucun binaire Chromium d'acquisition téléchargé dans ce profil. C'est le coût installation évité par la séparation **existante**, pas un gain nouveau de 23 packages ni une mesure de temps/bande passante CI. Il faut garder cette propriété à chaque révision des manifestes.

## Garde de qualification concret

`scripts/check_dependency_profiles.py` vérifiait auparavant les pins directs seulement. Le mode `--verify-web-runtime` conserve intégralement ce contrôle et réalise en plus :

1. refuse toute présence des bibliothèques d'acquisition (même si elles ne sont pas importées) dans le profil Web censé être seul ;
2. démarre les véritables WSGI/ASGI et le registre URL en sous-processus propre, dans un environnement synthétique SQLite temporaire, sans reprendre les variables d'origine DB/provider/secrets ; bloquer les connexions réseau et le démarrage de sous-processus via le hook d'audit Python pendant ce démarrage ;
3. contrôle que les runtimes des quatre workers et Mayele ne sont pas chargés (les modèles/contrats de stockage restent autorisés) ;
4. résout les cinq modèles sentinelles pour préserver les apps du graphe de migration.

Le contrôle ne démarre pas un serveur ni un worker ; c'est un gate de frontière, pas une recette complète, ni une sandbox de sécurité généralisable. Par défaut, l'ancien appel sans option fonctionne toujours (stdlib, vérif statique). Les quatre tests de `scripts/test_check_dependency_profiles.py` couvrent les absences/présences des bibliothèques, imports des workers/sous-modules, autorisation des imports modèle/contrat, isolation DB/provider lors du spawn. Raccordement proposé au **job existant pr-fast**, déjà installé exclusivement avec le profil Web, avec `python -m unittest scripts.test_check_dependency_profiles` et `python scripts/check_dependency_profiles.py --verify-web-runtime`. Le travail CI M29.3–6 coordonne ses propres fichiers : pas de workflow concurrent introduit ici.

### Preuves reproductibles

Checkout isolé, base locale synthétique, `DJANGO_ENV=test`, `DJANGO_DATABASE_ENGINE=sqlite`, chemins DB et médias, logs, fichiers observés et statiques temporaires ; aucun secret ni base réelle ; aucun worker lancé. Commandes :

~~~bash
python -m venv .venv
# Activer le venv local dans le shell approprié (Windows PowerShell :
# .\.venv\Scripts\Activate.ps1).
python -m pip install -r requirements.txt
python -m pip check
python scripts/check_dependency_profiles.py
python -m unittest scripts.test_check_dependency_profiles
python scripts/check_dependency_profiles.py --verify-web-runtime
# En environnement DJANGO_ENV=test et DB SQLite isolée explicitement :
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test core.test_personal_surface_orchestration core.test_now_continuation core.test_ongoing_continuation core.test_mark_receipt_continuations accounts.test_task24_identity discovery.api.test_projections
~~~

- `pip check` : PASS, aucune dépendance cassée.
- Garde statique : PASS. `manage.py check` : zéro erreur. `makemigrations --check --dry-run` : aucun changement.
- Import WSGI/ASGI initial vérifié : crawlee, playwright, tldextract, browserforge **absents** et non chargés ; observer/prospector/interpreter/resolver runtime et Mayele **non chargés** ; les 24 modèles de stockage sont enregistrés. Puis le guard avec registre URL a passé sa vérification identique.
- 4/4 tests unitaires du nouveau garde PASS ; `git diff --check` PASS.
- Suite Django owner-backed réellement terminée dans une seule exécution, avec migrations à la création de la DB synthétique puis destruction : **38/38 réussis, zéro skip/échec/erreur** (4,438 s annoncées pour méthodes, création de base comprise dans le temps total plus long).
  - Molongo : 1 test, passage exactement identitaire.
  - Now : 5 tests, bornes/fin de continuation, rejet de curseur étranger/invalide, calme seulement sur preuve et non simple horodatage.
  - En cours : 5 tests, pagination et état terminal, scope et absence légitime.
  - Mark : 9 tests, reçu consultable/téléchargeable sans provider, destination explicitement owner, idempotence/refus des contextes privés, références et continuités web/API réelles.
  - Identité : 8 tests, login normal et redirection sûre, cookie et session bornés, pas d'énumération de comptes ni transfert d'autorité par changement de contexte.
  - Discovery : 10 tests, projection de faits et relations inconnues, version/route propriétaire exacte, absence de rang et permission inventés.
  - Les warnings HTTP 400/404 vus sont des réponses aux scénarios négatifs, pas des tests ignorés.
- [Extrait de preuve synthétique](M29-AUTONOMIE-PREUVES.txt), sans identifiants de fixtures ni traces privées.

## Verdict et suite

Autonomie du démarrage Web/API et des 38 gestes déterministes sélectionnés **démontrée** dans le profil léger : il n'est pas nécessaire d'installer les dépendances de l'acquisition ni de démarrer les acteurs. La séparation déjà existante est protégée par un nouveau contrôle dynamique discriminant. Les fonctions auxiliaires peuvent évidemment requérir leurs workers, bibliothèques, réseau et données lorsque leur propre contrat est activé. Autopilot et droits/paiements/notifications ont leurs conditions propriétaires ; l'arrêt d'un worker peut retarder les effets différés, pas créer une confirmation fictive.

Ne pas déclarer acquis : qualification complète PostgreSQL, tous les gestes Web et mobile, Windows/PythonAnywhere/Vercel réel, P3.13 canonique, appareils Samsung ou absence de panne pour une connexion fournisseur activée. P48 documente des tests Flutter ciblés sur continuité/ressources/Conversation et scopes ; M10 poursuit la suite intégrée, API owner et autonomie locale. La chaîne CI reste à raccorder et vérifier sur le SHA exact par M29.3–6 ; les gains de temps runner et suppression des constructions inutiles doivent être mesurés là, pas attribués à ce seul contrôle. Aucun merge main, déploiement, worker d'acquisition, paiement ou fournisseur IA déclenché.
