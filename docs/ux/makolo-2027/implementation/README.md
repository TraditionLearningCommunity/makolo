# Makolo 2027 — Plan directeur et revue des 60 décisions

**Statut : exécution coordonnée autorisée le 30 décembre 2026 à 00 h 30 CAT**, après réconciliation M10 et selon les portes R0–R7. Le mandat de revue du 29 décembre 2026 demeure la référence historique ; les 60 décisions et leurs critères sont conservés. Base PR #522 : `c3c33cf9f619ae4e61590e455ecfde1544a48d92`, main observé `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Ce document complète, ne remplace pas, [l'étude unifiée](../README.md), [la matrice canonique](../10-MATRICE-DECISIONS.csv), [les besoins](../02-BESOINS-DETAIL.csv), [les scénarios](../11-SCENARIOS-QUALIFICATION.md) et [la feuille de route R0–R7](../12-SYNTHESE-FEUILLE-DE-ROUTE.md). Les IDs, critères et fiches originaux restent intacts ; ce document contient les arbitrages de réalisation, non une nouvelle source de vérité métier.

## 1. Patrimoine et limites

Sources directement consultées : matrice CSV (60 lignes, 33 colonnes), tableau Markdown des décisions, README et feuille de route des deux phases, catalogue de scénarios (V01–V34 relus), cartographie S001–S087 et annexes, AGENTS.md, README racine et mobile, extraits du blueprint, du runbook et du current-program-status, contrats maître Now/Ongoing/Découvrir, NowMe, transversal Mature, Moi/Nous, Métier 31/10, Nous 03/11, Journey N3 14/11, Jour J/Live 09/11, Mark 10/12 ; registre d'achèvement fonctionnel P46/P47 et comparaison depuis e4c90d4. Les sources secondaires non relues intégralement restent référencées dans [lot 01](../01-SOURCES-ET-CONTRATS.md) ; aucune prétention d'audit exhaustif des 87 textes, des 76 scénarios ou du runtime. Les décisions ci-dessous sont une revue de toutes les propositions de la matrice, pas une certification du code ni une validation humaine. Avant chaque lot, relire les contrats propriétaires complets, migrations et tests concernés au HEAD courant.

Références de précédence : [AGENTS](../../../../AGENTS.md), [blueprint](../../../architecture/makolo-domain-blueprint.md), [runbook](../../../operations-runbook.md), [statut](../../architecture/current-program-status.md), [contrat maître](../../Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md), [transversal](../../Makolo_Contrat_Transversal_Mature_Experience_2026-10-06.md), [Moi/Nous](../../Makolo_Contrat_Moi_et_Nous_Gele_2026-10-06.md), [Métier](../../Makolo_Metier_Experience_Grammaire_Unique_Archetypes_Profondeurs_Contrat_Fige_2026-10-31.md), [Journey N3](../../journey-n3-specification-implementation-2027-pr522.md), [Mark](../../mark-action-flow-2026-12-10.md). Attention : les liens vers les contrats UX depuis ce sous-dossier nécessitent deux niveaux de remontée ; voir index canonique lot 01. Les addenda explicitement validés complètent leurs contrats ; le texte Jour J/Live du 09/11 est intitulé cible proposée à valider avant gel, ne vaut pas à lui seul modification des API gelées. Ne jamais convertir une maquette en fixture métier.

Invariants : Activity noyau, Event verticale ; Profile personne, Space acteur collectif, viewer humain ; Assignment responsabilité, Mandate/Permission autorité, Team/Group/Membership sans autorité implicite. Requirement/Form/Resource/Proof/Trust Credential/AccessCredential distincts, Readiness dérivée ; Access droit, credential représentation, use observation ; Capacity quantité, Placement position ; Waitlist ≠ Live Queue, JourneyStep ≠ checkpoint, Dossier/Project ≠ gestionnaire générique. Aucune composition ne transfère droits, paiements ou données privées. Django décide ; API projette ; Flutter compose et conserve selon scope, sans vérité parallèle. Local-first silencieux, actions sensibles revalidées, aucune mutation fictive. Les surfaces Now/En cours/Découvrir ont des unités sémantiques distinctes ; Moi ≠ Nous, huit grammaires Métier, Mark officiel et deux pages Mark/Brouillons selon addendum ; pas de feed, de score, d'IA, de dépendance métier externe obligatoire. Jour J lié à Occurrence, Live facultatif. Préserver repères, accessibilité, gestes existants, continuation MORE/END/UNKNOWN et données privées.

## 2. Revue individuelle

Légende : Q = conserver et qualifier (correctif uniquement sur écart) ; C = candidat à correction/consolidation après preuve ; P = pilote conditionnel et mesuré ; R = reporter/rejeter dans ce programme. Le lot unique indiqué est propriétaire de l'exécution ; les autres lots réutilisent les preuves. Les scénarios cités sont les références canoniques de la matrice, non des tests exécutés.

| ID | Verdict / lot | Arbitrage concret et critère de sortie |
|---|---|---|
| D01 | C / M31 | Now sans snapshot : réutiliser state view et destinations, ne pas injecter Découvrir ; inconnu distinct de vide, navigation utilisable. V02/03/06/28/29. |
| D02 | C / M31 | Reproduire garde de calme invalidé/legacy avec projection owner et WAIT/MONITOR ; pas de TTL arbitraire ; calme établi seulement. V02/04/05/06/28. |
| D03 | C / M34 | Inventorier messages réellement redondants après P47 ; supprimer seulement bruit, conserver refus et conséquence sensible ; section locale utile sans cascade. V04/05/10/17/26/31/33. |
| D04 | P / M32 | Restaurer ancre stable, filtre, profondeur par acteur ; ne pas historiser sur serveur ; autorité et focus avant restauration. V05/11/22/29/30/33. |
| D05 | Q / M21 | MOB18 et runtime déjà présents ; tester callbacks/poll/realtime tardifs et origine legacy, ne pas créer autre kernel ; aucune frame d'ancien scope. V06/08/09/16/21/24/32. |
| D06 | C / M22 | Draft/outbox existants, éprouver process death et version ; compléter seulement trous, ne pas envoyer un brouillon. V07/08/13/14/15/18/21/31. |
| D07 | Q / M23 | Access/Payment/Journey/Jour J/Live : vérifier conséquence et refus owner, pending ≠ succès ; aucun moteur de transitions parallèle. Critères D07 et V18/19/20/24. |
| D08 | Q / M32 | Discovery curseur et scope déjà traités P46 ; requalifier corpus partiel, filtre, GPS et reprise ; aucune pertinence client inventée. V10/11/12. |
| D09 | Q / M41 | Garder Mark officiel, intake, reçus et handoffs ; reprendre tests Q03 existants et compléter appareil. V13/14/31. |
| D10 | P / M34 | Réutiliser primitives F1/F2 et composants typés ; extraire motif seulement si sémantique identique sur plusieurs archétypes. V25/29/30/34. |
| D11 | C / M26 | Contraste, focus, overflow et accessibilité : corriger défaut réel sans nouvelle charte, texte x2 et TalkBack. V29/30. |
| D12 | Q / M31 | Aide à la demande et progressive disclosure, pas de segmentation novice/expert ni salutation répétée ; comparer première visite et retour. V01/02/05/28. |
| D13 | P / M31 | Piloter composition directe Now après R1/R2 ; mesurer utilité et code, abandonner abstraction sans gain ; aucune DSL/SDUI globale. V02–V06/34. |
| D14 | P / M33 | Schéma seulement pour variation Form réellement owner, champs allowlist et version ; fallback spécialisé et brouillon intact. V07/15/29/31/34. |
| D15 | Q / M44 | Conserver réconciliation/outbox owner ; rejeter CRDT général, tester conflit et absence de fusion privée. V07/08/17/18/21/22/31. |
| D16 | R / M90 | Garder config typée locale ; remote flags uniquement autre mandat avec besoin de rollout ; pas A/B engagement. V01/09/30/34. |
| D17 | R / M90 | IA et personnalisation statistique reportées, pas de CTA générés ni de clé fournisseur indispensable ; déterminisme maintenu. V01/03/10/13/14/34. |
| D18 | Q / M10 | Q07 : le mandat complémentaire ratifie les dispositions composables selon domaines propriétaires ; choix/consentements/validations explicites lorsque nécessaires. Pas de fusion de comptes réels durant tests, CI sécurité non contournée. V08/09/24/27. |
| C01 | P / M34 | Liens et alias réellement owner, recherche ≠ Découvrir ≠ Mark ; rejeter palette universelle. Q2C01. |
| C02 | C / M33 | Réemploi version exacte : P10 a déjà corrigé Web ; tester parité Flutter/owner, provenance visible, preuve ≠ satisfaction. Q2C02. |
| C03 | P / M33 | FormVersion/DraftRepository existants ; reprise section utile, validation propriétaire ; mesurer ressaisie évitée. Q2C03. |
| C04 | P / M33 | Autofill ordinaire explicite, éditable ; exclure secret/KYC/preuve/autre acteur ; saisie manuelle disponible. Q2C04. |
| C05 | R / M90 | Pas de batch générique ; éventuellement action réversible répétitive mesurée, résultats par objet, aucun batch mandat/paiement/access. Q2C05 si réouvert. |
| C06 | Q / M34 | Automation/Domain Events existants ; pas de scheduler parallèle, anticiper uniquement fait établi, aucune notification superflue. Q2C06. |
| C07 | C / M23 | Reprendre distinction annulation locale, compensation owner et irréversible ; pas d'undo universel, relecture après incertitude. Q2C07. |
| C08 | Q / M34 | Comparaison déterministe de grandeurs comparables et conditions connues ; pas de solveur universel, décision humaine. Q2C08. |
| P2D01 | Q / M24 | Identifiant/mot de passe autonome, email facultatif ; récupération uniquement moyen vérifié, aucune promesse impossible ni énumération. Q2D01. |
| P2D02 | Q / M21 | UserDevice/UserSession et token store existants ; tester révocation ciblée, distinguer logout local et distant. Q2D02. |
| P2D03 | Q / M21 | Chiffrement/liaison origine existants ; perte clé, OEM backup et changement acteur ; aucun fallback clair/effacement forcé. Q2D03. |
| P2D04 | C / M24 | Partage minimal par owner, audience et version ; rétention/export à arbitrer, pas de transfert de Profile complet. Q2D04. |
| P2D05 | Q / M23 | Vault et tombstones ; rejouer expiration/révocation/concurrence, respect autorité déléguée explicite, aucune confirmation optimiste. Q2D05. |
| P2D06 | C / M23 | Matrice confirmations selon conséquence, réutiliser transitions owner ; aucune confirmation de lecture ni moteur risque global. Q2D06. |
| P2D07 | P / M24 | Passkey/step-up optionnels seulement après politique récupération et coût justifiés ; ne pas remplacer login autonome. Q2D07. |
| P2D08 | R / M90 | Conserver Trust/Proof/Access distincts et vérification interne ; VC externe reporté avec B3. Q2D08 seulement si besoin futur. |
| P2D09 | Q / M25 | Audit supply-chain et logs minimaux, contrôle MASVS proportionné ; aucune exception CI ni service télémétrie obligatoire. Q2D09. |
| E01 | P / M27 | Mesurer démarrage et contenu utile avant déplacer bootstrap ; conserver binding/DB/session et ingress unique. Q2E01, 30 départs/classe proposés. |
| E02 | P / M27 | Profiler frame UI/raster/mémoire, isoler hotspot démontré ; pas d'isolate/repaint systématique ni variante de navigation par appareil. Q2E02. |
| E03 | C / M28 | Coalescence et delta existants, conversation modifiée P46 ; compter doublons, annuler scope ancien, prioriser mutation sensible ; pas nouvelle sync. Q2E03. |
| E04 | C / M28 | FileStore/cache existants et Reader P47 ; mesurer octets et disque, préserver original, quota documenté, interruption/reprise. Q2E04. |
| E05 | Q / M28 | WorkManager, timers et backoff existants ; mesurer Doze et arrêt ancien runtime, aucune exécution à heure garantie. Q2E05. |
| E06 | P / M28 | Z12 et tests SQL présents ; mesures PG 1/10/30 et tailles projection avant index/cache ; owner et scope inchangés. Q2E06. |
| E07 | Q / M21 | Upgrade réel N-1/N, migration et pression disque, données/outbox conservées ; pas de downgrade destructif. Q2E07. |
| E08 | C / M26 | FR/EN, dates/fuseaux, texte x2 et TalkBack ; ne pas assimiler localisation framework à traduction complète. Q2E08. |
| E09 | Q / M10 | Gates existantes au SHA exact, aucun test affaibli ni relance aveugle ; rapport des skips/annulations. Q2E09. |
| E10 | Q / M25 | Noop/Sentry optionnel ; canaris synthétiques et contrôle payload complet, zéro donnée interdite, TTL/quota à valider. Q2E10. |
| B101 | Q / M41 | PermissionGateway/capture/picker/partage existants ; refus natif avec alternative, staging isolé et original préservé. Q2B101. |
| B102 | Q / M42 | Resolver/manifest déjà présents, App Links DEV désactivé selon README ; vérifier domaine/signature/route et revalider owner, pas activation automatique. Q2B102. |
| B103 | C / M42 | Inbox et notifications existantes ; contenu verrouillé minimal, push signal, direct reply seulement pilote séparé. Q2B103. |
| B104 | C / M42 | Widget ambient existant ; éprouver vieillissement, clear et absence scope, aucun calme inféré ; réutiliser résultat M31. Q2B104. |
| B105 | P / M42 | Un ou deux raccourcis statiques non sensibles si gain prouvé ; destination habituelle conservée ; pas d'historique dynamique ni tile lanceur. Q2B105. |
| B106 | Q / M26 | Gestes OS, retour prédictif, clavier, biométrie locale, alternative accessible ; pas autre routeur. Q2B106. |
| B107 | R / M90 | Live Updates/Activities uniquement besoin suivi réel, opt-in, fin/arrêt owner et budget ; ne pas imposer Live. Q2B107 si rouvert. |
| B108 | R / M90 | NFC/iOS/tiles reportés ; QR, Web et saisie existants ; aucune plateforme non disponible promise. Q2B108 si rouvert. |
| B201 | Q / M41 | Mark multimodal existant, brouillon et pièces ; pas QR/localisation automatique ni IA ; qualifier reçu distinct de compréhension. Q2B201. |
| B202 | Q / M22 | Brouillon local par défaut, résultat owner synchronisable ; aucune réplication privée implicite ; IndexedDB Web à vérifier. Q2B202. |
| B203 | Q / M44 | Même ID et résultat owner sur deux appareils ; conflit détecté, version exacte ; nouvelle revision seulement défaut reproduit. Q2B203. |
| B204 | Q / M21 | Perte appareil, révocation et récupération ; pas de promesse remote wipe hors réseau ; isolation contrôlée sur vrai matériel. Q2B204. |
| B205 | Q / M43 | Handoffs contractuels, retour exact et refus ; ne pas créer domaine orchestration ni transférer autorité. Q2B205. |
| B206 | P / M41 | Envoi/receipt et timeout idempotent existants ; upload résumable uniquement si besoin quantifié, conserver original. Q2B206. |
| B207 | Q / M44 | Même fixture owner Web/mobile, composition adaptée ; pas moteur UI partagé, documenter écart réel. Q2B207. |

Les références V abrégées dans cette revue ne remplacent pas la totalité des critères de la ligne CSV ; reprendre tous les critères canoniques au lancement du lot.

## 3. Plan directeur : quatre programmes, lots et portes

Chaque lot a un responsable à affecter dans le registre avant écriture. Les périmètres ci-dessous sont familles de fichiers candidates, pas réservations actives ni inventaire exhaustif. Le manifeste exact (fichiers, migrations, tests, SHA, autorisations) est obligatoire avant GO du lot. Le travail fonctionnel existant n'est pas suspendu.

| Lot | Programme / porte | Périmètre et sortie |
|---|---|---|
| M10 | 1 / R0,R7 | Dot : achever Q01–Q08, CI/security et référence SHA. Q07 suit son propre mandat complémentaire du 30 décembre ; aucune politique propriétaire inventée. |
| M21 | 2 / R1 | Auth, runtime/origin binding, DB scoped, sessions, migration et révocation appareil. Rejouer négatifs scope/legacy avant tout correctif. |
| M22 | 2 / R1 | DraftRepository, outbox et reprise process death, Web local privé. Aucun sync universel, aucune perte ou envoi automatique. |
| M23 | 2 / R1 | Owners Access/Payment/Requirement/Authorization, confirmation proportionnée, idempotence et réconciliation. Test sans paiement réel. |
| M24 | 2 / R1 | Accounts/Sharing/Trust, récupération, confidentialité et éventuel pilote passkey distinct. Politique humaine obligatoire avant changement. |
| M25 | 2 / R1,R2 | Observability et sécurité, canaris, no-op, rétention et coûts ; pas télémétrie intrusive. Supply-chain reste M10. |
| M26 | 2 / R2,R3 | Design primitives, accessibilité, OS gestures, locale FR/EN ; mesurer puis corriger débordements et focus. |
| M27 | 2 / R2 | Baseline startup/raster/mémoire, profile builds et appareils modestes ; aucun déplacement de bootstrap avant preuve. |
| M28 | 2 / R4 | Sync/media/background/PG, mesures R2 puis correction ciblée et requalification ; M21/M22 doivent libérer les fichiers partagés. |
| M29 | Transversal / R0–R7 | Autonomie des systèmes, frontières des dépendances et installations, CI sélective avec conservation des preuves, APK/artefacts, absence de distribution volontaire ; qualification réelle de chaque changement. Voir [autonomie](M29-AUTONOMIE.md) et [qualification sélective](M29-CI-QUALIFICATION.md). |
| M31 | 3 / R3 | Now personnel/Space : pilote situation connue/inconnue, premier usage/retour, aide contextuelle, calme vrai. Référence M21/M27 ; pas de redesign navigation. |
| M32 | 3 / R3 | Navigation/Discovery et reprise par ancre ; attendre clôture P46 sur les repositories/routes ; pas de scoring local. |
| M33 | 3 / R3 | Form/Resource/Journey : reprise et réemploi exact, préremplissage ordinaire si autorisé ; respecter N3 et version. |
| M34 | 3 / R3,R4 | Extension des compositions et de l'aide déterministe ; uniquement motifs prouvés, huit archétypes et surfaces spécialisées conservés. |
| M41 | 4 / R5 | Mark/Files/capture et receipt, qualifier multimodalité et transfert ; aucun changement de symbole ou de grammaire. |
| M42 | 4 / R5 | Ingress, liens, notifications/widgets/raccourcis ; sécurité lockscreen et repli, dépend M21/M31/M41 selon geste. |
| M43 | 4 / R6 | Handoffs autorisés entre capacités ; aucun nouveau domaine ni droit implicite, retour exact. |
| M44 | 4 / R6 | Web/mobile multi-device, conflits et versions, résultats owner identiques ; pas de transfert privé implicite. |
| M90 | Hors réalisation | B3/F, remote flags, CRDT universel, VC externe, NFC/iOS/tiles, batch générique et autres pistes conditionnelles : pas de développement ni achat. |
| M70 | Tous / R7 | Rejouer catalogue V/Q2, tests owner/PG/Web/Flutter/Android, comparer référence/candidat, revue produit et verdict bêta. Aucun merge/déploiement implicite. |

### 3.1 Spécification d'expérience du pilote Now

Conserver le shell, les commandes, le vocabulaire et la question « Qu'est-ce qui compte maintenant ? ». Première entrée : lire immédiatement ce qui est légitimement acquis ; si aucune projection, chargement borné seulement pendant acquisition réelle, puis état inconnu distinct de vrai vide. Les destinations stables restent disponibles ; une aide volontaire ou un raccourci de reprise n'apparaît que s'il correspond à une capacité existante et à un contexte établi. Ne pas afficher une liste d'opportunités, un catalogue artificiel de boutons ou un tutoriel automatique. Retour depuis En cours/Découvrir : restaurer contexte et position, pas de nouveau splash, pas de salutation, pas de rafraîchissement global répété. Situation calme établie : conserver « Tout est en ordre » ; aucune obligation artificielle. Situation partielle : contenu utilisable d'abord, conséquence locale seulement si nécessaire. Situation sensible inconnue : ne jamais garantir accès, readiness, paiement ou absence d'attention. Changement de scope/révocation : masquer immédiatement ce qui n'est plus autorisé, priorité sur stabilité du scroll. Compare première visite, retour, interruption, réseau lent/absent, reprise après absence, texte agrandi, profil/Space. Critère : même destination, zéro faux calme ou fuite, aucune cascade, moins de gestes/attente sur tâche réelle. Si échec du pilote, conserver composition directe et corriger uniquement l'écart.

### 3.2 Spécification de réemploi et reprise

La personne choisit explicitement une ressource et sa version autorisée ; afficher provenance et conséquence, ne pas substituer silencieusement une version plus récente. Le propriétaire du formulaire/Requirement décide admissibilité et satisfaction ; préserver réponse et pièces locales en cas d'interruption. Un brouillon non soumis reste un brouillon, une intention outbox reste en attente, un reçu Mark n'est pas une compréhension ni une action accomplie. Reprise par identité stable, actor/backend exact, contrôle de version et autorisation ; aucune transmission privée cross-device par défaut. Mesurer ressaisies, gestes, réussite après interruption et refus exacts. Aucune confirmation redondante pour lecture ; confirmation unique proportionnée à l'engagement et revalidation si conséquence/version a changé.

## 4. Coordination et registre initial

Au SHA étudié : 19 workflows PR, 16 success, Mobile CI 52615181206 et CI 52615181256 actifs, Security supply chain 52615181334 failure. APK 52615181121 success ne prouve pas la recette Android. Le registre P47 rapporte alerte Pillow et résultats partiels Flutter/Django ; ne pas neutraliser les tests résiduels Intelligence même si nouvelles fonctionnalités IA hors périmètre. [Registre fonctionnel](../../../implementation/functional-completion-2026-12-28/ETAT-CONSOLIDE.md). Comparaison e4c90d4…c3c33cf9 : 3 commits, modifications applicatives récentes dans conversation_repository.dart, conversation_screens.dart, discovery_repository.dart, discovery_routes.dart ; tests now_selector, post_login_handoff, conversation, discovery, notifications, Journey. P46/P47 et Reader sont réservations prudentes à confirmer auprès de Dot, non une connaissance de son checkout local.

| Périmètre | État initial | Règle |
|---|---|---|
| docs/ux/makolo-2027/implementation/ | Revue documentaire autorisée | ChatGPT rédige ; synchroniser index, préserver sources. |
| Q01–Q08, CI, dépendances, tests actuels | Dot / programme 1 en cours | Ne pas toucher sans libération explicite et réconciliation. |
| Conversation/Discovery/Reader, Now selector et handoff | Chevauchement observé | M21/M22/M28/M31/M32/M41/M44 restent sans écriture applicative. |
| Autres surfaces | Non réservées de manière démontrée | Audit collision obligatoire, aucune présomption de disponibilité. |

Avant lot : lire HEAD main et branche, PRs actives, derniers commits, worktree communiqué par l'autre intervenant ; déclarer owner unique et intégrateur, base SHA, périmètre exact et exclusions, tests, critères, gates. Le GO du 30 décembre autorise les travaux indépendants qualifiés et leur réconciliation sur la branche de #522, par candidats isolés ou branches temporaires. Le complément du 30 décembre à 00 h 49 CAT autorise conditionnellement l'intégration de #522 dans main puis le déploiement Vercel et l'APK d'artefact/GitHub et Firebase bêta existant, seulement après les gates de sécurité, intégrité et qualification. Aucune distribution publique/store ni contournement. Pas de deux écrivains sur même fichier/surface ; en cas de divergence arrêter et réconcilier, ne pas forcer push. Pour documentation, commit borné ; une nouvelle CI éventuellement déclenchée automatiquement est distincte, ne pas annuler celle de Dot. CI rouge ne bloque pas la revue, bloque intégration/release. Aucun GO applicatif inféré du GO documentaire.

Modèle de réservation à compléter pour chaque lot : ID / owner / branche / SHA / fichiers exacts / exclusions / dépendances / statut / tests / critères / date de dernière vérification / preuve / décision humaine. Statuts : proposé, prêt à qualifier, réservé, en cours, bloqué, qualifié, accepté ; jamais « livré » sur seule lecture statique.

## 5. Qualification et mesure

R0 : fixer SHA fonctionnel et environnements isolés. R1 : négatifs scope/autorité, process kill, mutation interrompue, révocation et migration ; données synthétiques, zéro fuite/faux succès/double mutation/perte. R2 : appareils Android modestes et récents, émulateur en complément, Web Chromium aux largeurs utiles ; profil build, réseau normal/lent/absent, cache froid/chaud, 30 démarrages par classe proposés, médiane/p95 et dispersion, temps au premier contenu utile, frame UI/raster, mémoire, octets, batterie/stockage et nombre de requêtes ; aucune valeur inventée. Mesurer tâches accomplies, reprises, ressaisies et erreurs, pas rétention. R3–R6 : comparer candidat à baseline même fixture, refuser régression autorité/a11y/continuité ; seuils numériques à valider après baseline. R7 : rejouer tous scénarios applicables et noter non-applicables justifiés ; catalogue canonique, pas de test ajouté dans ce mandat. Django manage.py check, migrations/check, tests propriétaires, PostgreSQL concurrence ; Flutter génération si impact, formatter canonique, analyse, tests et APK ; Web E2E et Android réel. Aucune qualification de production par ce document.

## 6. Arbitrages humains restants

Le GO général du 30 décembre est acquis, sous conditions du plan. Restent à arbitrer la politique de récupération sans moyen vérifié, rétention/portabilité et transfert explicite de brouillon, matrice confirmations à conséquence, appareils synthétiques, budgets performance et télémétrie, activation App Links/notifications facultatives, Q07 séparément. B3/F demeurent reportés. Les décisions M90 ne sont pas un backlog obligatoire. Le plan n'autorise ni modification de contrat gelé ni dépendance nouvelle. Si un besoin contredit un contrat, ouvrir un arbitrage versionné avec ancienne décision, preuve, nouvelle proposition, migration/compatibilité, propriétaire et approbation ; conserver l'historique.

**Prochaine action (actualisée au GO du 30 décembre) :** clôturer les correctifs M10, qualifier M29 par responsabilités réellement indépendantes, réserver M21/M22 et M27 sur les fichiers libérés. M31 est le premier pilote UX après R1/R2, pas une refonte. P48 est publié à [81b747d](https://github.com/TraditionLearningCommunity/makolo/commit/81b747d6535cb51a33ec955d71ac184334cd84c5), 72/72 cas localement ; la suite globale et la recette Android restent distinctes. Q07 : appliquer le mandat complémentaire et préserver les conflits non résolus. M90 reporté. Le GO de livraison est conditionnel, il ne vaut pas verdict vert.

## 7. Complément d’exécution du 30 décembre 2026, 00 h 49 CAT

Q07 : aucune substitution globale d'identifiants. Pour chaque objet, distinguer continuité déductible autorisée, continuité avec notification, choix du titulaire, consentements multiples, validation tierce obligatoire, conservation historique, transformation/rattachement owner, suspension, refus. Les catégories sont composables ; la notification ne remplace jamais une autorisation. Un mandat valide de la même personne n'est pas nécessairement une nouvelle nomination ; identité établie et contrat owner priment, aucune réactivation d'un mandat révoqué ni cumul de pouvoirs incompatibles. Les 316 relations et 97 références indirectes sont des inventaires de départ, non des autorisations de transfert. Préparation confidentielle, plan versionné, conséquences lisibles et choix autorisés, confirmation, transactions, concurrence, idempotence, récupération, continuité des références, réconciliation Web/Flutter. Aucun test sur des comptes réels.

Conditions de livraison : PR #522 vers main seulement après réconciliation, contrats, migrations compatibles, preuve de restauration, gates obligatoires effectivement réussies, vulnérabilités bloquantes résolues et absence de régression connue ; aucune fusion forcée ni dérogation. Les mesures matérielles indispensables à intégrité/sécurité restent des prérequis (ne pas les confondre avec des améliorations post-intégration). Après fusion vérifier main et SHA réel, puis Vercel existant, base Neon conservée, sauvegarde préalable, migrations nécessaires uniquement, démarrage et parcours essentiels effectivement qualifiés. APK finale depuis le SHA qualifié et la cible Vercel réellement vérifiée, signature DEV compatible et OAuth/Firebase, code version, artefact GitHub, distribution Firebase uniquement aux bêta-testeurs déjà autorisés. Aucune publication store ni effacement de stockage. Avant chaque étape, vérifier l'état réel ; si condition absente, préserver la version fonctionnelle et poursuivre les lots indépendants. Ce mandat ne rend aucun échec actuel acceptable.

## 8. Avancement et preuves du 30 décembre (seconde intégration)

Voir le [registre fonctionnel](../../../implementation/functional-completion-2026-12-28/ETAT-CONSOLIDE.md#palier-51-et-réconciliation-m21m24m26q07--30-décembre-seconde-intégration). M21.2/M24/P51 : montage Flutter 111/111 et backend combiné Q07 82/82, migrations synthétiques accounts0016/notifications0006. M26/Map : montage 64/64, défauts d'accessibilité et secours cartographique corrigés. M29 : transport API de preuve CI ciblé sans B310, 18/18 tests unitaires. Les suites ne sont pas cumulables ; R1/R2 non franchies globalement. Q07 identité commune/plan définitif/exécuteur, recette Samsung et Pillow restent ouverts. Aucune mutation réelle, main ou livraison. Préserver M90/B3/F.

## 9. Registre de convergence produit

[Registre de convergence et clôture produit](REGISTRE-CLOTURE-PRODUIT.md) : vue de suivi des programmes déjà existants, preuves et réserves par SHA, branches #522/#536/#539, PP et Métier, Q07, lots M21–M44 et portes R0–R7. Ce lien ne remplace pas les décisions ni les critères du présent plan.


## 10. Mandat ratifié du 31 décembre 2026, 21 h 18 CAT — maturité exploitable et commercialisable sans IA

Gilbert confirme le programme et les quatre compléments de clôture. L'objectif n'est pas un MVP ni la seule bêta : Makolo doit être mature, autonome, exploitable et commercialisable sans intelligence artificielle avancée. M70 porte donc la qualification finale du produit réel, au-delà de R7 technique/bêta. Ces compléments s'inscrivent dans les lots existants, sans nouvelle architecture ni nouveau train Métier.

| Complément ratifié | Lots / dépendances | Critère obligatoire de clôture |
|---|---|---|
| MC-1 — couverture fonctionnelle collective et personnelle | M10, PP01–40, MT1–MT8, deux registres, M31–M44, F0–F9 ; R1/R3/R5/R6 | Une preuve de parcours complet pour Profile et chaque archétype Space (généraliste, communautaire, éducation, prestataire, commerce, transport, créatif, média) : création et publication, préparation, engagement et réalisation, droits/mandats/relations, annulation/révocation, opérations et accès applicables ; Web/Flutter selon contrat, rôles simultanés, continuité après interruption. Aucun parcours fictivement disponible, aucune anomalie bloquante non résolue ou masquer par une CI verte. Mutualiser capacités/UX, conserver spécialisations. |
| MC-2 — chaîne commerciale réelle et fabrique Platform | F2/F3/F4/F5/F8/F9, Subscriptions/Entitlements/Commerce/Payment/owners et M10/M23–M24, R7 | Offres Profile/Space réellement préparées, versionnées, validées, publiées et visibles aux personnes éligibles ; acquisition/transition propriétaire, obligation/règlement sandbox, droit effectif **consommé** par les services, supervision, modification, retrait et historique, refus/rejeu/concurrence. Connexions/adaptateurs non IA justifiés, consentement et secrets séparés, disponibilité vérifiée, sans service fictif ni dépendance obligatoire. Les prix, moyens et conditions commerciales réels sont décidés/validés avant release ; ni test ni GO de travail ne vaut transaction réelle. |
| MC-3 — exploitation, sécurité et récupération de production | M21–M29, M70, Platform F6/F7/F9, runbook et [Release Kernel](../../../architecture/mobile-mature-release-kernel.md), R0/R1/R2/R4/R7 | Dossier de reprise : sauvegarde cohérente PostgreSQL et médias privés, restauration réellement exécutée dans environnement isolé représentatif, contrôles d'intégrité/droits, migrations compatibles, référence rollback et reprise vérifiée ; surveillance proportionnée, incidents, accès aux journaux autorisés, capacité, ressources/coûts et assistance opérationnelle. Budgets de disponibilité, temps de reprise et perte de données admissible établis et vérifiés, pas de valeur ni garantie inventée. Résoudre vulnérabilités bloquantes, pas de skip pour obtenir vert. |
| MC-4 — livraison Android, conformité et exploitation commerciale | M70, M21/M22/M24/M27, M41/M42/M44, Platform F9, release kernel et runbook ; MC-1–3 | Référence unique main candidate (sans fusion avant accord) : signature/type de build et version de production vérifiés, migration N−1→N sans perte locale, URL backend et dépendances/configurations Firebase/Google/stockage vérifiées, APK/AAB et artefacts reproductibles ; chemin de distribution et procédures de support maîtrisés, conditions utilisateur/ confidentialité et obligations applicables à confirmer avant exploitation. Recette réelle Samsung, Web desktop/mobile, appareils modestes et multi-appareils avec données synthétiques ; preuve finale de fonctionnement, pas de distribution publique/store sans autorisation. |

### Ordre de réconciliation et de réception

**#522 est la branche de convergence unique de toutes les réalisations pertinentes.** Préserver les travaux antérieurs déjà absorbés dans #522 ou main ; ne pas rouvrir les anciens chantiers M/Z/WS/MT, ni reproduire leurs anciennes implémentations. Pour #536, #539 et les autres branches réellement pertinentes, comparer les fichiers et comportements actuels, contrats, tests et apports effectifs encore manquants, pas le nombre de commits. Préférer la solution la plus aboutie, transférer uniquement les apports qualifiés absents et leurs preuves ; aucune régression ou duplication. Platform conserve sa branche #539 pendant sa qualification F0–F9 puis converge dans #522, après contrôle des collisions et résultats. #538 et systèmes auxiliaires n'imposent aucune dépendance à la clôture non IA. Aucune nouvelle IA, Mayele ni B3/M90.

R7 reste une porte de qualification technique et bêta, insuffisante seule. M70 se clôture commercialement uniquement si MC-1 à MC-4 sont attestés au candidat consolidé, défauts réels résolus ou reliquats non bloquants explicitement acceptés et recette humaine terminée. « Implémenté », « raccordé », « testé », « qualifié », « réceptionné », « prêt à exploiter » restent des états distincts. Une CI verte ne remplace aucune preuve de parcours ni de récupération. Les arbitrages indispensables sont signalés sans suspendre les travaux indépendants.

Le GO du 31 décembre confirme la poursuite autonome des corrections et de la finalisation ; **il n'autorise aucune fusion dans main ni mise en production**. Toute fusion dans main, migration de données réelles, distribution publique ou déploiement exige l'accord explicite applicable du responsable. Préserver la dernière version fonctionnelle jusqu'à cette décision.
