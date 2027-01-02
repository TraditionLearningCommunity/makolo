# M29 — Qualification sélective, workflows et APK

## Périmètre et références

M29.3–M29.6 (candidat local à intégrer après réconciliation de P48). Main observé `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`, PR #522 `fix/discover-a-continuation-context-20261014`, base d'audit `59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0`. P48 `81b747d6535cb51a33ec955d71ac184334cd84c5` n'ajoute que cinq fichiers de tests Flutter et huit documents de qualification ; aucun conflit avec les workflows/scripts réservés. Le [plan directeur](README.md), les [décisions](../10-MATRICE-DECISIONS.md), le [registre fonctionnel](../../../implementation/functional-completion-2026-12-28/ETAT-CONSOLIDE.md), les contrats de responsabilités et les instructions AGENTS, mobile/README, blueprint et runbook ont servi de références. Pas de modification du manifeste applicatif ni des configurations Vercel/PythonAnywhere/Firebase.

Réservation : M29 CI (les sept workflows et les quatre scripts de contrôle ci-dessous), à réconcilier par le coordinateur avant écriture sur la branche. M10 conserve le code fonctionnel, [M29.1/2/7](M29-AUTONOMIE.md) le contrôle des profils de dépendances ; `ci.yml` appelle ses nouveaux contrôles sans les redéfinir. Aucun nouveau système d'orchestration externe, aucun changement de main ni de droits GitHub.

## Inventaire comparé

Main compte 22 workflows, #522 en compte 24 : 5 nouveaux (`demo-generation-validation`, `frontend-build-sync`, `now-presentation-contract`, `publish-installable-apk`, `space-metier-mt`), 3 présents sur main mais absents de #522 (`mobile-visual-golden-generate`, `now-golden-baselines`, `q4-trusted-reuse-validation`), 9 modifiés, 7 identiques. Une absence dans #522 ne suffit pas à établir qu'un contrôle historique est obsolète ; aucun de ces trois workflows historiques n'est supprimé ici.

Au HEAD audité, 19 workflows PR ont réellement été déclenchés par des changements documentaires cumulés à une PR très large. GitHub décide les paths PR sur le différentiel cumulé main/feature, non sur le dernier commit seul. La limite de 300 chemins du filtre GitHub n'est pas une preuve de non-impact. Le modèle statique des 24 workflows contient 25 étapes setup-python et 7 étapes flutter-action (avant expansion des matrices ; **ce ne sont pas des durées de runner**).

| Workflow | Responsabilité réellement lue | Décision |
|---|---|---|
| api-contract | OpenAPI, client support et fixtures C0 | conserver ; données/contrats d'API doivent requalifier |
| beta-seed | création/idempotence SQLite et PostgreSQL | conserver ; pas de confusion avec simple suite Django |
| ci | spec-kit, pr-fast, Django intégral (agents inclus), six voies PG, E2E Web, agrégat main | mutualiser les trois reconstructions Services après preuve ; maintenir le complet et ajouter contrôle autonomie |
| conversations-postgresql | conversations, migration et courses | conserver voie owner |
| demo-generation-validation | syntaxe génération et domaines des données démo isolées | conserver ; pas d'exécution production |
| frontend-build-sync | npm ci/build, écrit uniquement static/dist si désynchronisé | secours manuel ; gate non-mutant CI maintenu |
| funding-postgresql | comptes, paiements, découvertes, contrats et concurrence Funding | pilote de réutilisation contrôlée ; défaut sûr vers exécution |
| interpreter | contrat et runtime PG Actor 3 | conserver ; distinct du serveur Web |
| mobile-android-build | compilation debug DEV, validations core et artefact SHA | construction automatique unique ; union des contrôles, alias, sonde réseau séparée |
| mobile-apk | packaging DEV quick/full, deux cibles/override/Firebase explicite | garder packaging manuel, supprimer la seconde compilation automatique |
| mobile-ci | scope mobile, tooling, codegen, analyse et tests | conserver ; aucun skip par réutilisation tant que suite générale non qualifiée |
| mobile-format | format canonique, commit sur feature après contrôle et retry | secours manuel comme AGENTS ; aucun affaiblissement du gate |
| mobile-release-readiness | AAB signé et readiness release manuelles | conserver, ne pas déclencher |
| now-presentation-contract | scénarios/contrat Now, format/codegen, accessibilité/handoffs | conserver, contrat explicitement l'objet du gate |
| observer-postgresql | Actor Observer PG, Chromium par acquisitions de test | conserver distinct de Playwright Web E2E |
| orchestrator | Actor 5 sur PostgreSQL | conserver |
| projector | Actor 7 sur PostgreSQL | conserver |
| prospector-postgresql | Prospecteur PG et concurrence, profil agents | conserver |
| publish-installable-apk | récupération d'artefact et publication d'un APK GitHub Release | manuel explicite seulement, provenance et SHA exacts |
| recognition | reconnaissance PG et tests propriétaires | conserver |
| resolver | Resolver Actor 4 PostgreSQL | conserver |
| security-supply-chain | pins, pip-audit deux profils, Bandit, npm-audit, SQL adversarial | conserver ; échec Pillow demeure, aucune tolérance |
| space-metier-mt | portes MT1–MT8 Web/Django/Flutter | conserver, gates propriétaires |
| subscriptions | draft fast + voies PG catalogue/runtime, transition/sécurité, UX/concurrence | conserver ; croisement réel avec CI commerce mais qualification distincte |

Les modules `subscriptions.tests`, `subscriptions.test_s2_runtime`, `subscriptions.test_s2_grant_regressions` et `subscriptions.test_s2_concurrency` figurent dans CI/commerce et dans les voies Subscriptions spécialisées. Ne retirer aucun des deux ensembles sans preuve d'identité des contextes, ordres, IDs, invariants et gates. Les différentes installations des acteurs sur des runners isolés ne sont pas automatiquement redondantes ; le noyau Web/E2E utilise requirements.txt et Node Playwright, Observer/Prospector requirements-agents.txt et Chromium Python lorsque requis. CI Django intégrale et sécurité continuent de couvrir les profils agents. Le contrôle pr-fast réutilise le garde autonome qualifié côté M29.1/2/7.

## Réalisation 1 — preuve de qualification sélective Funding

### Un faux raccourci évité par vérification réelle

[Run Funding 52620513915](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620513915) a réellement réussi le job PostgreSQL (21:48:54–21:56:09 UTC, 7 min 15 de runner), pour `head_sha=59f420b...`. Avant P48, l'API des runs exposait `pull_requests[0].head.sha=59f420b...`. Après publication de P48, **le même ancien run** expose `pull_requests[0].head.sha=81b747d...` alors que son `head_sha` reste inchangé. Les métadonnées imbriquées décrivent donc la PR actuelle et ne fournissent pas une preuve du base/head qualifié. Le premier essai de réutilisation a refusé ce run ; cette découverte motive la preuve immuable, non un relâchement de la vérification.

Le pilote `scripts/ci_qualification_reuse.py`, appelé par `.github/workflows/funding-postgresql.yml`, sépare :

- qualification explicite `workflow_dispatch` et chemin inconnu/contrat/problème API/git : exécution complète ;
- diff cumulé intégral sans impact serveur : uniquement catégories historiquement exclues mobile/frontend/static et rapports de preuve précisément autorisés ;
- diff cumulé avec impact : une qualification passée peut être réutilisée **uniquement** pour même PR et dépôt de confiance, ancêtre exact, et delta intégral depuis celui-ci strictement limité aux preuves textuelles sous `docs/implementation/functional-completion-2026-12-28/preuves/` et ses trois registres identifiés. Les contrats propriétaires, le plan directeur, les scripts, workflows, tests et tous fichiers inconnus ne sont pas qualifiés comme rapports. Aucune décision sur le seul dernier commit.

Le job Funding complet, après réussite du vrai test, émet un JSON non-exécutable de moins de 4 Kio : run et tentative, dépôt/PR, workflow/job/étape, base/head de l'événement, commit/parents/arbre réellement extraits, hash du workflow et de la politique/tests. Le checkout doit être le merge exact de base et head. L'artefact SHA-nommé à durée limitée de 14 jours est distinct d'un APK, ne contient ni secret ni donnée réelle. Les références du run sont lues avec les seules permissions supplémentaires **actions: read** du job scope ; le ZIP d'au plus 8 Kio est sélectionné dans le bon run/dépôt/branche, SHA-256 comparée, puis le JSON borné est lu sans extraction ni exécution. Les métadonnées PR dynamiques ne servent qu'à identifier la PR et le contexte, jamais à prouver sa version historique.

Une référence doit avoir une vraie réussite du job, de l'étape Funding et de l'étape d'upload de preuve. L'identité exacte du hash de politique, des parents, du run et de la tentative est préservée. Absence, expiration, red, annulation, ambiguïté, incertitude ou nouvelle source : exécuter les tests. Ne jamais passer outre un run récent éligible rouge ; un job sauté n'est pas une nouvelle qualification. Le résumé affiche explicitement le run source et indique qu'aucune nouvelle exécution PostgreSQL n'est revendiquée. Le premier passage avec la nouvelle politique doit produire la preuve ; les anciens runs, même verts, ne sont pas réutilisés sans elle.

Aucune généralisation aux CI Django/Mobile/Security encore rouges ou incomplètes. Après un vrai succès du pilote et un report-only ultérieur, comparer les jobs réellement alloués et appliquer éventuellement cette méthode à d'autres voies avec leur scope propre. Le gain de 7 min 15 représente une durée antérieure **mesurée**, pas un gain post-candidat déjà mesuré.

## Réalisation 2 — Services PostgreSQL et autonomie

Le coordinateur M10 a reproduit la collecte des 14 labels T31/T34A/T32 : 22+32+42 = 96 IDs distincts ; leur regroupement conserve le multiset exact, mais Django regroupe les classes TestCase/TransactionTestCase et change donc l'interleaving global. Le véritable essai PostgreSQL 16.16 local dans une seule DB (273 migrations) a donné 96/96 PASS, 0 fail/error/skip, runner de tests 83.345 s et commande complète 399 s. L'ancien job CI avait atteint 18 min après trois créations DB malgré 96 assertions positives. On remplace les trois commandes par une commande aux 14 labels exacts, dans le même ordre d'arguments, sans augmenter le délai 18 min ni retirer de tests. Le temps antérieur et le temps local sont issus de machines différentes ; pas de pourcentage de gain fictif. Le rapport M10 conserve la collecte et le journal des IDs exécutés.

Le [rapport autonomie](M29-AUTONOMIE.md) et sa [preuve](M29-AUTONOMIE-PREUVES.txt) détaillent le contrôle sans profil agents. Le pr-fast continue à n'installer que requirements.txt. Il appelle les tests et `--verify-web-runtime` du garde de dépendances M29.1/2/7, ainsi que les tests de politique CI/APK. Ne pas présenter le pr-fast comme qualifié sur GitHub avant la nouvelle CI intégrée.

## Réalisation 3 — APK sans double compilation

La duplication est effective, non seulement textuelle : sur le même SHA P47 `3a7132a4b6e70d20caab6dfd4bf4fa6a63f2de23`, le [push Mobile APK](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52603370774) (job 162774765312, 20:07:04–20:13:23 UTC, compilation Vercel 2 min 47) et le [PR Android](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52603383502) (job 162774783475, 20:07:21–20:15:05 UTC, compilation 3 min 20) ont chacun produit un artefact Vercel DEV, respectivement IDs 18180960330 (154 347 068 octets) et 18180376362 (154 347 079 octets). Les archives n'ont pas été comparées octet pour octet. Les deux emploient le même `config/dev.json` pour Vercel, le même code version dérivé du SHA horodaté, debug flavor dev et stable signing pour la branche de confiance.

Le candidat maintient Mobile Android Build sur les mêmes triggers PR et manuels, et supprime le push de Mobile APK : une compilation automatique au lieu de deux pour un commit pertinent de cette PR ouverte. Le build unique conserve le verrou de dépendances, canonique Dart, analyse, la réunion des cinq fichiers de tests core (auth, session, router, API, sync), vérification configuration HTTPS et maps, signature stable et identité OAuth. Le probe Vercel existant est transféré **à un job indépendant** : une panne de l'API distante ne prive pas de la compilation locale, mais la qualification distante reste explicitement rouge. Le même fichier APK est uploadé sous les deux noms SHA existants, rétention 14 jours. L'alias est un artefact Actions, jamais une distribution publique. La réduction est une compilation et une installation/codegen automatiques en moins ; le double stockage de deux noms reste volontaire pour compatibilité. Pas de gain temporel post-candidat mesuré jusqu'à qualification GitHub.

La voie Mobile APK reste manuelle avec les mêmes paramètres quick/full, Vercel/PythonAnywhere/both, override et Firebase opt-in/full. La vérification explicite de la cible canonique ajoute une condition pour une future publication directe : une compilation à API personnalisée est un artefact de recette, pas une preuve qu'elle cible Vercel/PythonAnywhere. La décision de distribuer Firebase ou Blob Vercel reste extérieure à la qualification et nécessite une action manuelle explicite. Les paramètres et secrets de Firebase et du Blob public sont préservés ; la condition de distribution Firebase est renforcée par l'addendum main ci-dessous. Aucun de ces mécanismes n'a été déclenché ici.

Divergence documentaire constatée : le runbook et mobile/README appelaient l'URL « makolo-seve.vercel.app », tandis que le vrai `mobile/config/dev.json` et les deux workflows valident `https://makolo-seven.vercel.app/`. On conserve la valeur de configuration constatée, sans déduire un état du déploiement ni changer les URLs/paramètres. Une disponibilité distante se mesure séparément et aucun probe de production n'a été exécuté pour cette étude.

## Réalisation 4 — correction de la publication directe

L'ancien workflow `publish-installable-apk.yml` se déclenchait automatiquement lors de la modification de son YAML, avec un ID par défaut 41455456475. Cet artefact exact (13148015358, nom historique `makolo-dev-debug-apk`) provient en réalité d'une autre branche `fix/discover-native-fullscreen-map-20261102`, SHA `62c1f8fbebb11bae73122e150eb4cfbb5cd58324`. Le run actuel 52620513871 produit `makolo-dev-debug-apk-59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0`, artefact 18186318531 avec digest publié.

Le candidat retire le push dangereux et tout défaut d'ancien ID. Une publication future exige dispatch explicite, ID de run, SHA 40 caractères attendu, backend, branche source de confiance, workflow et job réellement réussis, validation de cible exacte et upload réussi, un seul artefact non-expiré SHA-nommé, provenance repository/branch/run vérifiée. Pour Mobile APK manuel, le nouveau témoin de cible canonique doit avoir effectivement réussi : les anciens packages sans cette preuve et les overrides ne sont pas publiables par cette voie. Le ZIP est contrôlé par SHA-256 annoncée et vérifié avant extraction d'une seule entrée APK, puis APK contrôlé. Le tag/nom d'asset stable est conservé ; notes et titre reflètent source SHA et backend. Aucun déplacement forcé de tag, aucun secret ni appel de publication exécuté.

## Réalisation 5 — workflows écrivant automatiquement

Mobile Format effectuait une installation/format et pouvait committer à chaque push Dart ; au P47, son [job 162774736200](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52603370609/job/162774736200) a consommé 57 s. Frontend Build Sync faisait de même pour les sources/templates/CSS/JS. Les deux sont désormais des secours **manuels** ; leurs jobs, entrées, bornes de branche, commandes et refus de force push sont identiques. L'exécution locale canonique est la pratique première. Mobile CI conserve `bash tool/dart_format.sh check`. CI Django/E2E conservent npm ci/build et rejet du diff des fichiers générés. Aucun test ni statut de branche n'est supprimé. Un futur lancement manuel reste disponible lorsque local impossible.

La réponse publique GitHub pour main au moment de l'audit indiquait protected=false et aucune règle de branch ruleset ; ceci ne change pas les règles de travail AGENTS : pas de fusion sur CI rouge et aucune modification de protection. Les noms des jobs existants sont conservés. Les déclencheurs réels GitHub du candidat sont à confirmer après intégration.

## Contrôles effectivement réalisés

- 29 tests unitaires du candidat exécutés, dont 7 contrôles supplémentaires de publication main, incluant Git temporaire et vrai merge de deux parents, cumul depuis référence, red/annulé/incomplet, source autre/fork/rebase, PR métadonnées mutables, preuve absente/hash/tentative/parents, ZIP borné/digest/path, contrats owner/chemins inconnus, artefacts APK stales/ambigus/backend/override.
- Actionlint 1.7.7 (archive officielle SHA-256 vérifiée) : sept workflows modifiés sans diagnostic.
- Les 24 YAML ont été parsés ; Bash `-n` de tous les blocs shell après neutralisation syntaxique des expressions GitHub : réussite. Comparaison structurelle locale avec HEAD d'audit : les jobs et paramètres des deux secours manuels sont identiques ; paramètres du packaging/Firebase et étapes signées retenues ; union exacte des cinq tests core ; sonde distante script identique et job indépendant ; deux noms d'artefacts même fichier et rétention ; une seule commande de compilation automatique ; 14 labels Services et timeout original ; gate Dart/build maintenu.
- `scripts/check_action_pins.py`, `git diff --check` : réussite ; aucun pin externe mutable introduit.
- Test CLI sélecteur APK sur métadonnées API publiques réelles et cas stale, politique legacy refusée sans preuve immuable. La construction, le téléchargement binaire de l'APK/ZIP GitHub via token runner, une vraie publication, Firebase, le nouveau probe distant, un vrai run GitHub du candidat et un gain post-réorganisation **ne sont pas exécutés**.

Commandes reproductibles localement depuis le dépôt :

```sh
python -m unittest -v scripts.test_ci_qualification_reuse scripts.test_ci_apk_artifact
python scripts/check_action_pins.py
actionlint .github/workflows/{funding-postgresql,publish-installable-apk,mobile-android-build,mobile-apk,mobile-format,frontend-build-sync,ci}.yml
git diff --check
```

## Verdict et suite

M29.3/M29.5/M29.6 : inventaire exhaustif et première réalisation structurellement qualifiée localement ; M29.4 : pilote Funding volontairement conservatoire, validation distante et première référence immuable encore à produire. Aucune réutilisation de la CI rouge ni de référence fictive. M29.7 : profil Web/acteurs gardé distinct, preuve complémentaire côté M29.1/2. M29.8 reste à fermer sur les mesures après intégration (nouveaux runners, vraie qualification report-only, APK unique). Les voies API/Now/MT/Subscriptions/acteurs et tous les tests historiques restent en place. Aucun déploiement, aucune distribution, aucune modification d'une base réelle ni lancement de workflow de publication.

## Addendum — autorisation conditionnelle de main (30 décembre)

La compilation DEV **manuelle** sur main doit conserver la même signature DEV et le contrôle de l'identité Google OAuth que la branche de travail, même quand Firebase n'est pas demandé. Mobile APK et Mobile Android Build appliquent le keystore de confiance à la branche main explicite et au parcours de confiance PR existant. Le sélecteur admet les sources exactes main manuelles uniquement après validation effective de la cible, signature et contrôle OAuth, et conserve l'exigence de succès du job, de l'upload et de la provenance SHA/digest.

La distribution Firebase est volontairement distincte du packaging : une demande `distribute_firebase=true` échoue explicitement avant construction si elle n'est pas manuelle, sur main, validation full, cible Vercel seule et sans override d'API. Avant construction puis avant distribution, le gate exige main toujours au SHA exact ; il vérifie des runs réels de même dépôt, branche et SHA, les jobs de qualification CI agrégé, sécurité supply chain, Mobile CI et API Contract effectivement réussis, et refuse tout autre workflow push applicable rouge/incomplet. Une référence manquante, un job sauté, un SHA inconnu ou une preuve API indisponible n'est pas autorisation. Pas de fallback vers un run de branche feature ou un ancien SHA. La publication directe GitHub d'un artefact main applique également cette vérification. Les téléchargements d'APK de recette à cibles/overrides différents restent disponibles hors distribution. Le switch Blob Vercel existant reste manuel opt-in et de portée inchangée.

Sept nouveaux tests vérifient : sources main manuelles signées, refus d'une source main non signée, règles exactes Firebase, qualification positive complète, refus de référence absente/rouge/annulée/skippée/pending, refus d'ancien SHA et de fork, maintien du veto d'un autre workflow push et du dernier run rouge. Nouvelle exécution locale 29/29, sélecteur réel legacy PR revalidé, actionlint vert sur les trois fichiers actualisés. Aucun déclenchement, build, distribution Firebase, publication Blob/GitHub ni consultation de secret n'a eu lieu. La disponibilité de ces garde-fous dans GitHub reste à qualifier à l'intégration.

Complément M10 : le test historique de concurrence PostgreSQL C8 (`intelligence.test_c8_platform_creation_concurrency`) est maintenant explicitement appelé dans la voie PG ops-events existante, à la suite des tests Domain Events ; pas de nouvelle initialisation de base. M10 a requalifié la vraie course et les contrôles voisins 23/23 sur PostgreSQL après correction du verrou propriétaire et des fixtures après flush. Le skip SQLite conditionnel historique n'est pas transformé en couverture artificielle. Ce raccord ne met pas en service Intelligence : aucune nouvelle capacité IA, aucun fournisseur réel appelé. La combinaison intégrée est à vérifier dans la CI après le commit.

## Réconciliation des acquis et mesures effectives — 31 décembre

Le candidat autonomie `90972755133482c76284e58e892abda37e45eac6` est déjà **entièrement intégré** au HEAD publié `bce0ade4ca9c2cc0d75ae5e7a186cda115972be3` : les quatre blobs `M29-AUTONOMIE.md`, `M29-AUTONOMIE-PREUVES.txt`, `scripts/check_dependency_profiles.py` et `scripts/test_check_dependency_profiles.py` sont identiques octet pour octet. Le plan directeur référence déjà les deux documents M29. Entre `4447aa634e6e955f8099adeaa51ce99383c1ee5b` et `bce0ade`, aucun delta dans les 24 workflows, les trois manifests d'installation ou les scripts de profils et politiques CI/APK. Aucun deuxième garde ou profil ne doit être créé.

### Exécutions distantes réellement achevées sur 4447aa6

- [CI pr-fast](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316161/job/163874590551) : profils vérifiés, 4 tests du garde réussis, WSGI/ASGI + registre URL initialisés sans bibliothèques d'acquisition ni runtime worker, modèles de stockage préservés, 32 tests de politiques CI et provenance APK réussis. Le profil Web autonome est donc qualifié aussi dans le vrai runner GitHub sur cette référence, pas uniquement en local.
- [Services PostgreSQL](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316161/job/163874590729) : les 96 tests regroupés T31/T34A/T32 ont réellement réussi en 88,398 s de méthodes, et le job entier a réussi. Ce nombre ne comprend pas le coût complet d'initialisation du runner ; aucune réduction du temps global non mesurée n'est revendiquée.
- [Funding PostgreSQL](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316072) : scope et 18 tests de politique réussis, suite Funding réellement exécutée (**14 tests réussis**, 6,256 s de méthodes). [Job Funding](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316072/job/163874664454) : enregistrement de la qualification exacte et upload réussis ; artefact `funding-qualification-4447aa634e6e955f8099adeaa51ce99383c1ee5b-1`, ID 18316660892, 559 octets, non expiré lors de cette vérification. Une vraie référence immuable existe donc ; aucun scénario réel de réutilisation report-only n'a été attesté par cette exécution.
- [APK DEV](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316008/job/163874590984) : une seule compilation automatique DEV Vercel, fichier app-dev-debug.apk effectivement construit, journal entre 08:37:41 et 08:40:58 UTC (~197 s, entrée de commande à confirmation build ; non durée runner). Les deux artefacts de compatibilité ID 18317420384 et 18315249921, nommés avec le SHA exact, ont chacun 154 619 036 octets et le **même digest SHA-256 publié** ; aucun téléchargement ou comparaison additionnelle du contenu binaire effectué dans cet audit. Le probe API séparé a réussi, l'actualisation de l'APK public a été ignorée. Aucun workflow push récupéré pour ce SHA. La duplication automatique constatée auparavant est réduite de deux constructions à une sur ce cas ; les deux noms sont conservés, aucun gain chiffré de stockage.
- Ensemble des workflows PR : 18/19 réussis ; sécurité seule rouge sur cette référence, les quatre autres contrôles sécurité indépendants (références, identifiants SQLite, Bandit et npm) ne sont pas affaiblis. [Audit](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52931316046/job/163874590386) : un avis Pillow dans chacun des deux audits Python, pas de correction affichée. Aucun verdict vert artificiel.

### Rejoué localement sur le code exact bce0ade

Linux/Python 3.12, venv sans bibliothèques d'acquisition, données synthétiques et aucun worker lancé. `pip check` sans incohérence, garde statique réussi, `python -m unittest scripts.test_check_dependency_profiles scripts.test_ci_qualification_reuse scripts.test_ci_apk_artifact` : **36/36 réussis** ; `--verify-web-runtime` réussi, stockage préservé ; vérification des pins : 17 workflows gouvernant main réussis (7 non raccordés à main selon le garde). Suite owner-backed historique des six modules documentés dans M29-AUTONOMIE : **38/38**, zéro échec/erreur/ignoré, schéma SQLite synthétique courant et seeds propriétaires. Cela ne reproduit pas une nouvelle migration historique, ni la qualification des autres environnements.

Le HEAD bce0ade est en cours de CI au moment de ce contrôle ; [sécurité](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52943439787) est déjà rouge alors que API Contract et Now Presentation sont réussis. Aucun résultat de 4447aa6 n'est attribué à bce0ade. Le candidat documentaire n'altère aucun workflow, aucun manifeste, aucune règle, ni l'historique de qualification. Ne pas interrompre ses runners actifs pour publier cette preuve.

### Portes restantes M29.4 / M29.8

- La nouvelle qualification Funding de bce0ade doit être complète si ses deltas impactent le code ; ne pas transformer la référence précédente en nouvelle preuve ni lancer un commit artificiel pour déclencher report-only. Lors d'une évolution documentaire réelle ultérieure, vérifier le scope, le run source, l'absence de runner PostgreSQL et les motifs d'un éventuel refus. Les contrats, code, scripts, migrations, workflows, tests et toute destination inconnue continuent à qualifier. L'échec de sécurité reste indépendant et bloque toute réception finale.
- Les 24 workflows sont toujours présents ; la preuve agrégée porte sur la référence réelle des contrôles, pas sur le dernier commit seul. Ne généraliser le pilote qu'après constat d'un réel cas report-only réussi et conservation des preuves ; les échecs, annulations et nouveaux risques imposent une qualification complète. Pas de changement de workflow pendant les CI utiles actives.
- La vérification Windows/PythonAnywhere/Vercel en conditions réelles, la recette Samsung et la publication/distribution explicites restent hors qualification de cette tranche ; aucun environnement réel n'a été modifié.
