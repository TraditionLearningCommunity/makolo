# Makolo — Deuxième recensement des anomalies et exigences de révision

**31 décembre 2026 — deuxième campagne de recette, Web local et Samsung.**
**Statut : collecte consolidée, pas de correction applicative ni certification.**
PR #522, branche `fix/discover-a-continuation-context-20261014`.
Version principale effectivement éprouvée localement : `eae9fc3dc3ae552d86c8964def9ffceafafea9e8`. Version antérieure de modernisation : `b821f1ae7`. HEAD documentaire au début de publication : `725e4053ec2f22a376bed7765d5dc75c64023fbb` ; les corrections ultérieures ne sont pas réputées testées sur Samsung.

## 1. Objet, sources et méthode

Complément du [premier registre](REGISTRE-ANOMALIES.md), qui reste intact, et de la [couverture Profile personnel](COUVERTURE-PROFIL-PERSONNEL.md). Conserver les acquis, les anomalies persistantes et les nouvelles exigences issues de la deuxième recette. Les ID NOW-R, JJ-R, LIVE-R, TR-R, MEDIA-R et REV-J sont les références provisoires de la discussion ; des alias désignent parfois le même problème et ne doivent pas produire des correctifs indépendants.

Sources : captures Web 13h24, captures Samsung 13h28–15h27 et 18h12–18h43, observations directes de Gilbert, sorties PowerShell/Django sur SQLite, rapports GitHub [modernisation](NOW-MODERNISATION-2026-12-31.md), [acquisition](NOW-ACQUISITION-COUVERTURE-PERFORMANCE.md), [corpus](NOW-D-CORPUS-RECETTE.md), [producteurs](NOW-A-PRODUCTEURS-METIER.md), [Flutter](NOW-ACQUISITION-FLUTTER.md), [lot B](NOW-LOT-B-ACQUISITION.md). Les captures et sorties locales sont conservées dans la discussion de recette, pas recopiées comme pièces privées dans GitHub. Les rapports de développement ne remplacent pas les observations physiques. Les contrats canoniques restent la référence, notamment [UX Now](../../architecture/ux-now.md), [contrat maître](../../ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md), [Space Now/Découvrir](../../ux/Makolo_Contrat_Space_Now_et_Decouvrir_Gele_2026-10-06.md), et les contrats Journey, Conversations, Jour J, Live, recherche et local-first. Reprendre leurs versions canoniques lors de l'audit ; les pièces jointes historiques ne sont pas toutes relues lors de cette publication.

Légende : **O** observé ; **M** mesuré localement ; **P** persistant ; **A** amélioré/acquis à préserver ; **V** à vérifier ; **E** exigence exprimée ; **H** hypothèse non démontrée ; **N** non testé. P0 = blocage fonctionnel/risque majeur à traiter prioritairement, P1 = écart important, P2 = finition. Une priorité n'établit pas une fuite de données. Aucun point non retesté ne devient clos parce qu'un commit ou une CI existe.

## 2. Premier registre : réouverture de la qualification, pas effacement

Le premier registre contient les familles A–I, les compléments REV, Conversations CONV-A–G/22–59, NOW-01–11/14–16, ENC-01/02, les sujets Moi/Nous, accès, historique, veilles, passeport, dossier, projet, abonnement, comptes et autres surfaces. Sa section 30 documente des corrections Now sur données synthétiques, pas une clôture de la recette physique.

| Référence première campagne | Deuxième campagne | État |
|---|---|---|
| CONV-B | Web local /conversations/ : aucun accès visible pour commencer une nouvelle conversation, y compris responsive ; reprendre création directe, recherche de destinataire et droits. Mobile non requalifié ici. | O/P P1 |
| CONV-C | Page Web et panneau flottant Discussions présentent les mêmes conversations ; panneau gêne la version étroite. | O/P P1 |
| CONV-A | Liste Web lente, faible densité ; 3 requêtes achevées HTTP 200 d'environ 65,2 Ko chacune, 3,81/3,77/3,53 s ; quatrième en attente à la capture. Ne pas confondre avec mesures de projection Now. | O/M P1 |
| CONV-22–59 (ensemble) | Header Maya Ilunga répété, auteur technique mobile_mature_owner, densité, destination précise d'un point à vérifier, libellés divergents. Rattacher aux ID exacts lors de l'audit sans inventer une correspondance. | O/P/V P1 |
| NOW-01–08 | Densité, uniformité, répétitions, gestes, profondeurs et hiérarchie restent insuffisants malgré suppression de certains anciens libellés. | O/P/A P1 |
| NOW-09–11 | Examiner échéances, attente, temporalité et priorité opérationnelle ; pas de retour à l'ancien plafond ni de score arbitraire. | O/V P1 |
| NOW-14/15 | Recherche locale visible mais corpus non acquis introuvable ; filtres rapides demandés. | O/P/E P0/P1 |
| NOW-16 | Pertinence avancée reportée ; améliorer l'ordre déterministe à partir des faits existants, sans attendre Molongo/Mayele. | V P1 |
| REV-035 / Démarche | Répétition état, préparation, action et échéance insuffisamment expliquée. | O/P P1 |
| Autres entrées du premier registre, ENC et PP01–40 | Pas de clôture globale ; audit du code et recette à reprendre individuellement. | V/N |

La prochaine étape demandée par Gilbert est **l'audit des deux registres contre le code actuel**, avant nouvelle campagne de corrections : identifier chaque correction réellement présente, raccordée, testée et accessible. Pour le moment, consolidation documentaire seule.

## 3. Preuves mesurées : acquisition Now personnelle

Environnement : Windows, clone C:/Users/Public/makolo, Django SQLite db.sqlite3, branche propre au SHA eae9fc3dc, compte de recette beta_alain. manage.py check sans problème. Les chiffres ci-dessous proviennent des commandes exécutées par Gilbert, pas d'une nouvelle exécution de l'auteur de ce registre.

Avant modernisation/acquisition : 9 situations serveur (5 étapes Journey + 4 réceptions Obtention), 8 comptées à un moment sur mobile ; 6 illustrations. NOW_LIMIT=12. Couverture partielle, source dossier tronquée, continuation end. Élargissement temporaire en mémoire des fenêtres à 100 et de la page à 50 : 27 dossiers examinés, toujours 9 situations, couverture complete. Aucun changement persistant. Ancien coût Now autour de 20–25 s lors des incidents précédents : ne pas réintroduire les N+1 ; mesures non directement comparables.

Après eae9fc3 :

| Page | Situations | Bindings média | Durée projection (s) | Couverture / suite |
|---|---:|---:|---:|---|
| 1 | 12 | 0 | 3,407 | partial / more |
| 2 | 12 | 0 | 0,347 | partial / more |
| 3 | 2 | 0 | 0,295 | partial / more |
| 4 | 12 | 0 | 0,463 | partial / more |
| 5 | 12 | 0 | 0,232 | partial / more |
| 6 | 7 | 0 | 0,234 | partial / more |
| 7 | 12 | 3 | 0,251 | partial / more |
| 8 | 8 | 0 | 0,242 | partial / more |
| 9 | 9 | 6 | 0,328 | complete / end |
| Total | 86 | 9 | 5,802 (mesuré) | ready / complete |

59 Journey, 12 conversations, 11 action_proposal, 4 occurrence. 7 situations avec médias (7 images, 1 PDF, 1 document texte au total), 79 sans média. Les 57 premières situations n'ont pas de média. Six anciennes illustrations sont en page 9, trois artefacts sur une seule Journey en page 7. Durée moyenne des continuations ~0,299 s. Le diagnostic ne vérifiait pas l'unicité de tous les ID ni les temps HTTP/sync/rendu ; ne pas conclure absence de doublons physiques ou sémantiques. Complete signifie épuisement des sources de cette traversée, pas certification de tous les producteurs métier.

Dot rapporte, sur son corpus isolé, 78 Profile et 58 Space, 32 SQL initiales et 24 suivantes même avec 100 situations, 124 tests Flutter ciblés, 93 SQLite convergence, 17 Web finaux ; puis 1695 Mobile CI, analyse propre, 178 Web E2E + 2 ignorés, APK run 52984368109 artifact 18338500851. Ces comptes sont rapportés, non additionnables, pas des mesures locales. Space reste partiel sémantiquement ; non-conformité Web, Pillow et PostgreSQL étaient encore signalés, statut actuel à vérifier. Aucun déploiement revendiqué pour ce SHA.

## 4. Now : registre consolidé des observations et exigences

Conserver S1–S5 comme cinq manières composables de présenter les informations (signification, média, action, attente/surveillance, composition), ni cinq types de situations ni cinq cartes obligatoires. Une situation peut être plate, occuper plusieurs cartes ou intégrer un média dominant si utile. Une grande image n'est pas un défaut en soi. Le défaut est l'uniformité, la redondance et la mauvaise articulation.

| ID | Constat / attendu | État / priorité |
|---|---|---|
| NOW-R01 | Rôle réel du média et composition répétitive ; ne pas rendre toutes les situations identiques. | O/P P1 |
| NOW-R02 | Supprimer « Lire dans Makolo » et « Voir les détails » génériques ; ne pas remplacer par des icônes systématiques. Anciens textes supprimés, redondance restante. | A/P P1 |
| NOW-R03/04 | Pas d'entrée autonome précisément établie dans cette discussion ; ne pas inventer de symptôme. | V |
| NOW-R05 | Séparer lecture média, approfondissement et action propriétaire ; gestes compréhensibles. | A/P P1 |
| NOW-R06/07 | Formats multimédias utiles et lecteurs mutualisés ; image, PDF, audio, vidéo, document, carte via propriétaire ; aucun format fictivement déclaré supporté. | E/V P1 |
| NOW-R08/14 | Refonte esthétique : hiérarchie, densité, typographie, rythme, proportions, espacements, contrastes, iconographie et thème. Les écrans actuels ne répondent pas à l'ambition Makolo 2027. | O/P P1 |
| NOW-R09/17 | S1–S5 réellement composables ; diversité visuelle insuffisante dans la recette. | O/P P1 |
| NOW-R10/11/12/13 | Mutualiser Profile/Space, contextualiser, distinguer serveur/client/présentation ; même grammaire et médias selon droits. Ne pas recréer deux moteurs. | A/E/V P1 |
| NOW-R15 | Page intermédiaire Maya Ilunga recette 4 : même intitulé et même bouton Répondre sans information nouvelle. Supprimer profondeur inutile, conserver celles qui enrichissent réellement. | O/P P1 |
| NOW-R16 | Flèche isolée en bas d'un bloc d'attente, icône diagonale au coin, ligne perdue et deux gestes peu distincts. | O/P P1 |
| NOW-R18 | Corpus initial trop pauvre ; enrichissement quantitatif réussi mais variations numérotées répétitives. | A/P P1 |
| NOW-R19 | Réduire gestes inutiles ; destination précise, action réellement possible. | O/V P1 |
| NOW-R20 | Ancienne limitation à 9 situations serveur, désormais 86 localement ; pas de plafond fonctionnel arbitraire. | A/M |
| NOW-R21 | Ancienne troncature définitive des sources ; continuation personnelle 9 pages jusqu'à end vérifiée localement. Space et changements en cours de traversée à qualifier. | A/M/V P0 |
| NOW-R22 | « Vous avez tout vu » seulement si fin attestée ; texte non observé sur Samsung. | E/V P1 |
| NOW-R23 | Ancien écart 9 serveur / 8 comptées mobile non expliqué ; compter identités et parcours, pas seulement captures. | V P1 |
| NOW-R24 | Régression historique des plafonds non démontrée ; ne pas annuler optimisations. | H |
| NOW-R25/27 | Couverture métier des producteurs distincte de l'épuisement technique des sources. | V P0 |
| NOW-R26 | Générateur doit qualifier les situations réellement admises et la diversité qualitative ; enrichissement existant sans reset à conserver. | A/P P1 |
| NOW-R28 | Space : continuation technique améliorée selon rapport, couverture métier reste partielle ; recette physique non faite. | V P0 |
| NOW-R29 | Stabilité des curseurs, changement métier/permission entre pages, réconciliation, révocation. Nouveau mécanisme à préserver et qualifier. | V P1 |
| NOW-R30 | Média public de reconnaissance limité à JPEG/PNG unique dans projection personnelle examinée ; étudier autres bindings légitimes, sans quota décoratif. | O/V P1 |
| NOW-R31 | Échéance dépassée affichée deux fois dans le même bloc. | O/P P1 |
| NOW-R32 | Réception à confirmer et libellé d'action répètent nom complet ; réduire sans perdre sens. | O/P P1 |
| NOW-R33 | Nombreux points Maya Ilunga répétés ; composer si relation métier réelle, jamais regroupement automatique par personne. | O/V P1 |
| NOW-R34 | Point recette 4 puis conversation affichant recette 1/2 ; si même parcours, ancrage exact absent. Vérifier ID et navigation. | V P1 |
| NOW-R35 | « Votre tour » apparaît tard dans les captures ; vérifier ordre réel, priorité des faits temporels/opérationnels, indépendamment de l'ordre de scan. | V P1 |
| NOW-R36 | « Confirmer la lecture » / « J'ai pris connaissance » : harmoniser selon sens métier, pas uniformisation aveugle. | O/V P1 |
| NOW-R37/38 | Deux « Votre tour », deux « Votre place dans la file », même titre ; distinguer doublon ID, doublon de fait et engagements distincts. | O/H P1 |
| NOW-R39 | Dialogue Réponse personnelle accepte/refuse sans rappeler proposition, auteur, conditions ou conséquence ; décision éclairée obligatoire. | O P1 |
| NOW-R40/43 | Dialogue générique « votre réponse sera vérifiée » et boutons empilés mal articulés ; distinguer contrôle technique et validation humaine, simplifier. | O P1/P2 |
| NOW-R41 | Après acceptation/refus/annulation, réconciliation et disparition ou transformation de la situation ; résultat de la manipulation non établi par captures. | V P1 |
| NOW-R42 | Échéance dépassée sans préciser ce qui expire ni qui doit agir ; ne pas imputer le retard à l'utilisateur. | O/V P1 |
| NOW-R44 | Occurrences opérationnelles indifférenciées ; montrer contexte réel, occurrence/engagement si nécessaire, pas UUID. | O/V P1 |
| NOW-R45/46 | Filtres rapides horizontaux façon Découvrir : Tout, Jour J, Makolo Live, autres catégories contextualisées. Tout par défaut ; pas d'écrans indépendants. | E P1 |
| NOW-R47/48/49 | Filtrage rapide combiné à recherche, acquisition ciblée, mutualisation Profile/Space et conservation du contexte. | E P0/P1 |
| NOW-R50 | Six anciennes références média retrouvées en page 9 et anciennes images effectivement observées dans Flutter. | A/M/O |
| NOW-R51/52 | Audio, vidéo, PDF, document et autres ressources pertinentes des propriétaires : qualification insuffisante ; pas de contournement de l'allowlist JourneyArtifact. | V P1 |
| NOW-R53/54 | Corpus qualitatif et compositions combinées S1–S5 à éprouver sur situations différentes, pas seulement séries de tests numérotées. | O/E P1 |
| NOW-R55/56 | Chaîne serveur/API/store/UI des médias et acquisition différée ; préserver autorisation et performance. | V/E P1 |
| NOW-R57/58 | Premières 57 situations sans média, anciennes illustrations à la fin ; vérifier ordre global vs ordre d'acquisition. Ne pas promouvoir un média au détriment d'une urgence réelle. | M/V P1 |
| NOW-R59 | Première projection 3,407 s, suivantes ~0,299 s ; diagnostiquer coût initial, mesures SQL/HTTP/Flutter séparées. | M P1 |
| NOW-R60 | Trois fichiers privés Journey et 15 pièces jointes Conversations présents ; disponibilité des autres ressources et lecture native restent à qualifier. | A/V P1 |
| NOW-R61 | Refonte de présentation entière, pas petites retouches de marge/couleur ; validation visuelle réelle avant clôture. | E/O P1 |

## 5. Journey et Conversations : défauts intersurfaces

| ID | Constat / attendu | État |
|---|---|---|
| REV-J01 | Accueil de stagiaire : En attente d'approbation, La démarche attend une validation, Une demande attend une décision. Même état trois fois ; historique légitime, autres blocs doivent se compléter. | O/P P1 |
| REV-J02 | Échéance visible dans Now absente ou inexpliquée dans Journey ; identifier nature et propriétaire. | O/V P1 |
| CONV-R01 | Reprendre CONV-B : commencer une conversation depuis Web desktop/responsive, choisir destinataire réel, créer/réutiliser fil direct, respecter droits. Mobile à requalifier. | O/P P1 |
| CONV-R02 | Reprendre CONV-C : panneau flottant et page dédiée en doublon ; accès ailleurs sans recouvrir la page. | O/P P1 |
| CONV-R03 | Recherche de conversation existante distincte de recherche de personne pour nouveau fil ; résultat vide beta_alain précédemment observé. | O/V P1 |
| CONV-R04 | Maya Ilunga répété dans header et auteur technique mobile_mature_owner dans les points ; identité humaine et contexte corrects. | O/P P1 |
| CONV-R05 | Navigation depuis Now au point exact, pas seulement au fil ; densité des points, cohérence des actions et retour position. | O/V P1 |

Pas de création d'un moteur de conversation indépendant. Revoir toutes les anomalies du premier registre, y compris celles qui ne sont pas réapparues dans les captures du jour.

## 6. Jour J, Ma file, Mes étapes, Ma préparation et Makolo Live

Ces surfaces étaient exclues de la première collecte faute de recette ; elles sont maintenant incluses. Les captures établissent que l'accès Now → Jour J → profondeurs et Live fonctionne au moins pour une occurrence de recette. Elles révèlent un rendu proche d'un inspecteur de projection, non une interface finale.

| ID | Constat / attendu | État |
|---|---|---|
| JJ-R01 | Mes étapes affiche operations.checkpoint, key, position, obligatoire true, completed false, next true, blocked reason vide. Présenter étapes et prochaine action en langage humain. | O P0 |
| JJ-R02 | Ma file affiche UUID, queue id, called, sequence, beneficiary type et dates ISO ; présenter file Orientation, appel, action réelle, quitter si autorisé. | O P0 |
| JJ-R03 | Ma préparation affiche readiness ready, reason, source, UUID de checkpoints/queue, satisfied/not_applicable. Présenter conditions utiles, pas structures internes. | O P0 |
| JJ-R04 | Reconcevoir Jour J selon l'accomplissement réel, accès, orientation et action actuelle ; densité, cartes, hiérarchie, profondeur. | O/E P1 |
| JJ-R05 | Dates avec microsecondes, UTC brut et Africa/Lubumbashi technique ; format humain dans fuseau pertinent sans confondre prévu et observé. | O P1 |
| JJ-R06 | « Mon accomplissement » répété, sections et boutons systématiques, retour/refresh à simplifier ; « Votre tour » action prioritaire. | O P1 |
| LIVE-R01 | Reconcevoir Live pour comprendre ce qui se passe réellement, pas une liste de propriétés. | O/E P1 |
| LIVE-R02 | status called, source operations.queue, horodatage ISO et « Profondeurs autorisées » visibles ; traduire sens humain, minimiser exposition interne. | O P0 |
| LIVE-R03 | « Couverture partielle », « L'heure de lecture ne prouve pas… », « Aucun fil Live n'est simulé », destination inconnue répétée : supprimer discours technique ; montrer incertitude seulement si utile à décision/sécurité. | O P1 |
| LIVE-R04 | Jour J = mon accomplissement ; Live = réalité opérationnelle observée. Mutualiser faits/gestes sans faire deux copies ni inventer un événement, une position, une progression ou un suivi. | E/V P1 |

Ne pas confondre JourneyStep et checkpoint, Waitlist et Live Queue, condition Readiness satisfaite et étape accomplie. Jour J dépend d'une Occurrence admissible ; Live reste opt-in selon réalité Operations. Une activité peut ne pas avoir Live. Préserver serveur autoritatif et droits ; pas de faux statut. Les captures ne démontrent ni fuite de données inter-acteurs ni mutation réussie.

## 7. Exigences transversales confirmées par Gilbert

| ID | Exigence | Priorité |
|---|---|---|
| TR-R01 | Header dynamique : en descendant libérer de l'espace lorsque pertinent, en remontant réapparition rapide sans revenir au premier élément. | P1 |
| TR-R02 | Recherche et filtres accessibles pendant navigation dans un long corpus ; champ stable pendant saisie, retour à position conservée. | P1 |
| TR-R03 | Mutualiser header/navigation/recherche dans composants existants, contextualiser selon surface et commandes critiques. Pas de duplication écran par écran. | P1 |
| TR-R04 | Recherche unifiée : local immédiat, complément serveur ciblé automatique si couverture insuffisante, même si quelques résultats locaux existent. L'utilisateur ne doit pas acquérir manuellement les pages. | P0 |
| TR-R05 | Fusion/déduplication, identités et permissions, pagination des résultats, requêtes devenues obsolètes annulées/ignorées. | P0 |
| TR-R06 | Local-first invisible : bannir « éléments chargés », « sélection peut être incomplète » systématiques et jargon API/cache. Afficher loading discret si pertinent ; aucun faux vide, message seulement si conséquence réelle. | P1 |
| TR-R07 | Recherche économique : temporisation, sélection serveur ciblée, pas de téléchargement exhaustif des 86 situations, réutilisation locale, isolation Profile/Space. | P0 |
| TR-R08 | Rafraîchissement silencieux, pas de bouton systématique ; garder une reprise utile lorsque action ou fraîcheur sensible affectée. | P1 |

**Reproduction TR-R04 :** recherche Lubumbashi et autres termes connus absente avant acquisition des dernières pages, alors que projection complète contient les situations. C'est un écart fonctionnel, pas une préférence cosmétique. Ne pas confondre recherche contextuelle avec Découvrir ou recherche transverse globale : respecter périmètre et filtres de la surface, puis compléter côté propriétaire. Les filtres Jour J/Live ne doivent pas annoncer vide si corpus local incomplet. Le serveur demeure autoritatif, aucun résultat révoqué ne doit être maintenu comme autorisé. Pas de faux calme/aucun résultat sur recherche non concluante. En mode avion, conserver les résultats utiles ; signaler une limitation seulement si elle change le résultat attendu.

Portée : Now Profile/Space, Découvrir, En cours, Moi/Nous, Conversations, Jour J/Live et les surfaces des huit archétypes Space selon pertinence. Recherche locale puis serveur n'est pas une dépendance aux futurs systèmes d'intelligence. La généralisation doit faire l'objet d'un audit des composants existants.

## 8. Médias : preuve de stockage et limites

MEDIA_ROOT local existe ; scan par extensions a trouvé 277 PNG et 5 JPG. Ce scan ne couvre pas les fichiers privés .bin ; ne pas en déduire absence de PDF/audio. 424 PresentationMediaUse, 3 JourneyArtifact, 15 ConversationPointAttachment. Les trois JourneyArtifact existent dans PrivateArtifactStorage : PDF 825 octets, texte 30 octets, PNG 2428 octets. Les 15 attachments existent : 8 voice audio/mp4, 6 images (1 PNG, 5 JPEG), 1 PDF. Une taille de vocal non affichée dans la sortie ; ne pas inventer sa valeur. Les pièces jointes sont liées à des points, certaines à des échanges ; aucune réponse associée dans cet échantillon. Ne pas publier noms de fichiers personnels ni documents privés.

Les six illustrations historiques ont été vues dans Now après défilement ; lecteur de Repère visuel fictif ouvert, aplat de couleur observé. Pas de preuve de décodage PDF/audio/vidéo dans Now ni de qualité du corpus. Les 12 situations Conversations projetées ont 0 binding : vérifier si des attachments sont liés aux points admissibles et autorisés ; les 15 attachments globaux ne constituent pas à eux seuls une anomalie.

| ID | État / suite |
|---|---|
| MEDIA-R01 | Existence des 18 fichiers examinés confirmée ; ne pas changer stockage privé. |
| MEDIA-R02 | Rendu image Now et ouverture du lecteur observés. |
| MEDIA-R03 | Projection des pièces pertinentes Conversations : à auditer propriétaire, point/échange, permission et utilité. |
| MEDIA-R04 | Lecture audio/PDF depuis Now non qualifiée physiquement. |
| MEDIA-R05 | Vidéo non qualifiée ; ne pas contourner restrictions de domaine. |
| MEDIA-R06 | Mutualiser lecteurs, transport, cache et export volontaire selon autorité. |
| MEDIA-R07 | S1–S5 insuffisamment éprouvés et composés. |
| MEDIA-R08 | Corpus démo pauvre visuellement : enrichir qualité et diversité par faits légitimes, pas fichiers décoratifs ni reset. |
| MEDIA-R09 | Révocation, isolation de session, droits et accès aux médias à requalifier. |

## 9. Suite prescrite : audit de conformité des deux registres

Avant de corriger à nouveau, établir une matrice par ID des deux registres :
- Contrat et attendu ; SHA de constat et SHA actuel ; propriétaire métier et couche responsable.
- Fichier/ligne, commit ou PR de correction ; raccordement Django/API/Web/Flutter et accessibilité effective.
- Test existant et preuve de résultat ; distinguer statique, synthétique, CI intégrée et recette physique.
- État : non traité, présent mais non raccordé, correction partielle, corrigé code non retesté, conforme recette, régression, non applicable motivé. Jamais clôture automatique à partir d'un rapport ou d'un test vert.
- Identifier doublons/alias entre registres, ne pas réécrire le premier ni perdre les références PP01–40.

Ordre recommandé : (1) blocages fonctionnels et données techniques exposées, dont nouvelle conversation Web et recherche ; (2) audit acquisition/ordre/permissions/continuation et médias ; (3) conception UX/UI Now, Jour J, Live et profondeurs, composants transversaux ; (4) qualification intégrée Profile/Space et vérification des autres anomalies. Le propriétaire du travail et le périmètre d'écriture doivent être coordonnés avec Dot. Pas de nouvelle intervention applicative autorisée par la présente collecte seule.

## 10. Critères de recette à reprendre

- Profile : 86 situations du diagnostic accessibles sans saut ni doublon ; fin honnête, recherche Lubumbashi/routeur/Concert avant acquisition complète, filtres Jour J et Live, actions contextualisées et réconciliation après résolution.
- Space : couverture réelle et continuation, permissions, huit archétypes selon contrats ; aucune certification collective par cette recette personnelle.
- UI : variations S1–S5 fondées sur faits différents, médias utiles, pas de cartes systématiques, pas de profondeur vide, pas de dumps techniques, thème clair/sombre, grandes polices, accessibilité, responsive et retour de navigation.
- Jour J/Live : appel, attente, étapes, préparation, accès, révocation, orientation, changement observé, absent/non applicable, mode avion et reprise ; aucune fiction de temps réel.
- Transversal : headers dynamiques, recherche local+serveur, filtres, scroll, clavier, retour, changement d'acteur, annulation/reprise de requête.
- Performance : comparer première projection, continuations, requêtes SQL, HTTP, payload, sync, rendu et médias SQLite/PostgreSQL ; conserver gains du lot acquisition, pas de chargement exhaustif ni N+1.
- Conversations : nouveau fil Web/mobile, sélection exacte, réutilisation, permissions, panneau flottant, navigation ciblée et médias.
- Premier registre : contrôle exhaustif des anomalies non retestées avant déclaration de clôture.

**Limites de cette publication :** consolidation des échanges accessibles, aucune relecture exhaustive des sources applicatives à leur HEAD actuel, aucun nouveau test, aucune modification de code, base, migration, workflow, main ou déploiement. Les décisions d'implémentation restent à prendre après l'audit demandé. Les systèmes auxiliaires et l'intelligence avancée restent hors priorité immédiate. La recette Space générale et ses deux documents restent un chantier distinct.
