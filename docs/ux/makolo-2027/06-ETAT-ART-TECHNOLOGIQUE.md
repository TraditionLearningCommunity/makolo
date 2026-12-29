# 06 — État de l'art technologique et arbitrages pour Makolo 2027

**Base d'examen :** PR #522, commit c150120d4f91f98c2f1fde636338512ef2d52aa5. Étude documentaire, ni développement, ni mesure sur appareil, ni décision d'adoption. Les IDs T01–T26 sont les références proposées pour la matrice de décision. Les verdicts sont dépendants du besoin, non des prescriptions universelles.

## 0. Critères comparatifs et état des preuves

Une même expérience contextuelle peut être obtenue à quatre niveaux : (a) composition locale de composants, (b) données/projections du serveur, (c) contrat de configuration versionné portant un choix de présentation, (d) programmation distante ou génération probabiliste. Chaque passage au niveau suivant augmente la souplesse possible **et** les responsabilités de validation, de compatibilité, de sécurité et de continuité. L'objectif n'est pas d'atteindre le niveau d maximal. Le meilleur niveau est le plus simple qui réalise le besoin attesté.

Contexte Makolo **effectivement vérifié dans les fichiers au SHA de base** : AGENTS.md, mobile/README.md, mobile/pubspec.yaml, docs/architecture/{makolo-domain-blueprint, mobile-production-infrastructure, mobile-par1a-runtime-configuration, profile-relevance-action-network}.md ; docs/ux/{Makolo_Contrat_Transversal_Mature_Experience_2026-10-06,Makolo_Metier_Experience_Grammaire_Unique_Archetypes_Profondeurs_Contrat_Fige_2026-10-31,Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08,Makolo_Contrat_Mark_et_Post_Mark_Consolide_2026-10-06}.md ; docs/qualification/recette-2026-12-28/MATRICE-CONSOLIDEE.md. Source de chaque fichier : https://github.com/TraditionLearningCommunity/makolo/tree/c150120d4f91f98c2f1fde636338512ef2d52aa5

Le manifeste mobile atteste Flutter, flutter_riverpod, drift, sqlite3, dio, go_router, json_serializable, Firebase Core/Messaging, Workmanager, secure storage, Sentry et diverses capabilities natives ; il **n'atteste pas** un runtime SDUI, un SDK Remote Config, ni un modèle on-device. Pas de conclusion sur l'absence absolue de mécanismes analogues dans le code serveur : ce lot ne constitue pas un inventaire total d'implémentation. Le README confirme la séparation UI/Use cases/Repositories/Local+Remote/Sync/native et l'attachement de l'installation à une origine serveur. Les contrats attestent une doctrine métier, pas la réussite des parcours. Le registre historique R01–R14 demeure un inventaire d'écarts à requalifier, non une preuve de leur état actuel.

Garde-fous :
* Une seule identité visuelle, huit grammaires Métier, profondeurs N1–N3 non uniformes ; pas de layout universel.
* Django possède les vérités des domaines ; Presentation traduit, le client conserve la continuité ; Profile, Space, responsabilité et autorité ne se confondent jamais.
* Une permission affichée, un flag, une règle UI, un modèle IA ou une intention en file d'attente ne constitue jamais le droit d'agir. Réinterroger l'owner et les contraintes concurrentes.
* La phase fonctionnelle peut fonctionner sans IA ; la présente étude d'approches avancées ne lève pas l'exclusion Mayele/Molongo/Observateur/LLM. Préserver le patrimoine existant.
* Le coût n'est pas uniquement un abonnement : développement, migration, fonctionnement, observabilité, maintenabilité, tests multi-versions, stockage, réseau, CPU/batterie, sécurité, formation, réversibilité et astreinte. Aucun prix ou gain quantitatif n'a été mesuré ici.

## 12.1 — Systèmes de design, tokens, composition, réactivité, adaptation

### T01 — Design system

Bibliothèque de primitives cohérentes : couleurs sémantiques, typographie, espaces, focus, feedback, gestes, états. Elle réduit les divergences et les corrections répétitives, sans imposer à Commerce la structure d'un programme Education. Exemple : une primitive conditions/readiness rend identiquement le sens métier d'un prérequis, mais sa position peut changer. Nécessite catalogue, propriétaire UX, accessibilité, tests visuels et documentation. Coût initial de consolidation ; risque de composants surchargés de variantes et pseudo-unification. Alternative : composants Flutter/HTML simples réutilisés à partir des surfaces réellement répétées. Inutile de fonder un second catalogue lorsque la primitive existe. Hors ligne aucun serveur nécessaire pour styler. Existant : contrat Métier et socle design mobile ; palette officielle, golden workflow déclaré. Vérifier les composants effectifs avant extraction. **Verdict : réutiliser/consolider.** [S1,S2,S3].

### T02 — Design tokens et theming

Valeurs nommées et référencées (color.action.primary plutôt que violet arbitraire), convertibles en CSS variables, ThemeData ou extensions typées Flutter, résolution à la compilation ou sélection d'un ensemble fini en runtime. DTCG 2025.10 spécifie types, groupes, alias et résolution ; ce n'est pas une recommandation W3C. Le bénéfice multi-cible exige mapping fiable, référence unique, contrôles contrastes et dérives. Coûts : génération, invalidation, cycles et compatibilité ; les couleurs brutes distantes permettent d'introduire des contrastes illisibles. Alternative : constantes CSS/Dart synchronisées pour petite palette. Inutile d'imposer Figma ou un service tokens quand les valeurs établies suffisent. Cache local/version embarquée ; aucun token métier ou droit. Existant : palette du contrat et assets mobiles, format partagé non démontré. **Verdict : harmoniser seulement si divergence réelle, outillage de génération conditionnel.** [S1,S3].

### T03 — UI composable/déclarative

Les widgets composent des unités plutôt que des écrans monolithiques ; l'arbre est dérivé des données et de l'état. Flutter possède déjà ce mécanisme ; templates Django/composants Web constituent l'équivalent de composition, sans supposer un nouveau framework. Pour une Activity, identité + conditions + handoffs ; l'archétype choisit la composition. Bénéfices : tests isolés, réutilisation, évolutions ciblées. Conditions : interfaces typées, frontières sémantiques et clés d'identité stables. Coûts : indirections, fragmentation de composants, confusion logique métier/UI. Alternative : écran spécifique si structure vraiment unique. Ne pas créer une DSL générale pour trois cartes. Compatible local-first : composants rendent la projection locale. Existant : contrat BUSINESS_WORLD/BUSINESS_SECTION/OWNER_HANDOFF ; Flutter natif. **Verdict : mécanisme de base.** [S2,S4].

### T04 — Réactivité et state-driven UI

Observables/streams/providers déclenchent reconstruction limitée ; l'état métier provient du repository et l'état transitoire (focus, scroll, sélection) reste local. Gain : réponse à l'évolution d'une collection ou d'un dossier sans rafraîchir tout l'écran. Conditions : identités, scope, lifecycle, annulation d'abonnements, déduplication, états erreur et stale distincts. Coût : propagation excessive, race conditions, mémoire, boucle de rafraîchissement. Alternative : Future/chargement ciblé et pull explicite. Réactivité inutile pour contenu durable statique. Flutter possède Riverpod/Drift ; observer la granularité déjà en place avant d'ajouter des streams. Le changement Profile/Space ne doit pas afficher une ancienne projection. **Verdict : conserver, corriger les scopes avant tout enrichissement.** [S2,S4,S10].

### T05 — Responsive et adaptive UI

Responsive : disposition selon espace ; adaptive : choix d'interactions et navigation utilisables (clavier, pointeur, tactile, panneau/navigation latérale) selon contraintes réelles. LayoutBuilder/MediaQuery, grilles CSS et media queries suffisent. La source Flutter distingue explicitement les deux dimensions. Préserver scroll, destination et formulaires à rotation ; vérifier texte agrandi, RTL si pertinent, focus, réduit-motion, faible largeur. Bénéfices : continuité sur appareils différents. Coût : matrice de tests largeur/orientation/input et composition ; risque de perdre l'état si on remonte l'arbre sans identité stable. Alternative : une colonne lisible et navigation commune. Ne pas décliner huit thèmes ou masquer arbitrairement des opérations. Fonctionne hors ligne. Existant : doctrine adaptive et golden CI, résultat réel à contrôler. **Verdict : prioritaire, natif et sans IA.** [S5].

## 12.2 — UI dynamique, schema-driven, metadata, client/server-driven

### T06 — Schémas de données et contrats

JSON Schema spécifie types, conditions, contraintes et références ; un DTO valide n'est pas une donnée vraie ni un formulaire complet. JSON Forms sépare schéma de données et de présentation. Pour Requirements/Forms, un même champ textuel obligatoire peut être défini par le contrat owner et interprété par composants existants. Bénéfice : validation de structure, réutilisation, compatibilité. Conditions : version, champs inconnus, tests contrat, erreur utile, limites de taille/profondeur et sémantique côté serveur. Coûts : générateurs, évolution de schémas ; les contraintes inter-objets, capacités, droits et transactions restent propriétaires. Alternative : DTO et formulaire Dart/Django explicites. Inutile de schématiser chaque écran stable. Offline conserver la version à laquelle le brouillon est lié, migration explicite à reconnexion. Existant : json_serializable, Forms/Requirements distincts selon AGENTS ; pas de preuve d'un interpréteur universel. **Verdict : utiliser les contrats owner, schéma borné si répétition réelle.** [S6,S7].

### T07 — Métadonnées, formulaires dynamiques

Un champ déclaré (type, label, choix, ordre, requis, condition de visibilité) instancie un composant approuvé ; réutilisable pour questionnaires administrables. Cela n'exige pas une architecture entièrement SDUI. Bénéfices : changement de contenu sans édition client, moins de duplications. Conditions : vocabulaire borné de contrôles, gestion des versions, localisation, accessibilité et validation identique serveur. Coût : parseur/registry et tests combinatoires, erreurs de configuration ; visibilité ne signifie jamais autorisation. Alternative : formulaire Django/Flutter existant paramétré. Inutile pour paiement ou contrôle d'accès aux invariants spécifiques. Flutter : map de renderers typés, cache du schéma scellé au brouillon ; si version inconnue, présenter une reprise explicite et conserver saisie. Ne pas créer de mécanisme concurrent aux Forms. **Verdict : pertinent localement, sans moteur universel.** [S6,S7].

### T08 — Client-driven UI et data-driven UI

Client connaît les composants, écrans et navigation ; serveur fournit les objets et décisions de contexte. Dynamicité par données : section affichée si l'owner livre une collection exploitable et une continuation, sans envoyer un arbre graphique. Gain : UX native, robuste offline et versions anciennes plus faciles à soutenir. Coût : évolution de layout nécessite release client ; variation excessive de conditions codées peut fragmenter la présentation. Alternative : projection serveur enrichie de métadonnées ciblées. Existant : projections owner-backed, DTO, grammaires Space ; contrat CALM/EMPTY/NO_MATCH et MORE/END/UNKNOWN. Garder END technique distinct de CALM humain. **Verdict : base recommandée.** [S4,S8].

### T09 — Server-driven UI (SDUI) sectionnelle

Serveur livre des sections d'un vocabulaire stable, leurs données, ordre et handoffs reconnus ; chaque client possède le renderer natif. Airbnb Ghost Platform (2021) documente sections, écrans, actions et schéma commun Web/iOS/Android. Ce retour d'expérience valide la faisabilité en leur contexte, pas la rentabilité pour Makolo. Pertinent si changements fréquents de composition inter-plateformes ne peuvent attendre release, ou expériences très variées à construire sur primitives éprouvées. Coûts : conception du langage, outillage preview, rendering registry, évolution simultanée, observabilité de configs, charge de test versions et caches. Une nouvelle primitive nécessite toujours release client. Offline : bundle minimal embarqué et dernier descripteur compatible séparé de l'état métier; si type inconnu non essentiel l'omettre, si il est nécessaire à agir, garder une reprise vers le propriétaire et expliquer l'indisponibilité. Jamais URL opérationnelle arbitraire, script distant ou changement de contexte silencieux. Alternative : T08 et listes de sections typées par archétype. N1 Métier ne doit pas être aplati en grille unique. Pour Mark, mode transitoire avec handoffs existants, aucun écran générique de réceptions. Existant : Business sections et capability shell contractuels ; pas de framework Ghost attesté. **Verdict : conditionnel pour un besoin récurrent démontré; pas de bascule globale.** [S8].

### T10 — UI intégralement distante, DSL/script arbitraire, remote components

Un interpréteur général reçoit arbre de widgets, styles, expressions, navigation et actions du serveur ; plus de liberté mais le client devient une VM d'application, avec risque de chemins non vérifiés, reconfiguration hostile, version d'expression incompatible, crash offline, accessibilité dégradée et dette de sandbox. Une WebView peut être légitime pour contenu purement documentaire isolé mais ne remplace pas routes, lifecycle et permissions natives. Alternative : SDUI sectionnelle et handoffs d'action allowlistés. Le protocole devrait être versionné, borné, audité, rétrocompatible, avec fallback embarqué ; ces coûts ne sont pas justifiés pour des interfaces stables. **Verdict : déconseillé dans cette phase.** [S7,S8].

## 12.3 — Feature flags, configuration distante, expérimentation et déploiement progressif

### T11 — Configuration locale/serveur versionnée

Les paramètres d'environnement et capacités techniques sont validés au bootstrap ; les réglages métier restent dans les modèles/services propriétaires, et préférences utilisateurs sont distinctes. Bénéfice : changements légitimes sans bricoler code. Coûts : gestion lifecycle, validation, secrets, historique, erreurs de paramètres. Alternative : constante technique légitime ou modèle owner déjà disponible. Une URL d'origine serveur ne devient pas une préférence manipulable : l'installation liée doit rester attachée, y compris données/DB/outbox. Le runtime MakoloRuntimeConfig et flavors DEV/BETA/PROD sont attestés ; Firebase Messaging ne signifie pas Remote Config. Ne pas recycler des paramètres build pour droits opérationnels. **Verdict : réutiliser strictement la frontière existante.** [S9].

### T12 — Feature flags / Remote Config / kill switch

Un flag typé décide si une variante de fonctionnalité est présentée, avec valeur locale par défaut et configuration activée à un moment contrôlé. OpenFeature normalise API/contexte/providers ; Firebase Remote Config associe valeurs, variantes et cache. Un kill switch peut désactiver une surface en incident ; ne garantit pas l'arrêt immédiat sur appareil hors ligne. Conditions : fallback explicite, expiration, propriétaire, journal, politique d'activation/rollback et suppression après stabilisation. Coûts : explosion combinatoire, flags orphelins, fuite de segmentation, dépendance fournisseur ; aucune information secrète dans valeurs distribuées. Alternative : flag booléen local/config serveur existant et whitelist. En offline, conserver dernier réglage non sensible ; pour une action sensible ne jamais autoriser à partir d'un flag vieux. Révoquer au serveur. Existant : capabilities runtime et Platform, pas de Remote Config SDK au manifeste. **Verdict : conditionnel; petit nombre seulement, pas couche parallèle RBAC.** [S9,S11,S12].

### T13 — Rollout/canary, cohortes et A/B

Déploiement progressif par groupes stables, comparaison de santé et rollback si seuil dépassé. C'est une stratégie d'exploitation, pas une intelligence. Mieux pour un flux risqué et population suffisante, avec baseline, métriques préétablies, compatibilité DB/API et rollback réellement testable. A/B exige allocation stable et résultats statistiquement interprétables, pas de conclusions à partir de clics seuls. Coûts télémétrie, consentement, maintenance branches, clients périmés. Alternative : DEV/BETA, parcours synthétiques, release graduée manuelle ; pour petit trafic mieux qu'expérimentation statistique fictive. Flutter peut conserver variante durant un parcours ; changement en milieu de démarche doit préserver données et issue. Ne pas expérimenter droits/conditions métier arbitrairement, ni optimiser rétention artificielle. **Verdict : rollout opérationnel conditionnel, A/B comme étude ultérieure motivée.** [S11,S12].

## 12.4 — Expériences contextuelles et personnalisées

### T14 — Contexte déterministe, capability-driven, règles d'éligibilité

Sélection par facts/permissions/relations/temps/lieu déclarés : actor, viewer, Space, responsabilité et perspective métier sont indépendants. Le serveur décide ce qui est accessible ; la présentation choisit le langage et les sections. Gain : un utilisateur retrouve l'essentiel sans choisir parmi des modules illégitimes. Conditions : cache partitionné, revalidation des mandats et permissions, tests de changement de Profile/Space et rôle. Coût : scénarios multi-contextes, priorité et contradictions. Alternative : navigation explicite avec accès filtrés. Inutile d'inventer un score. Existant : GET platform/capabilities dans contrat Platform, huit grammaires, contexte Mark. Une capability cachée n'est pas la sécurité du POST. **Verdict : central, déterministe.** [S11,S13; contrats Makolo].

### T15 — Préférences explicites / personnalisation fonctionnelle

Intérêts, favoris, veilles, suivis, langue, réglages d'accessibilité, vue choisie et filtres sont orthogonaux. Réappliquer une préférence lorsque le contexte reste compatible ; l'utilisateur peut revenir à un choix par défaut. Bénéfices : moins de friction, consentement intelligible. Coûts : persistance, synchronisation multi-appareils, évolution des options, données privées. Alternative : filtres ponctuels et stockage local du choix. Offline afficher contenu déjà acquis avec fraîcheur, non inventer résultats ; ne pas transférer profilage d'un Space à un autre. Existant : programme G distingue Interest, Follow, Favorite, Open to, Veille, Dossier, Proof. **Verdict : exploiter les mécanismes existants.** [S4,S12 et programme G].

### T16 — Segmentation / contextualisation algorithmique, recommandation

Règles simples de tri par date, catégorie, permission et correspondance explicite suffisent à découverte fonctionnelle. Un moteur statistique peut apprendre des affinités et réordonner des résultats, mais nécessite données et objectifs, traitement froid, mesure de biais, consentement et explicabilité ; il risque la boucle de popularité ou discrimination. Alternative : requêtes Django ORM, tris, filtres et contextes volontaires. Pas d'inférence silencieuse d'intérêt privé, pas de relâchement des résultats pour remplir le scroll. Offline ne pas supposer un modèle récent ; les projections restent les seuls faits. Existant : Discovery propriétaire ; le registre historique mentionne Mayele et recherches, non autorisés à raccorder maintenant. **Verdict : sélection déterministe maintenant ; modèles avancés reportés.** [S12, contrat G/Mark et transversal].

## 12.5 — Local-first, offline, continuité et optimisme

### T17 — Repository local-first et cache de projections

Lecture locale immédiate, requêtes distantes pour actualiser, repository synchronise et publie état cohérent. Flutter documente plusieurs stratégies selon besoins, pas une seule. Bénéfice concret : consulter un trajet ou dossier acquis sans attendre réseau. Conditions : domaine d'autorité, scope par Profile et origine, TTL/fraîcheur, version, déduplication, purge contrôlée, pagination compatible. Coûts requêtes/stockage, migrations, résolutions de conflits et confidentialité. Alternative : remote-only lorsque donnée exige autorité immédiate ou ne doit pas être stockée ; afficher l'impossibilité honnête. Existant : Drift, fichier privé, media cache reconstructible, secure storage ; pas de second store global. Pas de stockage permanent des secrets sensibles dans les projections. **Verdict : renforcement du socle actuel.** [S10].

### T18 — Outbox, synchronisation et gestion de conflits

Mutation locale autorisée à être préparée → commande durable portant identité d'opération et scope → transfert owner revalidé → réponse métier → réconciliation atomique ; reprise sans doublon, échec conservé, conflit explicite. La disponibilité réseau n'implique pas que l'API soit accessible ; un background worker n'a pas garantie de délai OS. Coût : idempotence, version, ordre, erreurs partielles, uploads volumineux, tests de crash et concurrence. Alternative : mutation synchrone si critique, brouillon manuel si synchronisation n'est pas sûre. Pour paiement, accès, capacité et mandat : la tentative offline peut rester en attente si contrat le permet mais ne devient jamais confirmation. Existant documenté : MakoloApiClient, FileOwnerTransfer, BackgroundCoordinator/TaskRegistry/Workmanager, resume/reconnect, outbox. Ne pas ajouter de moteur indépendant par feature. **Verdict : essentiel.** [S10 et infrastructure mobile].

### T19 — CRDT et réplication collaborative

Les opérations ou états fusionnent de façon convergente sous un contrat algébrique ; utile pour édition multi-réplique d'un texte ou document collaboratif tolérant conflits. Cette convergence ne garantit ni intégrité inter-domaines ni non-dépassement de Capacity, absence de double paiement, révocation de Permission ou unicité d'accès. Conditions : type CRDT concret, invariants, tombstones/GC, causalité, partition et compatibilité. Coûts : métadonnées, migration, apprentissage, conflits sémantiques et confidentialité ; pas de besoin démontré ici. Alternative : version optimiste, serveur autoritatif et outbox existants. Local-first Makolo ne signifie pas peer-to-peer et ne réclame pas CRDT. **Verdict : réserve spécialisée, pas de migration.** [S10 ; référence Ink & Switch non lisible dans cette consultation, non retenue comme preuve spécifique].

### T20 — Restoration et navigation continue

Distinguer état éphémère (onglet, scroll, panneau) et persistant (brouillon, commande en cours, document privé). Flutter dispose de restauration de navigation/RestorationManager, mais budget natif Android limité ; pas de fichiers/brouillons volumineux dans ce mécanisme. Reprise après suspension ou mort OS à partir de route, identité stable et scope validé. Bénéfices : éviter recommencement. Coûts : versions, invalidation de deep links, navigation devenue interdite, tests système réels. Alternative : historique local de destination et récupération repository. Existant : go_router, contrat Back/Resume, local storage et garde origine. Ne pas restaurer un token expiré comme un droit, vérifier avant affichage sensible. **Verdict : prioritaire, qualification Android requise.** [S14].

### T21 — Optimistic UI / pending UX

Le guide Flutter illustre le basculement visuel immédiat puis rollback à l'échec. Makolo distingue ressenti de réactivité et confirmation métier. Exemple : édition de brouillon local effectivement sauvegardée peut indiquer enregistré sur l'appareil ; réservation en vol indique demande envoyée/en attente, non billet disponible. Conditions : mutation réversible, réconciliation, idempotence, signification explicite, message actionnable ; échec n'efface pas le brouillon. Coûts : état concurrent, rollback, gestion d'erreurs ; éviter faux succès. Alternative : état progressif local et rendu serveur après confirmation. Existant : contrat Mutation Lifecycle/Outbox/Retry et R01/OFR-01 historique. **Verdict : bon pour continuité, interdit comme simulation de résultats métier.** [S15].

## 12.6 — Règles, politiques, transitions et workflows

### T22 — Policies / règles déclaratives et tables de décision

Entrées structurées (actor, action, resource, scope, faits) donnent une décision explicite. Un moteur OPA sépare décision/enforcement via Rego ; règles d'exploitation transversales peuvent être versionnées et testées. Mais un moteur de politique ne détient pas la base transactionnelle, ne rend pas une contrainte concurrente vraie. Conditions : propriétaire, data freshness, fallback deny, raison/audit, isolation et déploiement atomique. Coûts : runtime supplémentaire, langage, latence, réplication des données, exploitation. Alternative : services Python, permissions et contraintes Django déjà établies, tables métier configurables si légitimes. Offline UI n'applique qu'une aide de présentation, jamais permission définitive. Existant : RBAC, mandats, Platform permission sets ; is_staff ne suffit pas, ne pas introduire autre RBAC. **Verdict : réutiliser politique owner ; moteur externe inutile sans exigence démontrée.** [S13].

### T23 — Machines d'état / statecharts

Une transition garde un état et un événement (et une condition) ; états composés hiérarchiques ou parallèles permettent de maîtriser les interactions temporelles lorsque nombreuses. W3C SCXML 2015 spécifie transitions/états actifs et modèle de données. Bénéfice : diagramme lisible, transitions invalides repérables, tests exhaustifs des états. Conditions : état owner canonique, guards sans effet de bord, transaction et idem lors d'actes ; séparer état UI, état opérationnel et derived readiness. Coûts : langage, runtime, ambiguïté entre état machine et DB, explosion combinatoire. Alternative : enum, contraintes SQL et services de transition, diagrammes documentaires. Existant : Journey, Access, Payment, Readiness dérivée, terminal semantics. Ne pas persister une seconde machine d'état dont le propriétaire serait Presentation. Offline machine UI peut gérer editing/pending/refused; état métier revalidé. **Verdict : formaliser où utile, pas de moteur systématique.** [S16].

### T24 — Workflow durable, orchestration métier, low-level job scheduling

Un orchestrateur conserve l'historique des étapes et relance après panne, avec temporisateurs/compensations, handlers idempotents ; Temporal fournit cette catégorie de mécanisme. Un workflow n'est pas identique à Journey (démarche utilisateur) ni à un job ponctuel ni à l'état d'un Order. Pertinent pour processus réellement longs, multi-services et pannes/reprises coûteuses à traiter. Nécessite définition d'étapes, version de workflow, transactional outbox/commit coordonné, reprise après side effect externe, audit et monitoring. Coûts opérationnels : workers, serveur, historiques, retries et migration de définition ; aucune garantie magique exactly-once sur appel de paiement externe. Alternative : tâches existantes, domain events, transaction et commandes owner, orchestration simple Python. Flutter garde état projeté + outbox, pas le workflow métier. Existant : Automation, owners, mobile BackgroundCoordinator ; aucun nouvel orchestrateur justifié sur la seule base d'un benchmark éditeur. **Verdict : réserver aux processus démontrés ; préserver l'automation déterministe.** [S17].

## 12.7 — Approches IA, génération et low-code

### T25a — UI générative / agents

La sortie d'un modèle peut proposer une liste de composants, un résumé ou un plan d'action ; tool calling permet au modèle de demander un outil, l'application décide de son exécution. Pertinent dans certains workflows d'intention réellement ambiguë, pas pour déterminer un tarif, un droit, un paiement ou l'état d'une démarche. Conditions : registre borné, validation owner, consentement, provenance, exceptions, confirmation avant effet sensible, fallback complet sans modèle ; prompt injection via pièces/texte et escalade de privilèges à traiter. Coûts : inférence, latence variable, tests non déterministes, confidentialité, supervision, drift des modèles, réseau. Alternative : stubs structurés, choix d'intention, recherche classique et handoffs contractuels. Local-first : pas d'obligation réseau IA ni de blocage de brouillon. Existant : contrat Mark prévoit sans LLM et Mayele/Molongo séparés ; ils ne sont pas à intégrer. **Verdict : reporté, ne pas générer dynamiquement une interface critique durant l'actuelle mission.** [S18,S19].

### T25b — Structured outputs et extraction assistée

Un modèle peut produire un objet conforme à un sous-ensemble de JSON Schema ; conformité structurelle ne garantit ni fait exact ni autorisation. La source éditeur indique refus, résultat incomplet et erreurs à gérer. Exemple : un document reçu pourrait contenir un identifiant candidat, pas une identité ni un résultat acquis. Dans la phase actuelle : MIME, métadonnées techniquement accessibles, URL et identifiants déterministes, demande de précision et conservation du fichier original. Ne pas inventer texte d'un audio indisponible ni enrichissement. Coûts : validation/évaluation, données externes, refus, erreurs et confidentialité. Alternative : parseurs simples, types/regex exactes, choix utilisateur. Conserver contrats et recherches existants mais aucune dépendance LLM. **Verdict : reporté ; schéma seul (T06) utile.** [S6,S18].

### T25c — IA on-device et modèles locaux

LiteRT illustre conversion et inférence mobile/edge de modèles avec accélération CPU/GPU/NPU ; cela peut éviter réseau pour certaines tâches, pas supprimer les dépenses de stockage, batterie, RAM, téléchargement, quantification, modèle update ou tests appareil. Nécessite validation sur matériel cible y compris modestes appareils, consentement, licence et limitation claire des erreurs. La confidentialité n'est pas garantie par le seul caractère local (logs, sauvegardes, télémétrie). Alternative : extraction déterministe, scan QR et capacités natives déjà intégrées. Pas de preuve de SDK de modèle local au manifeste ; aucun droit à en introduire. Contrairement à OCR classique ciblé éventuel, un LLM génératif embarqué a une autre surface de risque. **Verdict : étude future isolée, aucun raccordement maintenant.** [S20].

### T26 — Low-code/no-code et génération d'applications

Outils type FlutterFlow génèrent écrans et logique Flutter via édition visuelle/export. Les avantages sont rapides prototypes et collaboration sur variantes simples, non migration automatique des permissions, owner repositories, sync, sécurité, CI et règles complexes. Nécessite export contrôlé, versionnement, revue qualité, tests et chaîne de reproduction. Coûts : abonnement éventuel non autorisé, lock-in workflow/outillage, code généré complexe, conflits entre round-trips et modifications manuelles, duplication des primitives. Alternative : simple catalogue de composants existants et formulaire metadata-driven (T07), génération typée DTO, tests natifs. Ne pas remplacer une application Flutter mature ni administration Platform par un générateur générique. Un concepteur interne spécifique pourrait arranger sections approuvées à l'avenir si besoin validé ; cela relève de T09, pas d'un second IDE. **Verdict : pas de refonte ni dépendance, exploration de maquettes uniquement si besoin.** [S21].

## Synthèse croisée (identifiants pour matrice)

| Besoin | Approche minimale candidate | Approche à différer/écarter et pourquoi |
|---|---|---|
| Un ADN pour huit grammaires, accessibilité | T01–05 | T10/T26 ne sont pas requis ; risquent uniformisation |
| Formulaire versionné, adaptation légitime | T06–07, T08 | T09 seulement besoin récurrent multi-clients ; T10 trop large |
| Un même compte et plusieurs espaces | T14, T15 | T16 statistique et T25 reportés ; jamais permission par flag |
| Déploiement prudent sans casser anciens clients | T11, T12–13 conditionnels | remote config globale ou A/B obligatoire non justifiés |
| Démarche sans réseau, reprise, vérité | T17–21 sauf T19 réserve | aucune confirmation de paiement/Access par cache |
| Règles propriétaires / parcours corrects | T22–24 en natif et état owner | pas de second moteur de permissions ni workflow parallèle |
| Mark multimodal sans IA | T06, T07, T08, T14, T17–18 | T25a–c reportés |
| Diminuer coût de maintenance | T01–04, T06, T08 | T26 migration non justifiée |

## 3 scénarios discriminants de choix (propositions de qualification, non exécutés)

1. Space Transport vs Education, appareil hors ligne : T08 suffit-il pour présenter des structures distinctes et le retour de N3 sur son origine, avec projection déjà synchronisée ? Comparer seulement si T09 répond à une évolution réelle nécessitant modification de sections sans release. Vérifier version ancienne, section inconnue, accessibilité, poids réseau, temps de reprise, aucun droit supplémentaire.
2. Mark file intake, fournisseur IA non disponible : préserver média, détecter type et métadonnées, retrouver uniquement identifiants établis, demander une précision, handoff owner et résultat réel. Résultat attendu : aucun appel LLM nécessaire, aucune réception générique, confirmation correcte. T06–08/T17–18 suffisent si contrat respecté.
3. Paiement, Permission et Capacity revoqués ou modifiés entre deux synchronisations : afficher la donnée ancienne comme telle, ne jamais confirmer le résultat avant owner, préserver tentative et retrouver l'état réel après échec/crash/reconnexion. Tester idempotence, scope switch, auth expiration et fallback. Aucun T12, T19, T21 ou T25 ne remplace la transaction.

Mesures de qualification à instaurer seulement lors de futurs travaux justifiés : délai premier affichage utile local/distant, volume d'échanges, consommation mémoire, compatibilité client N/N-1, restauration/capture et erreurs de parcours, taux de confirmation métier correcte, mobilité, accessibilité ; coût de maintenance incluant nombre de contrats et configs à maintenir. Pas d'objectif de clics artificiels, pas de benchmark inventé.

## Références primaires consultées et niveaux de lecture

Consultations web du présent lot. « O » page originale ouverte et passages exploités ; « E » extraits indexés de la source primaire effectivement lus (pas lecture intégrale) ; « I » accès sans contenu lisible. Versions documentaires éventuellement plus récentes que le Flutter de Makolo : vérifier compatibilité réelle 3.47.3/Dart 3.13.3 avant tout usage. Documentation produit = description du mécanisme par son éditeur, non benchmark indépendant.

* S1 (O) Design Tokens Community Group, [Format Module 2025.10, 28 octobre 2025](https://www.designtokens.org/tr/2025.10/format/), statut, §3–8 (types, groupes et références, table de contenu). Community Group report, non W3C Recommendation.
* S2 (E) Flutter, [Architectural overview](https://docs.flutter.dev/resources/architectural-overview), couche widgets et paradigme réactif.
* S3 (O) S1 et contrat Métier palette/base, pas de bibliothèque Figma évaluée.
* S4 (E) Flutter, [Guide to app architecture](https://docs.flutter.dev/app-architecture/guide), repositories, views, viewmodels, commandes.
* S5 (O) Flutter, [Adaptive and responsive design](https://docs.flutter.dev/ui/adaptive-responsive), définition et scope ; page annonce Flutter 3.50. [Best practices](https://docs.flutter.dev/ui/adaptive-responsive/best-practices) (E).
* S6 (E) JSON Schema, [Conditional validation](https://json-schema.org/understanding-json-schema/reference/conditionals), [What is JSON Schema?](https://json-schema.org/overview/what-is-jsonschema).
* S7 (E) JSON Forms, [Introduction](https://jsonforms.io/docs), [Architecture](https://jsonforms.io/docs/architecture), [UI schema](https://jsonforms.io/docs/uischema/), [Rules](https://jsonforms.io/docs/uischema/rules/). Tentative d'ouverture racine www échouée ; extraits officiels disponibles, pas essai Flutter.
* S8 (E) Ryan Brooks, Airbnb Engineering, [A deep dive into Airbnb's server-driven UI system](https://medium.com/airbnb-engineering/a-deep-dive-into-airbnbs-server-driven-ui-system-842244c5f5), 2021, architecture Ghost sections/actions/schéma commun ; [Picnic Page Platform](https://jobs.picnic.app/en/blogs/server-driven-ui-in-picnics-page-platform), retour d'expérience équipe (E).
* S9 (repo) mobile runtime config et README.
* S10 (E) Flutter, [Offline-first support](https://docs.flutter.dev/app-architecture/design-patterns/offline-first), [Architecture patterns](https://docs.flutter.dev/app-architecture/design-patterns). [Ink & Switch, Local-first software](https://www.inkandswitch.com/local-first/) (I : aucun texte lisible ; non utilisé pour appuyer affirmation spécifique).
* S11 (E) OpenFeature, [Flag Evaluation API](https://openfeature.dev/specification/sections/flag-evaluation/), [Evaluation Context](https://openfeature.dev/specification/sections/evaluation-context/), [Introduction](https://openfeature.dev/docs/reference/intro/), typage, défaut et ciblage.
* S12 (O) Google Firebase, [Remote Config](https://firebase.google.com/docs/remote-config), capacités et mode fetch/cache/activation, rollouts et personnalisation. Ce dernier mécanisme statistique n'est pas recommandation pour Makolo.
* S13 (O) CNCF OPA, [Documentation](https://www.openpolicyagent.org/docs/), introduction et Rego ; séparation décision/enforcement.
* S14 (E) Flutter, [Restore state on Android](https://docs.flutter.dev/platform-integration/android/restore-state-android), restauration navigation et budget natif.
* S15 (O) Flutter, [Optimistic state](https://docs.flutter.dev/app-architecture/design-patterns/optimistic-state), exemple et erreur.
* S16 (E) W3C, [SCXML Recommendation 1 September 2015](https://www.w3.org/TR/2015/REC-scxml-20150901/), §3 et configurations.
* S17 (O, introduction seulement) Temporal, [Platform Documentation](https://docs.temporal.io/), exécution durable, aucune installation ni test comparatif.
* S18 (O) OpenAI, [Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs), introduction/conformité/refus. Documentation mécanisme, aucun choix fournisseur.
* S19 (O) OpenAI, [Function calling](https://developers.openai.com/api/docs/guides/function-calling), architecture outils, pas d'autorité autonome.
* S20 (O) Google AI Edge, [LiteRT](https://developers.google.com/edge/litert), conversion/runtime/hardware acceleration. Aucun benchmark ni compatibilité Dart démontrés.
* S21 (O/E) FlutterFlow, [What is a Project?](https://docs.flutterflow.io/resources/projects/), générateur et export du projet ; pas d'évaluation des tarifs ou de la licence particulière, ni nouvel abonnement.

## Conclusion

La technologie décisive n'est pas une nouvelle intelligence ou un langage universel d'écrans. Makolo dispose déjà de l'ossature permettant la plupart des adaptations : des contrats owner-backed, des projections, des composants natifs, une grammaire métier, un contexte, des repositories, une configuration et une continuité locale. La valeur de tout complément doit être démontrée contre cette base en mesurant un parcours réel. Aucun outil externe n'est requis par défaut ; les alternatives conditionnelles restent consultables lorsque la nécessité apparaît. Ce lot ne certifie aucune implémentation ni ne préjuge les décisions des autres lots.
