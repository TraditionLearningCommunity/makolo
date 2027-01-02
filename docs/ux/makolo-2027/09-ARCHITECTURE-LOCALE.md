# 09 — Architecture locale de l'expérience Makolo 2027

**Proposition documentaire à revue, aucun changement d'implémentation.** PR 522, base c150120d4f91f98c2f1fde636338512ef2d52aa5. Le socle Flutter est déjà largement présent. L'objet n'est pas de le remplacer par un moteur d'interface universel : il s'agit de composer localement des expériences stables à partir de composants et propriétaires existants, sans dépendance IA ni nouveau backend. Les actions réelles continuent à relever de leurs domaines.

## 09-01 — Modèle conceptuel, non API

E = f(M,U,I,C,P).

- **M** : état métier attesté et projection owner ; faits, disponibilité, montant et devise, état de l'engagement, accès et capacité. Un rendu ne produit pas de nouveau fait. Le client conserve la dernière projection autorisée et sa provenance ; l'absence, l'expiration et l'échec ont des significations distinctes.
- **U** : contexte d'utilisation local minimal utile : mode d’entrée, navigation et session, runtime/cycle, Profile/acteur sélectionné, mémoire de travail interrompu, largeur, clavier, état réseau, temps/locale, réglages système d'accessibilité et, si la tâche l'exige, position obtenue avec autorisation. Ces observations ne sont pas des droits ni une inférence opaque d'intention. Chaque donnée a un objectif borné et une durée de conservation.
- **I** : intention courante explicite (consulter une possibilité, reprendre une tâche, répondre à un point, scanner, ouvrir un document, etc.), destination structurée, paramètres et sélection utilisateur. Une suggestion ne remplace pas cette intention.
- **C** : capacités réellement disponibles et autorisées, telles que représentées par les contrats et liens owner, action admissible ou revalidation requise, capacités natives effectivement disponibles (permission OS distincte de permission métier), possibilités locales de lecture ou préparation. Une absence ou inconnue doit rester telle ; aucune capacité n'est créée par f.
- **P** : préférences locales explicitement exprimées (thème, mode liste/grille si permis, etc.) et politiques de présentation finies et versionnées : définitions de portes, charte, contrat de présentation, choix de priorités, contraintes de sécurité/accessibilité et fallbacks. Distinctes des politiques métier du serveur. Pas de portrait psychologique, profil supposé, DSL, moteur d'inférence, serveur de layout, règle dynamique téléchargée ni personnalisation opaque.

Le résultat E est une **description de présentation locale déterministe** : destination active, composition adaptée, pièces présentes/absentes, cues, actions admissibles transmises, et clés de continuité. Il ne délivre ni transaction, ni permission, ni débit, ni nouvelle projection métier. L'équation signifie dépendances, pas fonction multivariée forcée, score, pondération ni prédiction. Deux E peuvent avoir le même M et pourtant des formes différentes ; chaque déclenchement d'action reste contrôlé par le service owner.

### Séparer cinq espaces de décision

| Nature | Source de vérité | Persistance | Ne fait jamais |
|---|---|---|---|
| Faits partagés | Projection/API propriétaire | Snapshot Drift par Profile, scope/owner | Réécrire le statut serveur localement |
| Autorité | session et preuve owner/scopée, revalidation selon contrat | secrets secure storage ; preuve selon kernel existant | Inférer droit d'une relation, avatar, cache ou rôle apparent |
| Intention et route | geste utilisateur et destination structurée | mémoire locale ; restauration bornée et scoped | Interpréter un lien comme approbation d'action |
| Présentation | préférences, contexte de l'appareil, règles P | préférences locales non sensibles ; état éphémère UI | Fabriquer données, offre, montant, priorité métier |
| Brouillon/commande | owner repository, draft/outbox ou opération distante | LocalDrafts et OutboxOperations selon classe | Réutiliser un brouillon sur un autre owner/Profile, rejouer à l'aveugle |

## 09-02 — Noyaux existants à conserver

Chemins préfixés mobile/lib/. Les blobs des noyaux listés comme « vérifié » ont été comparés à l'OID GitHub du HEAD exact. L'ensemble du checkout ancêtre n'est pas présumé à jour.

| ID | Noyau réel | Rôle et décision |
|---|---|---|
| K01 | app/app_shell.dart (4a09d49d81bcaf1ffb1630053f63209b668dc7e9) ; navigation/{destination,primary_navigation,secondary_screen,shell_header}.dart | Garder identité structurante, quatre portes et capacité Mark ; compact ou rail sans recréer destinations. Ne promettre pas IndexedStack/restauration globale non constatés. |
| K02 | app/runtime/actor_context_controller.dart (36376963a3e80dd21c7ade0a354ccfe87a3f352b), actor_context.dart | Contexte Personal/Space ; stockage par Profile, transitions sérialisées et révision. Le contrôleur restaure l'ancien mandat global en perspective cumulative All, et revalide disponibilité Space ; ne pas réintroduire un mandat unique comme lentille globale. |
| K03 | app/runtime/backend_storage_binding.dart (149edf6d9719d1d5efb3513a71a5d8349a0c3036) et runtime_close_barrier.dart (11c2d2d29709b891c98398982f52d7641197d8b3) | Préserver origine backend, session, arrêt et transitions ; MOB-18 demeure frontière de sécurité. Ne pas restaurer cache après origine inconnue/modifiée, ni lancer mutation tardive après fermeture runtime. |
| K04 | data/local/encrypted_profile_database.dart (411b07e8596cb77ce5469fa81acbebb3e7608bbd), tables.dart (1089fcd877aebda5fd383e9cdd4822b32f1b251e) | Drift isolé Profile ; ProjectionSnapshots, ResourceIndex, SyncSources, OutboxOperations, LocalDrafts, FileRecords. Les fichiers/private cache sont séparés des secrets. Aucun nouveau stockage métier dans la vue. |
| K05 | repositories/draft_repository.dart (d15313b7748fd30dcadd1d18985abde287548621) | Identité de brouillon Profile + owner + resourceKind + resourceId ; unicité owner/ressource ; refus d'identité étrangère, payload et update local. Garder. |
| K06 | sync/sync_engine.dart (0a737b5e32b4c17e0947ba51cab8ae684e3d3e06), sync/outbox/outbox_processor.dart (8000af2c782b107ed41594dda126ddf2a5ac02b4) | Synchronisation bornée owner, opérations replayables uniquement selon contrat, arrêt sur contexte changé, gestion conflit/failure. Pas de nouvelle file globale de widgets ou synchronisation arbitraire. |
| K07 | navigation/structured_destination_codec.dart (5c54b85fed45fc313eafcec7d66b593a0f5070cf), incoming_intent.dart (37fd2f8655f280547983dee326c998a91eddb1a6) | Valider destination et ingress structurés ; liens et notifications ouvrent une intention, jamais une confirmation. Pas d'URL libre stockée puis exécutée. |
| K08 | presentation/projection_surface_adapter.dart (977cd69d00e554f102aec7b6d3f453519a5a2052), design/surface_states.dart (f007b8a731e333603c4022aa0b0aecdf8c1e6e4d) | Mapping ProjectionPresentationModel → cues ; disponibilité explicite, autorité inconnue par défaut, freshness et reachability distinctes, pending séparé. Partie centrale du rendu, pas un nouveau store. |
| K09 | features/discovery/discovery_repository.dart (81b623f4555a301d98e2d2c1ac20b5d901d3761e), discovery_screens.dart (49c0311a6a6902edc5d29fff0f952f7178cb3c01) | Repository et queries Discovery ; corpus acquis et résultats distants owner ; garder recherche et scroll propres à la surface. |
| K10 | features/continuity/conversation_screens.dart (e8045ffb25c24d26d7896d8fa21576709ef25104), objective_organizer_screen.dart (e359eb8ccf8a29d130513d790e25207ff9645895), features/me/me_saved_screen.dart (cfee887ac9eff2a5538a9a9ff74cdf0386fefee9) | PageStorageKey et scroll observés dans ces fichiers (conversation détail et formulaire inline explicitement par identifiant). Ce sont des appuis à préserver ; la présence de ces clés ne prouve pas restauration durable après arrêt ou changements de Profile. |
| K11 | docs/architecture/mobile-production-infrastructure.md (6972cfe7f33f52a30505ffdcc2a13108e881652a), mobile-a2-local-first-surfaces.md (93ef1f8d002bf6da909cf602f1400d9264e28626), mobile-a2-acceptance-matrix.md (a51fe72b21a8dbb618722d3431726541cb84e8ca) | Contrats UI→repositories→store local↔sync ; classes A-D, auth, cache média privé, background selon OS. Les lignes contractuelles ne prouvent pas à elles seules la livraison native. |

Autres points de réutilisation à vérifier au besoin : platform/permissions, platform/location, platform/maps, platform/files, platform/camera, platform/scanner, platform/biometrics ; runtime/runtime_ingress_listener.dart, navigation/refresh_boundary.dart ; sync/freshness.dart et sync/owner_source_state.dart. Ces repères existent dans l'arbre ancêtre ; pas tous attestés bit pour bit dans cette étude.

## 09-03 — Décision : composition finie par surface

Ordre de traitement proposé, non un pipeline de nouvelles classes à imposer :

1. Identifier runtime/Profile/acteur et portée ; valider origine/destination/autorité préalable. Attendre si bootstrap nécessaire. Aucune lecture du Profile étranger.
2. Charger le meilleur snapshot permis via repository propriétaire, avec provenance et cues. En absence, distinguer inconnu/loading/vide confirmé ; aucune demande automatique d'information sans raison.
3. Résoudre l'intention explicite dans une surface existante et son propriétaire. Garder portes et actions fondamentales stables ; une destination non résolue donne un fallback explicite et récupérable.
4. Choisir depuis un petit catalogue de layouts (lecture, liste, split, grille, spatial, action guidée) selon P, contraintes de largeur, contenu et préférences. Une surface métier compose ses propres widgets typés avec design system ; préférences compatibles et facultatives.
5. Produire les cues de disponibilité, fraîcheur, reachability, autorité, commit et failure. Actions affichées selon contrats owner ; une lecture ancienne ne confirme pas une action actuelle.
6. Rendre immédiatement le cache utile. Sync discrète à la politique owner et événements explicites ; les updates les plus tardifs ne remplacent pas une intention ou un draft courant. Refresh ne change pas route/acteur/scroll.
7. Pour un geste action : repasser par owner repository avec identité, version, permission, montant/devise et confirmation exigés. Mettre à jour UI uniquement avec résultat attesté ; reprise via draft/outbox selon la classe et politique existantes.

Règle d'implémentation éventuelle : commencer par une fonction pure de choix de disposition locale pour **une surface** si ses conditions actuelles sont dispersées. Pas de moteur universel : extraire une règle commune uniquement lorsque deux usages équivalents sont démontrés. Éviter un nouvel orchestrateur qui dupliquerait SyncEngine, ActorContextController, router ou repository de brouillons. Pas de backend, pas de télémétrie supplémentaire, pas d'envoi des préférences de layout à un modèle. Les quatre portes demeurent reconnaissables ; structure constante, contenu variable selon intention.

## 09-04 — Arbitrage des conflits

Ordre non compensatoire, pas des scores. Un bon rendu ne compense jamais un droit manquant. Accessibilité est une contrainte dure, pas une préférence faible.

| Priorité | ID | Règle | Fallback |
|---|---|---|---|
| 0 | L09-R01 | Intégrité runtime, séparation Profile/acteur/origine, droits et confidentialité | Bloquer/fermer la donnée protégée ; revenir à l'identité sûre ; aucun cache étranger. |
| 1 | L09-R02 | Invariants métier et transaction : monnaie/devise/unité, montant/version, bénéficiaire, consentement, autorisation | Ne pas proposer action si preuve nécessaire inconnue ; expliquer et revalider. Pas de conversion locale ou d'achat automatique. |
| 2 | L09-R03 | Respecter intention explicite valide et contexte choisi ; lien entrant n'est pas permission ni décision | Prioriser geste récent confirmé ; demander choix lisible si destination ambiguë ; garder brouillon. |
| 3 | L09-R04 | Continuité : ne pas perdre saisie, focus/scroll ou étape ; préserver stabilité des actions et navigation | Conserver état local autorisé ; recharger donnée propriétaire en place ; proposer reprise. |
| 4 | L09-R05 | Accessibilité et lisibilité : taille, contraste, cible tactile, ordre focus, alternatives | Adapter en layout simple, liste/lecture ; pas d'ambiguïté uniquement de couleur. Cette contrainte s'applique dès L09-R01 et à tous les rendus. |
| 5 | L09-R06 | Contexte observable pertinent : espace, réseau, capacité native, locale, temps, localisation consentie | Choisir disposition sûre, pas inventer signal manquant ; dégrader carte→liste, média→alternative. |
| 6 | L09-R07 | Préférence visuelle compatible et stabilité entre sessions | Respecter choix ; ne pas multiplier les variations ; valeur par défaut du design system. |

L09-R01 et L09-R02 impliquent un veto ; ni géolocalisation, ni historique, ni orientation écran ne peuvent les supplanter. L09-R03 à L09-R07 arbitrent uniquement entre présentations autorisées. Une règle de compaction qui ferait disparaître montant ou confirmation est invalide, même si préférée. Si deux règles de même niveau restent contradictoires, privilégier la dernière intention explicitement sélectionnée, sinon le layout stable de défaut ; si choix irréversible ou ambiguïté réelle, présenter le choix, sans action automatique.

## 09-05 — Scénarios croisés et inconnus

| ID | Situation | Décision et continuité attendues |
|---|---|---|
| SC01 | Now cache présent, réseau coupé et micro-écran | contenu immédiat ; disposition compacte lisible ; cue discret uniquement utile ; aucune conclusion « tout est en ordre » d'un cache absent. |
| SC02 | Offre consultée offline, prix mémorisé, transaction à effectuer | afficher prix daté/devise si lecture autorisée, mais soumission C/D exige revalidation owner ; aucun changement de devise en UI et aucun achat en arrière-plan. |
| SC03 | notification ouvre document privé alors que Profile B actif pour document A | destination structurée retenue sans exposition du titre ; vérifier compte/autorité ; choix explicite si nécessaire, jamais changement silencieux d'acteur. |
| SC04 | utilisateur écrit un point, le sync apporte version nouvelle | ne pas remplacer texte par refresh ; conserver draft owner-scoped + version de base ; surface montre conflit/reprendre ; owner décide résolution. |
| SC05 | changement de largeur, clavier ouvert, focus d'édition | conserver route, sélection et texte, redisposer plutôt que recréer un nouveau flux ; priorité accessibilité. |
| SC06 | position refusée, carte demandée | liste/recherche manuelle, pas de position approximative fabriquée ; proposer demande à la suite d'un geste seulement. |
| SC07 | expiration d'accès, image déjà en cache | cache privé inaccessible si preuve de lecture plus valable selon owner ; pas de miniature privée dans état refus ; reconnexion/revalidation. |
| SC08 | espace sélectionné indisponible/mandat retiré pendant action | revalidation du Space selon ActorContextController ; arrêter mutation devenue non autorisée ; revenir au personnel si approprié ; conserver draft sans le transférer, pas d'exposition hors scope. |
| SC09 | version serveur plus ancienne ou réponse tardive d'une autre route | refuser application à l'intention/owner courant ; conserver dernier résultat autorisé selon contrats ; aucun écrasement silencieux de projection ou draft. |
| SC10 | système refuse tâche background ou app arrêtée | la reprise launch/resume/reconnect reste chemin contractuel ; rien ne garantit cadence fixe OS ; afficher pending si approprié. |
| SC11 | activité ou ressource nouvelle inconnue de l'app | rendu minimal sûr uniquement pour représentation explicitement autorisée, version compatible ; pas de commande universelle ou sémantique déduite. |
| SC12 | utilisateur reprend draft après mise à jour de l'app et nouvelle politique de layout | migrer enveloppe de présentation si compatible ; données draft owner préservées ; si format d'action invalide, expliquer et guider revue, jamais auto-rejeu. |
| SC13 | mode sombre, grande taille texte, priorité d'action sensible | passer à présentation simple lisible ; action, montant, devise et confirmer/annuler visibles ; pas de défilement masqué. |
| SC14 | inconnu réseau + attente d'opération + autorité inconnue | montrer les dimensions séparées sans spam visuel ; revalidation obligatoire avant mutation sensible ; pas de faux succès. |

## 09-06 — Versionnement et restauration

1. **Pas de duplication de stores.** Réutiliser ProfileStore/Drift, DraftRepository, OutboxRepository, ProfileFileStore et route structurée. Les préférences de présentation n'entrent jamais dans un snapshot de vérité métier. Version du schéma local existant et version du contrat de projection sont distinctes d'une éventuelle version de présentation.
2. **Mémoire éphémère** : scroll, expansion, focus et sélection en session. Clé logique Profile + identité acteur/Space + destination + identité stable de ressource + intention ou filtre. Pour restauration, utiliser une ancre d'item stable et un offset borné ; ne pas transférer position par simple index entre résultats différents. PageStorageKey existantes constituent une première matérialisation ; proposer revue des clés insuffisamment scopées avant persistance. Ne pas supposer que scroll est durable.
3. **Persistance non sensible optionnelle** : dernier mode autorisé, dernière destination structurée compatible et quelques ancres si la surface le justifie. Enveloppe locale versionnée, champ version explicite et fallback sans état si ancien/incompatible ou clé invalide. Pas de copie de données owner, URL exécutable, secret, jeton, contenu de conversation ou informations sensibles dans journal/prefs. Capacité et durée bornées ; purge des seules entrées de présentation non utiles sans toucher historique/brouillons.
4. **Brouillons** : garder identité owner/Profile/resource et payload via DraftRepository, contrôle version serveur pour action C/D. Réouverture n'expédie rien. Avant refetch ou navigation, sauvegarde selon contrat déjà établi du propriétaire. Si migration de formulaire requise, transformer explicitement ou garder draft à revoir ; ne jamais effacer par simple changement visuel. Ne pas faire une migration Drift uniquement pour des règles P conceptuelles sans besoin démontré.
5. **Restauration runtime** : vérifier provenance backend et Profile, état de session, contexte autorisé, capacité d'ouverture. Resoudre destination via codec ; si ressource supprimée, non disponible ou accès interdit, fallback propriétaire sûr et possibilité de revenir ; ne pas exposer cache interdit. Restauration après process death, navigation et switch comptes sont des critères à éprouver sur appareil.
6. **Conflits et transitions** : une opération en vol est liée à la session/owner, et non au widget affiché. Respecter close barrier / OutboxProcessor. Annulation d'interface et annulation d'effet métier sont distinctes. Mise à jour de layout ne remplace pas contrôle de version/permission du domaine.

### Local-first silencieux et classes de commande

Se conformer à A2 : A locale (filtre, scroll, draft), B locale puis sync seulement si owner explicitement l'admet, C préparée puis confirmée distante, D distante. La classe est attribuée par le propriétaire, pas par type de widget. Le réseau ne doit pas bloquer consultation d'un snapshot autorisé ; refresh borné, aucun GET au build de chaque composant. Synchroniser → stock local → écoute UI. Un cache absent n'est jamais une preuve d'absence. Une erreur recoverable laisse la consultation permise ; une erreur d'autorité bloque et protège. Background autorisé par OS n'est pas une garantie de persistance. Aucun paiement, accès, invitation, participation ou commande sensible supposé réussi avant confirmation.

## 09-07 — Alternatives et risques

| Option | Bénéfice | Risque | Décision |
|---|---|---|---|
| Templates Flutter fixes, variantes par surface | simple, testable localement | duplication croissante si règles répétées | conserver base ; mutualiser preuves de répétition |
| Composition déterministe finie par surface, primitives existantes | variation utile, stable, indépendante IA, coût borné | explosion combinatoire si variantes non contraintes | retenue ; règles ordonnées + petite matrice de layouts |
| Moteur universel/DSL/JSON-driven | souplesse théorique | seconde architecture, droits ambigus, validation/versionnement coûteux | refuser |
| Écran calculé par serveur ou nouveau backend composition | gouvernance centrale potentielle | réseau, cache et conflit de vérités, maintenance | hors mission et rejeté pour ce besoin |
| IA génératrice de widgets/personnalisation | variations illimitées | imprévisibilité, fuite, coût, faible testabilité, contradiction hors IA | refuser, aucune dépendance |

Coût réel non mesuré ici. Risques principaux : RG1 surcharge de wrappers et états duplicatifs ; RG2 confusion état métier/état d'interface ; RG3 reset à chaque refresh ; RG4 contexte trop intrusif ; RG5 réutilisation cross-Profile de clés ; RG6 explosion de variantes ; RG7 perturbation de la charte et des gestes ; RG8 promesse offline non tenue ; RG9 action automatique sur rôle invalide. Mesures : peu de règles par surface, composantes orthogonales, mocks uniquement en tests de rendu si autorité simulée clairement, scénarios intégrés compte/owner et tests appareil séparés.

## 09-08 — Contrats de qualification futurs (pas exécutés)

- Q09-01 fonction de choix pure : mêmes entrées autorisées → même composition ; changement U largeur ou préférence P thème ne modifie M ni commande. Tester règles conflictuelles et signaux inconnus avec matrice pairwise, plus croisements sensibles SC02/03/04/08/14.
- Q09-02 widget tests : compact/medium/wide, texte agrandi, contrastes, focus, clavier, reduced motion, fallback sans média. Aucun accès réseau non prévu.
- Q09-03 intégration repository/selector : état contenu + sync indépendant, cache initial/vide/refresh/offline/permission, aucune perte draft.
- Q09-04 cycle runtime : changement acteur/Profile/origine, fermeture, session expirée, historique récent, rotation, process death sur appareil ; aucune fuite de cache, reprise autorisée.
- Q09-05 mutation : A/B/C/D, exact retry autorisé, double soumission sensible, devise/montant et version, conflict ; preuve de l'effet via owner, pas via toast.
- Q09-06 mesures instrumentées : comparer ouverture cache, p95 interaction, mémoire, trafic, rebuilds, nombre de requêtes et restauration avant/après ; mêmes données/appareil. Définir budgets après baseline réelle ; pas de chiffres inventés.

## 09-09 — Préconditions de réalisation

Les variantes définitives consomment les décisions des lots parcours et design 2027, sans les remplacer. Ordre conseillé pour futur implementation : sélectionner une surface, recenser ses contrats/propriétaires et preuves, définir l'intention et états, composer les composants 07, qualifier scénarios et restaurations, comparer et décider une éventuelle mutualisation. Ne pas multiplier les lots d'architecture sans effet utilisateur.

Preuves : [infrastructure](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-production-infrastructure.md), [matrice A2](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-a2-acceptance-matrix.md), [local-first](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-a2-local-first-surfaces.md), [runtime Flutter](https://github.com/TraditionLearningCommunity/makolo/tree/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/app/runtime). Vérification effective par GitHub blob OID sur 34 fichiers des lots 07/09 et lecture des neuf features modifiées au HEAD exact. Le comparatif entre ancêtre et HEAD (31 commits) est limité à 300 fichiers par l'API, donc ne constitue pas une attestation exhaustive de tous les assets, routes, tests et composants. Aucun code, test, backend, dépôt de données, déploiement ou dépendance modifiés. Les scénarios proposés sont des obligations de conception et de validation, non des expériences déjà certifiées.
