# Lot 04 — États d'expérience, local-first silencieux et contrat Now

Base : PR #522, SHA `c150120d4f91f98c2f1fde636338512ef2d52aa5`. Étude documentaire et lecture de code Flutter, pas de recette exécutée ni de modification. L'attention, les décisions et les relations sont des vérités des propriétaires métier ; le client compose et restitue, sans IA, sans inventer une urgence. Les situations décrites par l'utilisateur sont des exigences de l'expérience ; ci-dessous les constats de code sont séparés des hypothèses à tester.

## 1. Équation d'expérience et critères d'autorité

Le champ Now est une projection de situations d'attention, pas le résumé de toute activité, le journal, la recherche ou le moteur d'opportunités. Le contrat NowMe §38 reconnaît **calme ≠ nécessairement zéro situation** : des situations d'attente (WATCHED_BACKGROUND, TURN autre que Profile, WAIT/MONITOR) peuvent coexister. La sélection de Now doit respecter les données réellement autorisées. Le rendu ne classe pas un élément comme urgent en fonction de son simple timestamp.

Contexte métier autoritatif : Profile/Space, responsabilité, turn, habilitation, admission, faits, résultat, consequence, freshness de connaissance owner. Contexte local : écran, profondeur, sélection, position, état de chargement, snapshot et âge, accès local au média, connectivité constatée, brouillon et intentions/outbox, réglages accessibles du système. Il peut déterminer le geste et la composition de présentation, jamais l'autorité, une confirmation ou une réalité métier. Aucune collecte personnelle, surveillance comportementale ni anticipation par IA n'est nécessaire. Les deux fraîcheurs, métier et cache, demeurent distinctes.

## 2. Tableau des états et conduite

| ID | Situation observable | Rendu cible / formulation illustrative | Actions et repli |
|---|---|---|---|
| N04-01 | Ouverture, lecture locale non résolue | chargement initial discret de la surface ; aucun « Rien à afficher » ni calme prématuré | attendre résultat de lecture réelle, sans bloquer la navigation primaire |
| N04-02 | Aucun snapshot, bootstrap en cours | préparation du contenu, pas de succès | si échec et aucun contenu, état d'indisponibilité avec Réessayer lorsque réalisable |
| N04-03 | Inconnu sans snapshot et pas de pull en cours | « Votre situation n'a pas encore pu être vérifiée. » ou formulation équivalente | proposer réessai pertinent, conserver autres accès ; ne pas simuler une liste vide métier |
| N04-04 | Snapshot utilisable, données établies, refresh de fond | champ Now stable ; aucun message réseau de routine ; un geste utilisateur de refresh peut avoir une indication discrète | actions selon owner ; conserver position, filtre encore applicable, détail et cache |
| N04-05 | Snapshot ancien lisible (non critique) | faits connus au niveau de garantie autorisé ; pas de bannière permanente expliquant le cache | fraîcheur/revalidation visible seulement au point de conséquence ; refresh silencieux |
| N04-06 | Snapshot ancien/expiré dont l'actualité conditionne la décision | conserver lecture admissible, indiquer la conséquence exacte : « Vérifiez cet accès avant de l'utiliser », p.ex. | action propriétaire non exécutée sans autorité/politique avant action ; aucun résultat fictif |
| N04-07 | Snapshot partiel, contenu exploitable | afficher les situations établies ; ne pas inventer les éléments manquants ni conclure calme ; indication ciblée si lacune empêche la compréhension | possibilité de poursuivre les actions réellement établies ; réessai attaché à la section bloquée |
| N04-08 | Snapshot partiel sans contenu exploitable | « Certaines informations manquent. » ; pas d'empty métier ni de succès | réessayer si possible ; préserver contexte/other surfaces |
| N04-09 | Calme explicitement établi, source complète, scope courant, connaissance et snapshot encore valides | « Tout est en ordre. ✓ » (§38) possible, avec information d'attente si présente et utile ; aucun carrousel d'opportunités de compensation | laisser sortir, reprendre/découvrir par navigation existante |
| N04-10 | Dernier calme ancien, invalidé, expiration, connectivité inconnue ou perdu depuis revalidation nécessaire | ne pas affirmer l'actualité du calme ; distinguer dernier état connu et état actuel ; un seul message court si nécessaire | actualiser au retour de réseau ; éviter d'afficher une page vide comme succès |
| N04-11 | Recherche sans résultat (Découvrir) | exact « Aucun résultat pour … » selon requête connue | ajuster filtres ou revenir ; ne pas assimiler à Now calme |
| N04-12 | Attente légitime / prochain mouvement ailleurs | présenter état et acteur responsable, échéance si owner ; pas de fausse invitation à agir | consultation ou action légitime seulement ; différencier attente et blocage |
| N04-13 | Brouillon ou intention locale | état local distinct, reprise possible | action différée uniquement selon outbox autorisée ; pas de confirmation |
| N04-14 | Réponse réseau ambiguë à une mutation | attendre réconciliation owner, afficher « Vérification du résultat » au point de l'action | stratégie idempotence/preflight/refetch, jamais rejet/succès inféré |
| N04-15 | Permission refusée, révocation, expiration | supprimer accès non valide ; message de conséquence lorsque l'utilisateur le rencontre | retour sûr et purge/rétention selon contrat ; pas de lecture privée issue d'un vieux Profile |
| N04-16 | Migration ou scope modifié | lecture isolée, bootstrap approprié, effacer uniquement ce qui doit être invisible selon scope | aucune projection/résultat async d'un autre Profile, pas de remplacement destructive des brouillons admissibles |

Pour N04-09, ne pas exiger arbitrairement `items.length==0`, mais ne pas transformer un état calme avec situations en une sélection active. Si `actor_attention_state=calm` mais qu'une situation exige effectivement une intervention, ne pas décider la vérité côté client : incohérence de projection à diagnostiquer avec owner. Les labels disponibles dépendent des contrats payload existants ; ne pas inventer des états API pour réaliser cette table.

## 3. Constats précis dans Flutter au commit

**C04-01 — Socle à conserver.** `NowScreen._buildProjection` attend d'abord la livraison Drift si snapshot nul et attente locale ; une erreur sync antérieure ne décide pas à elle seule l'échec pendant cette attente. Il transmet `sourceInvalidated`, l'erreur, reachability au `NowSelector` et fixe `refreshErrorMessage: null` pour ne pas répéter les incidents au-dessus du contenu. `MakoloSurfaceStateView` permet un contenu connu avec erreur récupérable silencieuse si message absent. `MakoloFreshnessNotice` rend vide unknown/current/oldObservation/refreshRecommended et réserve les avertissements aux revalidations/expirations. Ceci correspond à disponibilité utile sans bannière systématique. Ne pas réécrire la synchronisation générique.

**C04-02 — Garde de calme actuelle et cas non fermés par lecture de code.** `NowSelection.isCalm` requiert selection empty, actor calm, `calmIsCurrent`, availability empty, aucune failure, reachability non temporarilyUnavailable, aucune situation. `NowSelector.select` détermine `calmIsCurrent` avec selection empty, terminal empty, situations vides et freshness différente de revalidationRequired/expired. La policy `personal.now` n'a pas de TTL général ; elle active revalidateAfterFreshUntil. Avec snapshot reçu auparavant, invalidation active et freshUntil futur, `FreshnessPolicy.evaluate` retourne refreshRecommended et **ce cas n'est pas exclu** de calmIsCurrent. Reachability unknown n'est pas exclue non plus. Si la projection alors fournie contient empty/terminal empty/calm et aucune erreur, la condition du code peut autoriser un calme non revalidé. La freshness owner partial/unavailable est prise en compte par failure, mais un état owner absent ou ancien autre que ces valeurs n'est pas explicitement interdit par cette garde. L'absence de payload fresh_until ne doit pas être remplacée par TTL inventé ; déterminer avec propriétaire les critères existants d'autorité et complétude, puis écrire test de projection réelle. Ce sont chemins statiques à qualifier, pas des incidents utilisateur reproduits.

**C04-03 — Héritage et complétude.** Pour une projection non C0 (`surface != now_me`), `NowSelector` fallback selection empty / terminal empty / actor calm si items vide. C'est un comportement explicite du code, pas la preuve qu'un payload de cette forme existe encore sur la branche. La compatibilité historique ne doit pas conclure au calme sans sémantique owner établie ; vérifier DTO et migration snapshot. La présence d'items malformés est rejetée si tous invalides, mais un mélange valides/invalides est filtré ; ne pas convertir une liste partielle en complète, ne pas détruire le contenu valide. Distinguer faute de parsing, scope invalide et manque d'observation.

**C04-04 — Calme et listes.** `_NowField` renvoie `_NowCalm` quand vide, mais `NowView.build` passe une vue empty distincte à `MakoloSurfaceStateView`, conditionnée à `selection.isCalm`. Les tests offline/partial démontrent l'intention de verrouillage ; ils ne prouvent pas que tous les cas invalidés/anciens sont couverts. Le calme avec WATCHED_BACKGROUND permis par contrat §38 n'est pas représenté par isCalm actuel (requiert listes vides). Qualifier un payload réellement émis avant complément éventuel côté présentation, sans créer de nouvelles catégories métier.

**C04-05 — Absence de projection et distinction utilisateur.** `_buildProjection` renvoie « Rien à afficher pour le moment. » quand projection absente, lecture locale terminée, aucune erreur et état global non syncing. Ce n'est pas le même message que « Tout est en ordre », mais il confond potentiellement inconnu non encore observé et vrai vide. La cible distingue ces états selon la source effective et la connaissance owner ; ne pas déclencher un appel bloquant à chaque reconstruction.

**C04-06 — Continuité préexistante.** `NowView` conserve ScrollController et selectedKey, identités stables et nuance nouveau leading item/pagination append. Compact ferme la profondeur via PopScope, grand écran split au seuil de design system. Le test « known calm is a successful quiet ending » construit directement NowSelection, calmIsCurrent par défaut true et reachability unknown ; il teste la phrase, non autorité/fraîcheur complète du selector. Plusieurs tests widget existants sont utiles et doivent être conservés mais relus au niveau de leurs fixtures. Pour l'action, vérifier la chaîne owner, pas le seul état visuel.

## 4. Qualification minimale reproductible à planifier (non exécutée)

| ID | Fixture / action | Assertion discriminante |
|---|---|---|
| N04-T01 | snapshot nul, Drift en attente, error sync précédent | loading puis contenu local, jamais indisponibilité prématurée |
| N04-T02 | snapshot absent après lecture, sync jamais réussi | inconnu ; aucun calme et aucune promesse métier |
| N04-T03 | C0 empty/terminal empty/calm + freshness owner fraîche, durée valide, contexte confirmé | calme autorisé ; pas d'invitation artificielle |
| N04-T04 | même fixture puis sourceInvalidated=true, freshUntil futur | jamais affirmation actuelle de calme sans revalidation autoritative |
| N04-T05 | même fixture puis reachability unknown, owner freshness absente/ancienne, horloge reculée ou expiration | aucune affirmation actuelle non établie ; vérifier policy, scope et source |
| N04-T06 | payload selection partial avec une situation valide et une invalide | contenu valide conservé ; pas de calme ; erreur action seulement si conséquence |
| N04-T07 | projection historique vide sans sémantique owner | pas de calme fabriqué ; préserver données admissibles d'autre source |
| N04-T08 | actor calm avec WAIT/MONITOR autorisé en arrière-plan | ne pas produire urgence ni masquer le fait utile ; respecter contrat §38 |
| N04-T09 | contenu connu offline, puis automatismes de retry/rebuild dix fois | aucun flash ou bannière répétée, contexte inchangé ; pas de faux succès |
| N04-T10 | visibilité/autorité d'une action expire pendant consultation | seule action concernée revalidée/refusée, charte sémantique et résultat owner |
| N04-T11 | action envoyée, interruption avant accusé, reprise et rejeu | décision serveur unique/idempotente ; état différé distinct ; preuve de persistance |
| N04-T12 | reprise Profile autre, snapshot en retard ancien Profile | pas de contenu, action ou projection ancienne très brièvement affichés ; contrôler stockage et scopes |
| N04-T13 | état calme et utilisateur choisit Découvrir | routes existantes, aucune copie des résultats dans Now |

## 5. Légendes conceptuelles avant/après (non captures)

- Avant-type à éviter : ouverture sans données → écran qui paraît vide → lecture « tout est en ordre » ou page remplie de suggestions. Après cible : lecture locale ou chargement honnête → calme uniquement établi, attention pertinente ou inconnu brièvement exprimé ; accès à Découvrir séparé.
- Avant-type à éviter : récupération réseau en fond → bandeau récurrent, scroll qui saute, boutons temporairement absents. Après cible : même contenu et sélection, nouveaux faits identifiables sans déplacement inattendu, seule autorité obsolète affecte l'action.
- Avant-type à éviter : action locale → badge vert « réussi » avant API. Après cible : intention/brouillon/pending → owner → réconciliation → résultat réellement confirmé ; rejet/attente visibles au bon endroit.

## 6. Références au SHA exact
- [NowMe conceptuel](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/ux/Makolo_NowMe_Contrat_Conceptuel_Gele_2026-10-05.md), §§30–42.
- [Selector Flutter](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/features/now/now_selector.dart), NowSelection/isCalm, NowSelector.select.
- [Now screen](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/features/now/now_screen.dart), _buildProjection, _NowViewState, _NowField, _NowCalm.
- [Freshness policy](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/sync/freshness.dart), FreshnessPolicy.evaluate.
- [Surface states](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/design/surface_states.dart), MakoloSurfaceStateView, MakoloFreshnessNotice.
- [Tests Now](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_screen_test.dart) : known calm, uncertain empty, offline calm, refresh error, sync scope, pending, compact N2.
- [Local Data Kernel](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-local-data-kernel.md), §§3, 11–19 ; [Sync & Continuity](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-sync-continuity-kernel.md), §§8–21, 24–29, 33–34.

Pas de déclaration de conformité générale : serveur/DTO, Web, synchronisation complète et appareil restent à qualifier pour ces cas ciblés.
