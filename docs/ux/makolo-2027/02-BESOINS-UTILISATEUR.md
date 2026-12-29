# Lot 02 — Inventaire des besoins utilisateur Makolo 2027

Référence : [PR #522](https://github.com/TraditionLearningCommunity/makolo/pull/522), [HEAD c150120d4f91f98c2f1fde636338512ef2d52aa5](https://github.com/TraditionLearningCommunity/makolo/commit/c150120d4f91f98c2f1fde636338512ef2d52aa5). Companion : [01-SOURCES-ET-CONTRATS.md](01-SOURCES-ET-CONTRATS.md) : les Snnn sont des entrées de cet index, avec liens immuables. Les besoins sont organisés par finalité humaine et pas par modèle Django. Ils sont des unités d'instruction, pas une assertion d'écrans distincts. Le besoin peut être couvert par plusieurs propriétaires et clients. Les routes et objets exacts sont à réconcilier avec code courant dans un autre lot documentaire.

## Convention de statut et limites
- **P** prévu dans le mandat / doctrine ; **S** spécifié par contrat ; **C** composition/UX conçue (pas automatiquement dans les deux clients) ; ces trois états sont cumulatifs lorsque justifiés. **I(r)** implémentation rapportée par les sources historiques et de réalisation, pas vérifiée dans le code du HEAD par ce lot ; **V(r)** vérification d'exécution rapportée, avec portée et SHA du rapport, jamais preuve de toute la ligne ; **?** non établi par les textes consultés ; **INC** lacune explicitement constatée, **PROP** proposition de couverture à cartographier (pas une fonctionnalité à inventer). **REPORT** mécanismes IA délibérément reportés. 
- Le statut de chaque ligne combine état de conception et preuves d'exécution. Une ligne I/V n'est pas « terminé » : préciser scénario, environnement et limites. Les références R/Q renvoient aux S010–S018 (historique et réalisation), et Pnn à un palier. Le dossier [rapports et preuves](https://github.com/TraditionLearningCommunity/makolo/tree/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/implementation/functional-completion-2026-12-28) permet de retrouver les fichiers détaillés. Les statuts V(r) sont bornés aux scénarios rapportés ; ni test ni observation nouvelle n'a été exécuté dans ce mandat.
- P/S/C ne démontrent aucune présence runtime ; l’absence de preuve I/V signifie inconnu, pas absence. Les lignes couvrent les familles des sources examinées et du mandat, **pas** une preuve exhaustive de chaque micro-action de toutes les verticales. Les gestes détaillés absents des contrats ouverts sont à identifier dans le mapping des autres lots. Les huit archétypes sont des grammaires d’une seule application, aucun écran N2/N3 uniformisé.

## P — Profil, accès au produit et sécurité personnelle

| ID | Besoin humain / conséquence observable | Source / propriétaire | État documentaire et reste |
|---|---|---|---|
| PER-001 | Entrer dans Makolo, comprendre sa promesse et ses portes sans devoir choisir participant/organisateur comme identité permanente. | S001/002/004/051 ; Accounts/Profile/shell | P/S/C ; I(r) auth et shell, V(r) ACC ciblé ; vérifier acquisition initiale, a11y et mobile. |
| PER-002 | S’inscrire, se connecter, retrouver identité Makolo, utiliser fournisseurs externes disponibles sans les rendre obligatoires. | S006 §§ Authentification, bootstrap ; Accounts | P/S ; I(r) JWT et parcours auth, V(r) ACC limité ; OTP/OAuth/provider/config réelle ?. |
| PER-003 | Récupérer accès, changer mot de passe, se déconnecter et empêcher session précédente d'agir. | S006 cycle mot de passe ; S010 ACC | P/S ; I/V(r) Passport recovery, login+next et isolation. Mails réels et appareil ?. |
| PER-004 | Gérer son Profile, ses coordonnées, sa photo, ses préférences et consentements ; rester la même personne dans plusieurs contextes. | S004/024/037 ; S086 | P/S/C ; I/V(r) handoff confidentialité P35, Profile distinct d'Account. Toutes mutations ?. |
| PER-005 | Comprendre ce qui est visible, rechercher sans exposer sa présence, gérer visibilité et searchability indépendamment. | S037 §§ 6–7, S041 ; Profile/Sharing | P/S/C ; I/V(r) ciblé R07/ACC et permissions ; appareil et matrices publiques/privées ?. |
| PER-006 | Changer de Profile ou d'Espace sans récupérer cache, documents, intentions d'un autre acteur. | S007/008/025/056 ; Auth/Projection/Sync | P/S ; I/V(r) P11–12 Profile exact et séparation origine ; legacy upgrade/appareil ?. |
| PER-007 | Choisir mes responsabilités réelles en Space, comprendre le mandat et le refus, sans confondre appartenance et autorité. | S001/004/023/025 ; Authorization/Organizations | P/S/C ; I/V(r) COL-01 rôles cumulés/principal déterministe ; cumul/révocation complet à qualifier. |
| PER-008 | Administrer confidentialité et appareils, consentir aux communications/médias avec refus respecté. | S086/065/007 ; Notifications/Profile | P/S/C ; I/V(r) P35 et push permission synthétique, FCM et geste natif ?. |
| PER-009 | Préparer une consolidation de comptes, consentir indépendamment, arrêter avant mutation et comprendre conflits. | S054/012 ; Accounts | P/S/C/I/V(r) 9/9 SQLite sur e5149c9, préflight et plan non mutant. |
| PER-010 | Fusionner réellement des identités sans perdre historique, violer consentement, transférer droits/solde ni modifier références historiques. | S054/012 ; Accounts et chaque owner | P/S ; INC exécuteur/plan final et six arbitrages, cinq bloqueurs ; interdit de l'inventer. |

## N — Maintenant, Découvrir, En cours et Moi (connaître, choisir et poursuivre)

| ID | Besoin humain / conséquence observable | Source / propriétaire | État documentaire et reste |
|---|---|---|---|
| NOW-001 | Savoir ce qui compte maintenant, sans flux d'attention artificiel; compréhension state, pourquoi maintenant, conséquence et réponse. | S021 I §§9–18, S031 ; Now projection | P/S/C ; I(r) Now et media P10, V(r) ciblé ; scénarios de toutes situations ?. |
| NOW-002 | Distinguer attention immédiate, proche, arrière-plan surveillé et état calme sans compteur artificiel. | S021 I §§28–38 ; Now | P/S/C ; I(r) racine ; V(r) situation par situation non établie. |
| NOW-003 | Agir sur le vrai prochain mouvement selon son tour, délai et droit ; revenir à la situation initiale après résultat. | S021 I §§7–8,16–18 ; owner de l'action | P/S/C ; I/V(r) waitlist/Mark et cas propriétaires R09/R11 ; chaque owner ?. |
| NOW-004 | Consulter occurrences imminentes, accès, pièces et préparations pertinentes sans duplication d'En cours. | S021 I et S027 ; Occurrence/Readiness | P/S/C ; I/V(r) Jour J/Prep ciblé ; rappels/appareil ?. |
| DIS-001 | Découvrir ce que je pourrais vivre, faire ou obtenir, avec possibilités réelles et provenance, pas un feed. | S021 III §§7–20, S066 ; Discovery | P/S/C ; I/V(r) Q04 142/142 sur lot ciblé ; catégories exhaustives ?. |
| DIS-002 | Rechercher par texte, catégorie, localisation, date et conditions; pagination discrète, filtres et tri explicites. | S021 III §§38–40/S026 ; Discovery/Opportunity | P/S/C ; I/V(r) Q04 ; filtres combinés et mobile réel ?. |
| DIS-003 | Explorer carte et liste autour de soi sur demande, même exploration conservée; afficher rayon, région, positions autorisées. | S021 III §§41–43, S083/S078/S087 ; Geography | P/S/C ; I/V(r) P36/P39 : 4 résultats MapLibre, desktop grille ; GPS appareil réel ?. |
| DIS-004 | Ouvrir une possibilité, lire faits, porteur, date, lieu, prix, disponibilité, provenance et fraîcheur, sans promesse inventée. | S021 III §§28–32,46–47; S066 | P/S/C ; I/V(r) Q04 ; projections métier de chaque catégorie ?. |
| DIS-005 | Comprendre ce qui est favorable, limitant ou inconnu, exigences, prérequis, éléments déjà satisfaits et limites. | S021 III §§28–32; S060/070 | P/S/C ; I/V(r) Q04 service/obtention/funding/event ; pas de score IA. |
| DIS-006 | Comparer des variantes/comparables réels sans déduire équivalence du titre, regrouper plusieurs sources sans doubles. | S021 III §§11–12,33–37,44–45 ; Discovery | P/S/C ; I/V ? comparateur précis à corroborer. |
| DIS-007 | Sauvegarder une possibilité, la retrouver et la partager seulement si autorisée; distinguer bookmark, veille et engagement. | S021 III §§48–50 ; Sharing/Discovery | P/S/C ; I/V(r) Q04 R07 R11, P14 contrôle Group ; veille complète ?. |
| DIS-008 | Passer à préparation, demande, inscription, obtention, service, achat ou financement pertinent, sans action automatique illégitime. | S021 III §§51–58, S066 ; owners | P/S/C ; I/V(r) Q04 service/Obtention/Funding/Event, listes d'attente ; catégories et résultats réels ?. |
| DIS-009 | Reprendre une opportunité déjà engagée vers la vraie démarche, savoir qu'un accès est refusé, indisponible ou expiré. | S021 III §§55–65 ; Journey/Access | P/S/C ; I/V(r) Q04 ciblé, P14 Group révoqué ; validation application/appareil. |
| DIS-010 | Consulter sources externes identifiées comme non vérifiées, puis vérifier directement source avant engagement. | S066 ; S079 C5 | P/S ; I/V(r) fournisseur historique rendu Web testé; intégrations intelligentes REPORT, ne pas faire dépendance fondamentale. |
| DIS-011 | Recevoir suggestion/rapprochement intelligent, pertinence avancée, lever obstacles par interprétation scientifique. | S021 III §5 et portée phase | REPORT ; ne constitue pas reliquat de phase fonctionnelle. |
| ONG-001 | Voir engagements en cours avec ce qui est réglé, à faire de mon côté, attendu ailleurs, suivi par Makolo, prochaine étape. | S021 II §§13–25 ; Journey/Continuity | P/S/C ; I/V(r) Q08 Web/P10 et états N1 ; autres continuités ?. |
| ONG-002 | Distinguer une étape bloquée d'une démarche bloquée, attente normale, risque ou inconnue ; pas faux pourcentage. | S021 II §§23–25; S010 | P/S/C ; I/V(r) 15/15 PG En cours, libellés corrigés ; dépendances multiples à qualifier. |
| ONG-003 | Explorer calendrier des faits humains pertinents plutôt que timestamps techniques ; dates et fuseaux corrects. | S021 II §§40–43; S050 | P/S/C ; I/V(r) P13 calendrier/route owner corrigé ; toutes combinaisons ?. |
| ONG-004 | Revenir à la même continuité après action, sauvegarder/partager sans exposer contenu privé. | S021 II §§51–58 ; S010 | P/S/C ; I/V(r) P10 Web Chromium 390/768/1440, résultat owner et UI ; partage OS réel ?. |
| ONG-005 | Retrouver démarches, relations et historiques achevés, ne pas confondre fin d'une étape et fin métier. | S021 II §§27–33/66; S035 | P/S/C ; I(r) projection historique ; V(r) Sync/History P12 ; couverture de toutes fins ?. |
| ME-001 | Lire mon identité et mon capital personnel sans confondre compte, profil public, CV ou score de complétude. | S024/S037 N1 & passeport ; Profile/Passport | P/S/C ; I/V(r) passeport/recovery Q08 ciblé, P39 clavier/cible ; état exact HEAD ?. |
| ME-002 | Mettre à jour passeport, faits d'identité et considérations pertinentes, gérer versions/projections publiques. | S037 ; Passport/Profile/Sharing | P/S/C ; I/V(r) R07 et passeport ; détails d’édition/version tous cas ?. |
| ME-003 | Voir mes collectifs, appuis, ressources personnelles, preuves, accès et mes démarches, ouvrir leurs propriétaires. | S024 §§6–11/S037; Profile/Resources/Trust/Access | P/S/C ; I(r) hubs personnels; V(r) P10/P12 ciblé; chaque profondeur ?. |
| ME-004 | Voir ressources/documents disponibles, organiser, télécharger, joindre ou réutiliser sans déduire qu'ils satisfont une exigence. | S060/S001/S005, S037 | P/S/C ; I/V(r) R07/P10 versions exactes et confidentialité ; appareils native transfert ?. |
| ME-005 | Retrouver mes accès et droits, distinguer droits actifs, credential et historique d'utilisation. | S063/S024 ; Access | P/S/C ; I/V(r) Q06 et accès synthétiques ; appareil QR et expiration réelle ?. |
| ME-006 | Comprendre mon réseau de relations et les Collectifs, sans dédupliquer personnes par nom ou confondre équipe et groupe. | S004/S024/S039 ; Profile/Teams/Groups | P/S/C ; I(r) relation projection ; V(r) permissions ciblées ; couverture gestes ?. |
| ME-007 | Retrouver l'historique significatif par temps, objet/contextes et revenir au propriétaire autorisé. | S035/S008 ; History | P/S/C ; I/V(r) P12 History/Sync GET lié au Profile, 65/65 Flutter lot recouvrant ; recherche/appareil ?. |

## J — Démarches, projet, dossier et préparation

| ID | Besoin humain / conséquence observable | Source / propriétaire | État documentaire et reste |
|---|---|---|---|
| JOU-001 | Depuis Moi, accéder à « Mes démarches » (explorateur unifié), Cartes/Liste/Explorateur; regroupements facultatifs. | S052 §§1–4 ; Journey/Dossier/Project | P/S/C ; I(r) projection et routes ; V(r) Dossier et En cours ciblé, tous modes ?. |
| JOU-002 | Créer projet, dossier ou démarche selon besoin, sans rattachement obligatoire ni hiérarchie artificielle. | S052 §§1,5 ; Project/Dossier/Journey | P/S/C ; I/V(r) Q08 Dossier/Project ciblé ; cas à vide et autorité ?. |
| JOU-003 | Créer ou consulter Projet : identité, horizon, vue synthèse, dossiers et démarches liés, décisions propres. | S052 §6 ; Project | P/S/C ; I(r) owner réel ; V(r) preuves Q08 intégrées ciblées ; trois vues/affects ?. |
| JOU-004 | Créer ou consulter Dossier : espace d’accomplissement, quatre vues, continuité autonome même sans Journey. | S052 §7 ; Dossier | P/S/C ; I(r) ; V(r) P14 dépendances visibles et performances, tous modules ?. |
| JOU-005 | Organiser liens Projet↔Dossier↔Journey sans perdre objets, historique ni transférer autorité; modifier et retirer lien autorisé. | S052 §1/12, S004 ; relation owners | P/S/C ; I(r) ; V(r) tests dossier/project ciblés, mutations exhaustives ?. |
| JOU-006 | Lire Journey N3 : situation actuelle dominante, couverture, temporalité Jour −N/J/+N, préparation et engagements exacts. | S050 §§2–10 ; Journey/Readiness | P/S/C ; I(r) N3 ; V(r) widget ciblé, P45 CI interrompue, tous cas ?. |
| JOU-007 | Consulter parcours réel (JourneySteps), historique daté et repères non redondants, pas d'étapes inventées ou checklist générique. | S050 §§9–13 ; Journey | P/S/C ; I(r) projections ; V ? cinq compositions de référence intégrales. |
| JOU-008 | Faire une demande pour soi ou bénéficiaire autorisé, distinguer demande, démarche, démarrage et décision propriétaire. | S063 ; JourneyRequest | P/S/C ; I/V(r) Q04, Mark Space bénéficiaire Q03, P44 mention fiche collective présente ; appareil ?. |
| JOU-009 | Identifier ce qui manque à ma préparation, état Readiness dérivé, dates et dépendances sans faux succès. | S070/S050 §7 ; Readiness | P/S/C ; I/V(r) Q04 ciblé, P42 readiness technique PASS selon P45 ; autres owners ?. |
| JOU-010 | Lire requirement, connaître condition, obligation, validité, et créer/soumettre pièce ou déclaration requise avec statut exact. | S060/S070/S074 ; Requirements | P/S/C ; I/V(r) Q04 142/142 ; policy externe appareil ?. |
| JOU-011 | Réutiliser document exact et sa version; faire évaluer satisfaction d'exigence, corrections, refus et historique. | S001/S060 ; Requirement/Resource/Trust | P/S/C ; I/V(r) R07 versions/reuse, Q04; approbation/expiration et droits de tiers ?. |
| JOU-012 | Remplir questionnaire propriétaire et reprendre brouillon local, soumettre avec version, réponse et erreur réelle. | S060/S005/S050 ; Form/FormRequest/FormResponse | P/S/C ; I/V(r) Q08 Mark ACK Forms et P45 continuation Form PASS P42 ; reprise appareil ?. |
| JOU-013 | Accéder à instructions, ressources contextuelles et documents; éviter obligation de créer ou lire fichier hors droit. | S060/S050 §8 ; Resources | P/S/C ; I/V(r) Q04 et Q05 C6, lecteur P42 amélioré ; native fichier ?. |
| JOU-014 | Obtenir preuve, trust credential ou attestation délivrée par owner, distinguer document reçu, preuve et signal de réputation. | S075/004/001 ; Trust/Proof | P/S ; I(r) domains et projections ; V(r) Q08 trust ciblé, issuance/collision ?. |
| JOU-015 | Reprendre opération asynchrone, distinguer brouillon, intention en attente et décision serveur, corriger ou annuler au bon owner. | S050 §§16–17/S005/S008 ; Sync/owner | P/S/C ; I/V(r) Q06/Sync ; reprise Android, concurrence de chaque action ?. |
| JOU-016 | Démarches de services, obtention, transport, événement, financement ou autre verticales sans obliger une Journey pour tout. | S004/S063/S061/S066 ; owners | P/S ; I/V(r) Q04 lot ciblé, Funding non-Journey ; tous cas spécialisés ?. |

## MK — Entrer dans le réseau d'action par Makolo Mark

| ID | Besoin humain / conséquence observable | Source / propriétaire | État documentaire et reste |
|---|---|---|---|
| MK-001 | Exprimer une intention partout où elle a un sens, par même Mark contextualisé personnel ou Space, pas chatbot ni surface de boîte de réception. | S022 §§1–9, S036/S053 ; Mark orchestration | P/S/C ; I/V(r) Q03 chaîne déterministe et aucune « Mes réceptions » ; toutes entrées/handoffs ?. |
| MK-002 | Saisir texte, lien, fichier, photo, document ou voix et conserver l'original, recevoir durablement un contenu partagé par OS. | S022 §13/S036/S053 ; Sharing/Mark | P/S/C ; I/V(r) R01/R02 réception atomique ; partage OS/caméra/micro ?. |
| MK-003 | Identifier type, métadonnées, clés/liens et références déterministes, comprendre résultat réellement obtenu sans LLM obligatoire. | S022 §§35,46–50/S066 ; deterministic inspection | P/S/C ; I/V(r) Q03 et P27 ; contenu non interprétable conservé ; aucune invention. |
| MK-004 | Préciser intention et propriétaire quand ambigu, répondre aux questions utiles, confirmer action permise. | S022 §§23–39/S036 ; framing owner-driven | P/S/C ; I/V(r) correction R01 500 et confirmation idempotente ; variantes ?. |
| MK-005 | Préparer un brouillon, créer tôt au propriétaire, reprendre et modifier sans perdre contenu ni générer un wizard rigide. | S022 §§18–20/S053 reprise 11/12 ; draft owners | P/S/C ; I/V(r) P32 discussions draft race distinct, Mark reprise ciblée ; appareils et restart ?. |
| MK-006 | Rattacher document à Moi/Space/Dossier/Journey autorisé, choisir bénéficiaire réellement permis, consulter le résultat lié. | S022/S036; Resource/Journey/Space Assets | P/S/C ; I/V(r) Q03 owner references/files/Space bénéficiaire, P44 mention fiche Web raccordée ; autres destinations ?. |
| MK-007 | Consommer, produire, créer, partager, circuler ou ouvrir bonne recherche/profondeur, selon acteur et owner. | S022 §§6–11,18–40,51 ; Mark/owners | P/S/C ; I(r) ; V(r) chaînes déterministes ciblées, catalogue complet ?. |
| MK-008 | Interpréter sémantiquement, vision et transcription intelligentes avancées, rapprochement et prédiction. | S022 §§46–50, périmètre phase | REPORT ; réception, récupération et manipulation ordinaires restent autorisées. |

## SPC — Espace collectif : identité, autorité, personnes, ressources et pilotage

| ID | Besoin humain / conséquence observable | Source / propriétaire | État documentaire et reste |
|---|---|---|---|
| SPC-001 | Créer/accéder un Space actif, considérer statut, identité, mandat d'owner, vérification, sans assimiler Space à compte humain. | S073 §§1–8/S004 ; Organizations/Trust | P/S/C ; I(r) ; V(r) Q05–06 scopes ; onboarding et lifecycle complet ?. |
| SPC-002 | Choisir Space, responsabilités, perspective métier indépendamment, garder navigation sûre et retour exact. | S025/S029/S023 ; Authorization/Projector | P/S/C ; I/V(r) R08 et P15/P22 owners, toutes combinaisons ?. |
| SPC-003 | Consulter Maintenant Space : événements et actes réellement prioritaires à l'organisation, sous mon mandat. | S025 ; Now/owner | P/S/C ; I(r) projections ; V(r) Now/MT ciblé ; tous cas ?. |
| SPC-004 | Explorer possibilités pour Space (ressources, opportunités, partners, funding) sans agrégation des affaires personnelles. | S025/S021 III ; Discovery | P/S/C ; I/V(r) Q04 et scope R10 ; toutes verticales mixtes ?. |
| SPC-005 | Comprendre Nous : identité collective, passeport, relation du viewer, ressources et points d'accès, pas console admin. | S024/S038/S030 §§2–6 ; Organizations | P/S/C ; I/V(r) P35 Nous, P04 local ; cohérence N1/N3 et patrimoine complet ?. |
| SPC-006 | Modifier identité, présentation et éléments collectifs publics selon mandat, conserver historique. | S038/S030 ; Space/Presentation | P/S/C ; I(r) ; V ? tous gestes et autorisations. |
| SPC-007 | Constituer équipe et responsabilités, attribuer mandat, retirer/revocation, responsabilité d'Activity limitée et rôle Space réel. | S004/S073/S025 ; Team/Mandate/Auth | P/S/C ; I/V(r) COL-01 P15/P22, Q07 transfert séparé ; cascades app ?. |
| SPC-008 | Organiser groupes et cohortes, eligibility et liens, sans conférer permissions implicites. | S004/S073/S039 ; Groups | P/S/C ; I/V(r) P14 Group et partage, R10; gestion complète ?. |
| SPC-009 | Retrouver personnes et liens : participants, clients, membres, partenaires, audiences, mandataires; plusieurs liens d’une même personne, pas UniversalPerson. | S039 ; owner relation et CRM | P/S/C ; I/V(r) R04 WS4 et R05 CRM ; tous liens/profondeurs ?. |
| SPC-010 | Consulter Nos ressources, versions Documents et confidentialité; gérer réutilisation et provenance, pas fusion des propriétaires. | S030 §3/S060 ; Space Assets/Resource | P/S/C ; I/V(r) R07, P10 docs versions ; partage et appareil réel ?. |
| SPC-011 | Piloter avec recul : tendances, écarts, résultats, ajustements autorisés; zéro ≠ inconnu, aucun score global. | S040/S062 ; Analytics/Pilot projection | P/S/C ; I/V(r) R05 non-Event et finance ciblés ; gestes de décision et métriques complètes ?. |
| SPC-012 | Approfondir un indicateur sous autorité vers ses faits; ne pas transformer Piloter en dashboard de popularité ou audit universel. | S040 ; Analytics owners | P/S/C ; I(r) ; V(r) projection partielle ; exactitude multi-domaines ?. |
| SPC-013 | Entrer Métier contextuel : portefeuille réel, continuité et profondeurs N1/N2/N3 0..n ; retour section/recherche/scroll/acteur. | S023/S029 ; projections et owners | P/S/C ; I(r) N1 huit grammaires + lots MT1–MT8 ; V(r) ciblé, pas couverture intégrale. |
| SPC-014 | Créer une activité/production/offre/etc selon contexte et pouvoirs, sans bouton universel ni faux succès. | S023/S029 ; Activity + verticales | P/S/C ; I/V(r) R08 Commerce brouillon/mandat ; autres archétypes création/profondeurs ?. |
| SPC-015 | Accéder aux paramètres collectifs, déléguer responsabilités réelles et retirer accès sans divulgation, gérer connexions selon scope. | S025/030/039 ; Owners/Auth | P/S/C ; I/V(r) Q06 interop, P35 paramètres, R10 ; AppLinks et intégrations réel ?. |

## MET — Huit grammaires métiers distinctes (même application)

| ID | Besoin utilisateur | Contrat / propriétaire | État et limite |
|---|---|---|---|
| GEN-001 | Activités : portefeuille et continuité, à préparer, à venir, en cours, demandes, lieux; comprendre une activité et ses occurrences. | S042 §§10–26, S029 ; Activity/Occurrence | P/S/C ; I(r) N1, V(r) MT1–MT8 CI palier 09 ; détail des sections ?. |
| GEN-002 | Agir sur demande, préparation, ressources et accomplissement/Jour J réel depuis Activity/Occurrence selon droits. | S042 §§26–49 ; Journey/Requirement/Live | P/S/C ; I/V(r) owners ciblés Q04/Q06 ; parcours complets par métier ?. |
| COM-001 | Initiatives : gérer initiative durable et action ponctuelle, en train de mener, à préparer ou à coordonner; voir lieux, dates, concernés. | S045 §§13–26 ; Activity/Occurrence | P/S/C ; I(r) N1, V(r) MT ensemble ; gestes à vérifier. |
| COM-002 | Coordonner groupes, personnes, partenaires, publics, financement effectivement lié sans mélanger possibilités Découvrir et action réelle. | S045 §§27–33 ; Groups/Partners/Funding | P/S/C ; I/V(r) Q05 partners & Q04 funding ciblés, scénario collectif complet ?. |
| EDU-001 | Programmes : voir programme durable, prochaine session, cours actuels, inscriptions à traiter, bloquées et achevées. | S048 §§5–24 ; Activity/Occurrence | P/S/C ; I(r) N1, V(r) MT ensemble ; programme sans session et dates ?. |
| EDU-002 | Approfondir programme et session, inscriptions, cohortes, formulaire, conditions, ressources, accès/capacité, Jour J si éligible. | S048 §§35–54 ; Journey/Requirement/Form/Access/Capacity | P/S/C ; I/V(r) selected Q04–06 owners ; session récurrente et tous gestes ?. |
| SRV-001 | Prestations : voir offres de prestation, demandes à traiter, dossiers en traitement/à délivrer, blocages et résultats, pas Journey brut. | S046 §§5–20 ; Services/Activity/Journey | P/S/C ; I/V(r) Q04 service et MT ; toutes sections/scénarios métier ?. |
| SRV-002 | Approfondir dossier, vérifier pièces et assessment, autorité et étapes, paiement si réel, résultat et délivrance. | S046 §§36–54 ; Requirement/Evidence/Payment/Proof | P/S/C ; I/V(r) Q04 readiness/service & P18 Dossier ; confidentialité/appareil/variantes ?. |
| SRV-003 | Définir une prestation et parcours réels, conditions, configuration, démarrer demande native et conserver retour exact. | S046 §§32–35/S066 ; Services | P/S/C ; I/V(r) Q04 native start, Mark bénéficiaire ; configuration complète ?. |
| VEN-001 | Commerce : voir offres disponibles et commandes à traiter/préparer/remettre/réaliser, disponibilité et blocages réels. | S043 §§10–29 ; Commerce/Capacity | P/S/C ; I/V(r) R08 Commerce, gratuit/replay ; toutes constructions/états ?. |
| VEN-002 | Créer offre sous activité/mandat, consulter prix exact et snapshots, gérer lignes, paiement, capacité, remise et résultat. | S043 §§33–48/S057/S068 ; Commerce/Payment | P/S/C ; I/V(r) R08 et OFR-01, PG owner ciblé ; PSP, livraison et remboursement réels ?. |
| VEN-003 | Réserver sans sur-allocation, distinguer paiement et droit, confirmer prise en charge d’acheteur/bénéficiaire autorisé. | S057/S063 ; Capacity/Commerce/Access | P/S ; I/V(r) concurrence checkout et waitlist synthétique ; paiements/bénéficiaires combinés ?. |
| TRA-001 | Transport : comprendre services, routes, lieux, véhicules et départs actuels/prochains, capacité réelle et carte utile. | S049 §§10–31 ; Transport/Capacity/Geography | P/S/C ; I/V(r) P11 41/41 PG attribution/capacité ; véhicule/appareil et carte ?. |
| TRA-002 | Affecter véhicule et départ, distinguer quota vendable/capacité physique, voir voyageurs, contrôle, incidents et Jour J. | S049 §§38–49 ; Transport/Capacity/Operations/Access | P/S/C ; I/V(r) P11 concurrence et deux ordres réservation/affectation ; terrain ?. |
| CRE-001 | Créations : présenter et gérer œuvres en création, préparation et présentations, portefeuille réel non séparé; média contextuel facultatif. | S044 §§5–30 ; Activity/Resource/Presentation | P/S/C ; I(r) N1 grammaire ; V(r) MT ensemble, gestes œuvre/portfolio ?. |
| CRE-002 | Accéder à progression fondée, événement, prestation, offre ou public lié; commerce ne prend pas le dessus, aucun faux prix. | S044 §§31–39 ; Owners/Presentation | P/S/C ; I(r) ; V ? parcours et retours multiples. |
| MED-001 | Productions : gérer production, édition, préparation, réalisation, séries, occurrences, pas fichier/post ni audience présentée comme résultat. | S047 §§20–41 ; Activity/Occurrence/Presentation | P/S/C ; I(r) N1 ; V(r) MT ensemble ; données publication et diffusion ?. |
| MED-002 | Gérer médias publiés, ressources, événement/prestation/offre réels, droits et mise en circulation pertinente. | S047 §§34–46 ; Resource/Publication/Commerce | P/S/C ; I(r) ; V ? publication/diffusion selon autorité et fournisseur réel. |

## ACT — Jour J, accessibilité et opération; collaboration d'action

| ID | Besoin utilisateur | Source / propriétaire | État et limite |
|---|---|---|---|
| DAY-001 | Pendant une occurrence, ouvrir Jour J depuis Maintenant, Métier, démarche ou accès, sans en faire porte primaire autonome. | S019/S027 §§1–4 ; Occurrence/Jour J | P/S/C ; I/V(r) P14 Jour J distinct de Live ; sessions simultanées et appareil ?. |
| DAY-002 | Comprendre horaire local, lieu, mission/participant, responsabilités simultanées et décisions utiles selon rôle. | S019/S020/S027 ; owner projection | P/S/C ; I/V(r) Q06, P29 horaire local ; permutations complètes ?. |
| DAY-003 | Ouvrir Live seulement pour occurrence éligible et réellement activée, accéder opérations et contrôles autorisés, cumuler capacités sans mode préalable. | S027 §§5–11 ; Operations | P/S/C ; I/V(r) R09 ciblé ; usage terrain et activation réelle ?. |
| DAY-004 | Présenter ou contrôler droit Access et credential, gérer refus, expiration, révocation, transfert et utilisation sans double scan. | S063/S072 ; Access/Scanner | P/S/C ; I/V(r) Q06 91/91 précédents SQLite/PG ; QR/caméra Android réel ?. |
| DAY-005 | Scanner via QR ou saisie manuelle, contexte gate et règles, voir résultat fiable et réconciliation après hors-ligne autorisé. | S072/S027/S081 | P/S/C ; I/V(r) scanner UI/CI P41–43 contrastes 7.3998:1 et captures ; périphériques terrain ?. |
| DAY-006 | Gérer file d’attente opérationnelle et liste d'attente acquisition distinctement, accepter/refuser/expirer et retour owner. | S001/S063/S072 ; Waitlist/Operations Queue | P/S ; I/V(r) Q06 WAITLIST-DECISION et file ; appareil/concurrence spécifique ?. |
| DAY-007 | Gérer incidents, accès autorisés, opérations et checkpoints, distinguer JourneyStep, droit et fait observé. | S019/S027/S072 ; Operations | P/S/C ; I(r) ; V(r) ciblé, totalité incidents et rôles ?. |
| TALK-001 | Accéder Discussions relatives à une action ou personne, comprendre audience, source, parent et relation, sans doublon. | S055 ; Conversations/owner | P/S/C ; I/V(r) Q06/P34/P42 ; widgets CI partielle P45, appareil ?. |
| TALK-002 | Envoyer, recevoir, retrouver messages et points de discussion, reprendre brouillon, éviter double soumission et préserver ordre chronologique. | S055 §§5–12 ; Conversations | P/S/C ; I/V(r) P06/P25/P32/P42, PG concurrence 4 cas ; autres races app ?. |
| TALK-003 | Poser question libre, sondage, invitation ou réponse autorisée, utiliser pièces et sources réelles, notification sans transformer en feed. | S055 ; ConversationPoint/Form/Resource | P/S/C ; I(r) ; V(r) P42 long reply/poll PASS, question moderne POST toujours absent au diagnostic P45 : INC qualification/mutation à distinguer. |
| TALK-004 | Retrouver un échange sans réseau, afficher acquis sans faux vide, erreur utile si aucune donnée ou action échoue, révoquer cache interdit. | S055/S085/S007/008 ; Sync | P/S/C ; I/V(r) P34 correction false empty; P45 C1 timers et tests candidat non exécuté, appareil ?. |
| NOT-001 | Recevoir notifications selon événements vrais/métier et scope, consulter et marquer lu sans divulgation. | S065/S059 ; Notifications | P/S/C ; I/V(r) Q06 suivi lecture, P35 ; multi-contextes/appareil ?. |
| NOT-002 | Régler préférences/canaux/rappels et heures, refuser mutation hors connexion avec erreur réel, garder dernier état acquis. | S065/S086 ; Notifications | P/S/C ; I/V(r) P35 PATCH owner, offline et retry; P42 pref snapshot PASS ; push réel ?. |
| SRC-001 | Chercher une réalité connue de tous domaines, pas recommandations; résultats autorisés avant exposure, owner handoff. | S041 §§1–17; Search | P/S/C ; I(r) ; V(r) recherche History P12 et R10 scope ; corpus transverse complet ?. |
| SRC-002 | Récupérer résultats, et naviguer retour sans perte de filtre/section, différencier global et recherche spécialisée. | S041/S026/S029 | P/S/C ; I(r) ; V(r) navigation ciblée P25/P30; exhaustif ?. |

## ECO — Acquérir, vendre, financer, reconnaître et opérer

| ID | Besoin utilisateur | Source / propriétaire | État et limite |
|---|---|---|---|
| ECO-001 | Commander offre réelle au prix correct, montant et conditions autorisés, confirmation gratuite/Pay mode/rejeu sans doublon. | S057/S066/S068 ; Commerce | P/S/C ; I/V(r) OFR-01 concurrence 201/200 même commande, R08 ; modes PSP ?. |
| ECO-002 | Payer, reprendre paiement, recevoir preuve, annuler ou demander remboursement avec historique; pas état de succès fabriqué. | S068/S057 ; Payments/Refund/Finance | P/S ; I/V(r) sandbox et manuels ciblés ; fournisseur réel, remboursement terrain ?. |
| ECO-003 | Financer possibilité/activité, consulter objectif, contributions et progression dérivée, créer obligation et suivre état. | S061 ; Funding/Finance | P/S/C ; I/V(r) Q04 funding jusque pending obligation, 18/18 PG lot ; contribution réelle ?. |
| ECO-004 | Souscrire à plan, comprendre droit/entitlement/requirements, couverture financée, renouvellement, annulation, continuité et historique. | S074/S057/S068 ; Subscriptions/Finance | P/S/C ; I/V(r) Q06/P16 et P42 targeted Subscription Space ; PSP, cycles et éligibilités exhaustives ?. |
| ECO-005 | Gestionnaire configure souscriptions, offres et plans versionnés sans transformer plan en Journey ni permission. | S074 ; Subscriptions/Authorization | P/S ; I(r), V(r) Q05 Finance et subscriptions ciblées; cycle complet ?. |
| ECO-006 | Gérer promotions/coupons, ciblage Activity et audience, validité, plafond et coût calculé au propriétaire, refus et non-fuite. | S058/S069/S076 ; Promotions | P/S/C ; I/V(r) P12 jointure verrou PG, P44 11/11 SQLite audience omission; groupe/multi-scope et paiement réel ?. |
| ECO-007 | Gérer contacts CRM, étiquettes, audiences, relations et segmentation réelle; ne pas inventer Profile ni fusion par email. | S058/S039 ; CRM | P/S/C ; I/V(r) P08 contact/étiquette exacts Web/Flutter ; autres opérations CRM et campagnes ?. |
| ECO-008 | Construire et suivre campagne, remise ou action de croissance par données déterministes et limites réelles, droit scope et attribution. | S058/S062/S059 ; CRM/Analytics/Automation | P/S ; I(r), V(r) Q05 R05/P12 ciblé ; campagnes complètes ?. |
| ECO-009 | Créer et rejoindre programme fidélité, voir niveau/points, conditions, membership, récompenses; paiement et activation séparés. | S064/S068 ; Loyalty/Finance | P/S/C ; I/V(r) P06/07 création et pay membership, 31/31 PG ; appareil et autres gestes ?. |
| ECO-010 | Reconnaissance : recevoir crédits/badges pour faits éligibles, consulter règle et ledger, réclamer récompense sans masquer coût. | S071 ; Recognition | P/S/C ; I/V(r) Q05/R03 ciblé ; toutes règles et bénéficiaires ?. |
| ECO-011 | Offrir crédit à bénéficiaire exact et consentant, obtenir refus/remboursement ledger correct; aucune déduction implicite. | S071 ; Recognition/Sharing | P/S/C ; I/V(r) P09 gift et concurrence/consentement ; bénéficiaire Space et vrai appareil ?. |
| ECO-012 | Créer partenaire/ambassadeur, code affiliation, attribuer visites/commissions et payout autorisés, refuser auto-attribution invalide. | S067 ; Partners | P/S/C ; I/V(r) R04 création et liens WS4 48/48 ; cycle financier/payouts/appareil ?. |
| ECO-013 | Mesurer cohortes/rétention/conversion/LTV/canaux/coût réel sans score inventé, données inconnues explicites et sans exposer PII. | S062/S040 ; Analytics | P/S ; I/V(r) Q05 analytics/pilot ciblés ; couverture complète canaux ?. |
| ECO-014 | Administrer automatisations métier déterministes selon événements, délai, règles anti-rejeu et autorité; comprendre résultat sans LLM. | S059 ; DomainEvents/Automation | P/S ; I/V(r) Q05 et notifications ciblées ; gestes de configuration et scheduler ?. |
| ECO-015 | Opérer obligations financières, allocation, règlement, couverture et preuves propriétaires, préserver séparation entre contrats et comptes. | S057/S068/S074 ; Finance/Funding/Payment | P/S ; I/V(r) P12 PG Finance F2/F3, Q05 paliers ; finance réelle/opérateur ?. |

## PLT — Administration légitime du produit et continuité transversale

| ID | Besoin utilisateur | Source / propriétaire | État et limite |
|---|---|---|---|
| PLT-001 | Opérateur Platform accède aux capacités utiles avec autorité dédiée, sans élargir mandates Space ni dépendre de is_staff. | S032/S034 ; Platform | P/S/C ; I/V(r) Q06 R06/R10 26/26, pas de surface Flutter à créer artificiellement. |
| PLT-002 | Examiner lifecycle organisation, modération, incidents, worker health, audit et trust review selon droits opérateur. | S032/S034 §§4–12 ; Platform/owners | P/S/C ; I(r) modules démontrés historiquement ; V(r) contrôle scope ciblé, tous actes opérateur ?. |
| PLT-003 | Gérer curation opportunité, souscriptions, politiques, achievements, rewards, accès technique Django Admin frontière explicite. | S034 §§12–17 ; Platform/owners | P/S/C ; I(r) ; V ? chaque opération métier et changement de politique. |
| UX-001 | Lire immédiatement données locales déjà acquises et rafraîchir silencieusement; différencier vide certain, échec et couverture partielle. | S026/S007/S008/S085 | P/S/C ; I/V(r) Q06 P34 ; Android offline initial/reprise ?. |
| UX-002 | Actualiser et naviguer sans rechargement ou rupture inutile, token/cursor opaque, pas pagination artificielle ou faux end. | S026/S021/S056 | P/S/C ; I(r) collection slices ; V(r) contrôles ciblés, tous clients/racines ?. |
| UX-003 | Composer surfaces à faits et médias contextualisés, une seule occurrence du même fait, densité responsive et composants cohérents. | S029/S021/S050 | P/S/C ; I/V(r) P10/P30/P36/P43 390/768/1440 et snapshots, Flutter/device ?. |
| UX-004 | Aucune donnée privée visible en N1 ou partage; revalider permission et scope à l’ouverture/exécution, effacer projection révoquée. | S001/S056/S025/S008 | P/S/C ; I/V(r) P14 Group, P12 cache Profile, P35 403/404 et P44 audience ; scénarios combinés ?. |
| UX-005 | Enregistrer brouillons, fichiers et intentions différées autorisées, afficher en attente plutôt que succès, reprendre après arrêt ou réseau. | S005/S007/S008 ; local/outbox | P/S/C ; I/V(r) Q06 Sync et P11 origine, 65/65 Flutter P12 ; appareil legacy/outbox ?. |
| UX-006 | Afficher contrôles lisibles, accessibles, clavier et cibles tactiles, couleur contrastée sans modifier faits ni owners. | S029/S050/S081/S087 | P/S/C ; I/V(r) P39 taille 44 px et P41/43 contraste 6 cas ; QA visuelle intégrale ?. |
| UX-007 | Utiliser médias, caméra, micro, notifications, partage, contacts et liens profonds seulement autorisés, retours et refus utiles. | S005/S006/S008/S036 ; native integrations | P/S/C ; I(r) ; INC validation appareil Android/iOS, AppLinks, FCM/provider. |
| UX-008 | Maintenir la même qualité du produit sur Web et Flutter sans dupliquer propriétaire ou imposer parité pixel. | S029/S056/S007 ; Presentation | P/S/C ; I/V(r) ciblées, INC recette intégrale Android et CI exacte ; pas de conclusion release. |

## Recoupement synthétique des historiques
Q01/R14 : socle, UX-001–008 et PER. Q02/OFR-01/COL-01 : PER-007, ECO-001/003, MK-004; invariant autorité. Q03/R01–02 : MK-001–008 + JOU/ME ressources. Q04/R11 : DIS-001–011 + JOU-008–016. Q05/R03–08/R12 : SPC/MET/ECO/PLT ; archétypes et services spécialisés ne doivent pas être artificiellement uniformisés. Q06/R09–10 : DAY/TALK/NOT/SRC/UX, P34–45. Q07/R13 : PER-009 préparations qualifiées, PER-010 exécution bloquée. Q08/R14 : preuves transversales et limites CI/appareil. Ne pas transformer Q01/Q08 en fonctionnalité utilisateur supplémentaire ni en preuve universelle.

## Points d'arbitrage et lecture du portefeuille de besoins
1. Q07 reste incomplet explicitement, pas défaut d'écran ordinaire. 
2. Les scénarios réels externes, FCM, OAuth, PSP, emails, terrain, Android/iOS et migration legacy ne sont pas réputés réussis à partir de fixtures. 
3. Les domaines déjà décrits ne constituent pas un ordre de recréation. Chaque besoin doit d'abord retrouver propriétaire, surface, route existante, profondeur et résultat. Un besoin incomplet peut nécessiter raccord, pas nouveau modèle.
4. Les capacités IA explicitement reportées ne sont pas des exigences de fermeture fonctionnelle. Conservation stricte des bibliothèques et abstractions.
5. Les états de couverture des besoins restant inconnus sont à résoudre dans les autres lots documentaires (code, endpoints, projections, Web et Flutter, tests associés). L'inventaire ne certifie ni le code courant ni l'exécution. Reprendre les identifiants afin de ne pas multiplier artificiellement les besoins simplement par variation d'écran.


## Phase II — besoins complémentaires et refinements de qualification

Le [CSV canonique](02-BESOINS-DETAIL.csv) conserve les 135 lignes historiques, leur texte et leur preuve, et ajoute des renvois aux décisions : y compris les principes de conservation des propriétaires pour les besoins sans modification proposée. Les compléments ne sont pas autant de nouvelles fonctionnalités ; certains précisent un besoin existant ou une condition de preuve. Les décisions ne sont pas validées.

| ID | Besoin | Destination | État / preuve | Décisions et besoins historiques |
| --- | --- | --- | --- | --- |
| NC01 | Accéder directement à une action connue sans connaître la taxonomie | Recherche/Mark/destination owner | code lu | C01 ; NOW-003/DIS-009, S041 |
| NC02 | Réutiliser une version de pièce autorisée au lieu de la ressaisir ou ré-uploader | Resource/Requirement | code lu | C02 ; B206 ; ME-004, S060 |
| NC03 | Reprendre une saisie interrompue dans la même version avec manquants compréhensibles | En cours/Form/Mark | code et tests lus | C03 ; B201 ; B202 ; V07–V10/V15, S053/S060 |
| NC04 | Éviter frappe répétée des coordonnées ordinaires consenties | Form/Profile | proposition à qualifier | C04 ; PER-004, D/B1 |
| NC05 | Effectuer une série réellement répétitive d'actions autorisées sans répétition inutile | Métier/Pilotage | besoin à valider | C05 ; V24/V25, S029 |
| NC06 | N'être sollicité qu'au moment où un fait exige une action pertinente | Now/En cours/Notifications | code/tests lus | C06 ; NOW-002/004, S059 |
| NC07 | Comprendre et corriger une action sans répétition d'effet ni annulation fictive | destination owner | code/tests lus | C07 ; V18/V19, S068 |
| NC08 | Comparer ce qui importe à la décision et identifier les éléments manquants | Découvrir/Journey/Métier/Pilotage | code lu, hypothèse de gain | C08 ; DIS-005, S070 |
| NB201 | Reprendre composition multimodale avec pièces et vrai reçu | Mark/Brouillons | code et tests lus | B201 ; B207 ; S053/V14/V31 |
| NB202 | Savoir quel travail local reste sur son appareil et ce qui peut être repris ailleurs | Brouillons/owner | code local lu; Web JS non trouvé | B202 ; V07–V10,V14, S053 |
| NB203 | Retrouver une action owner sur un autre appareil sans écraser silencieusement l'autre travail | Journey/Form/Resource | code lu, scénario nouveau | B203 ; V15–V17/V33,S005/S008 |
| NB204 | Empêcher appareil perdu/révoqué ou autre profil d'accéder aux données et reprendre ce qui est légitimement disponible | Compte/owner autorisé | code/tests lus | B204 ; PER-003/006,V06/17 |
| NB205 | Conserver contexte et identité owner d'un handoff transversal | destination normale | code/contrats lus | B205 ; V14/16/20/22,S005/S022 |
| NB206 | Reprendre transfert ambigu ou interrompu sans réimporter et sans double effet | Files/Resource/Mark | code/tests lus | B206 ; V17/18/31, S053 |
| NB207 | Obtenir le même résultat métier par Web et mobile avec présentation adaptée | owner Web/mobile | code lu, parité à qualifier | B207 ; V25/V29/30, S053 |
| ND01 | Créer et récupérer son compte autonome | Auth/Connexions/Moi | Statique, sources D §2 ; tests account non exécutés | P2D01 ; Accounts, canal de récupération si choisi ; affine PER-002/PER-003 |
| ND02 | Gérer ses appareils et sessions sans ambiguïté | Connexions / Accounts | Statique ; V23 et B2 | P2D02 ; Accounts, token_store, Notification owner ; affine PER-006/PER-008/UX-004 |
| ND03 | Retrouver travail sans mélange de Profile ou origine | Runtime puis parcours owner | Statique, tests exacts source; V08/V09 à compléter matériel | P2D03 ; D/E/B2, OS ; affine PER-006/UX-004/UX-005 |
| ND04 | Contrôler l'audience et informations partagées | Moi, Nous, Sharing, Resources | Statique et contrats ; V17 | P2D04 ; Sharing, Accounts, Trust, Resource ; affine PER-005/ME-004/SPC-010 |
| ND05 | Connaître la validité d'un accès et agir si autorisé | Journey, Access, Authorization | Statique; V19/V20 et V24 | P2D05 ; AccessOwner, Sync, Authorization ; affine PER-007/DAY-004/ECO-002 |
| ND06 | Comprendre conséquence, confirmer seulement nécessaire | Owner concerné | Documentaire ; V18/V27 | P2D06 ; Owners Commerce/Payment/Mandate/Accounts ; affine JOU-014/ME-005 |
| ND07 | Se protéger via authentification moderne facultative | Auth/Connexions | Statique ; pas de passkey déclarée | P2D07 ; Accounts, OS WebAuthn / domaines ; affine PER-002/PER-003 |
| ND08 | Vérifier un titre ou une preuve sans divulguer davantage | Resources, Trust, Proof, Access | Contrat et code Access, V15/V19 | P2D08 ; Trust/Requirement/Access ; affine JOU-014/ME-004 |
| ND09 | Diagnostic fiable sans surveillance | Support/qualification debug | Statique et références MASVS/ASVS | P2D09 ; E et D; observabilité conditionnelle ; affine PER-008/NOT-001/UX-004 |
| NB101 | Acquérir texte/photo/document/audio/QR/localisation si utile | Owner prévu | Statique, tests fakes, V13/V20/V31 | B101 ; Owners B2/C/Access et OS ; affine MK-002/UX-007 |
| NB102 | Ouvrir destination canonique sûre depuis OS | Route owner / login puis owner | Statique et tests présents ; V22/V32 | B102 ; B1/D, Django owner ; affine MK-006/UX-007/PER-006 |
| NB103 | Être averti utilement et discrètement | Inbox / destination pertinente | Statique, V22 + lock-screen à tester | B103 ; Notifications/Accounts, FCM optionnel ; affine NOT-001/NOT-002 |
| NB104 | Consulter un aperçu fiable sans ouvrir app | Now / destination owner | Écart statique host, V32 ; aucune reproduction | B104 ; Now, Ambient, D/E ; affine NOW-002/ME-005/UX-007 |
| NB105 | Accéder rapidement à Mark/Scanner | Mark/Scanner canonique | Proposition, manifest inspecté | B105 ; B102, OS ; affine MK-001/UX-007 |
| NB106 | Conserver gestes/accessibilité quelles capacités OS | Navigation et Auth | Statique, V29 et V30 | B106 ; A, D, E, OS ; affine UX-006/UX-007 |
| NB107 | Suivre opération commencée si utile | Jour J / Live / notification | Proposition conditionnelle sans mesure | B107 ; E, D, owner, OS ; affine DAY-003/DAY-007 |
| NB108 | Utiliser Makolo sans matériel/service rare | Android shell / Web | Statique et options en réserve | B108 ; E, B1/D, service optionnel ; affine UX-007/UX-008 |
| NE01 | Premier contenu utile sans attente superflue. | Accueil/Now/destination entrante | D main.dart/runtime_builder/launch_gate; H durée | E01 ; Runtime+Keystore; optional push/diag ; affine PER-001/UX-001 |
| NE02 | Lecture fluide et stable sur appareil modeste. | Now/Découvrir/En cours/Métier | D now/discovery; H latence | E02 ; Flutter rendering et composants ; affine UX-003/UX-006/SPC-013 |
| NE03 | Actualiser et transmettre sans gaspillage ou duplication. | Toute surface owner/sync | D sync and lifecycle coalescence; H coût global | E03 ; SyncEngine/API/outbox ; affine UX-002/UX-004/TALK-004 |
| NE04 | Accéder aux médias utiles et protéger les originaux sur disque contraint. | Documents/Ressources/Mark/Conversation | D limites et staging; H pics | E04 ; FileStore/cache/API owner ; affine ME-004/MK-002/UX-007 |
| NE05 | Reprendre activité au bon moment sans vider batterie. | Notifications/Conversation/En cours/Now | D timer, scheduler; H conso | E05 ; WorkManager & FCM facultatif ; affine NOT-001/NOT-002/TALK-004 |
| NE06 | Retrouver une réponse owner rapide même avec corpus riche. | API projections, Web et mobile | D Z12 source et tests; H p95 | E06 ; Django/PG/DRF ; affine DIS-002/SPC-011/UX-002 |
| NE07 | Continuer après une mise à jour ou migration sans perte du travail. | Runtime, En cours, Mark, Documents | D tests v1→v2 ; matériel non certifié | E07 ; Drift, Keystore, backend compatibility ; affine PER-006/UX-005 |
| NE08 | Utiliser Makolo lisiblement et sans ambiguïté malgré besoins d'accessibilité et variation de langue/date. | Toutes destinations critiques | D locales et reduceMotion; H couverture | E08 ; Flutter Semantics/intl, Web accessibility ; affine UX-006/UX-008/ONG-003 |
| NE09 | Pouvoir utiliser une release fiable et maintenable. | CI et parcours synthétiques | C P47, D sources ; tests supplémentaires non exécutés | E09 ; SDK/CI, scripts, PG, appareils ; affine UX-004/UX-008 |
| NE10 | Obtenir un diagnostic utile sans surveillance ni fuite. | Diagnostic local ou rapport agrégé | D source et tests no-op; H redaction intégrale | E10 ; CrashReporter/Diagnostics, facultatif Sentry ; affine PER-008/UX-004 |
