# 10 — Matrice de décisions Makolo 2027

Statut : **recommandations à soumettre à revue, pas décisions approuvées**. Base exacte PR #522 `c150120d4f91f98c2f1fde636338512ef2d52aa5`. Besoins [lot 02](02-BESOINS-UTILISATEUR.md), situations [lot 03](03-SITUATIONS-UNIVERSELLES.md), états [lot 04](04-ETATS-LOCAL-FIRST-NOW.md), ergonomie [lot 05](05-STABILITE-ERGONOMIQUE.md), technologies [lot 06](06-ETAT-ART-TECHNOLOGIQUE.md), composants [lot 07](07-COMPOSANTS-ET-COMPOSITIONS.md), audit [lot 08](08-AUDIT-FLUTTER.md), composition [lot 09](09-ARCHITECTURE-LOCALE.md), scénarios [lot 11](11-SCENARIOS-QUALIFICATION.md).

S = une intervention bornée, souvent 0,5–2 jours pour un pilote après accord ; M = 2–5 jours d'intervention et qualification ciblées ; L = plusieurs familles ou +5 jours, à réestimer seulement après pilote. Ni devis ni date promise. Les vérifications sont des prescriptions futures; les constats statiques ne sont pas des incidents reproduits. P0 = vérité/autorité, continuité critique et accessibilité bloquante ; P1 = améliorations ciblées ; P2 = conditionnel ; P3 = report. Le coût des tests, du risque de régression et de la maintenance est pris en compte, aucun nouveau backend autorisé. Les 18 fiches ne correspondent pas à 18 nouveaux écrans ou composants ; une même politique locale peut répondre à plusieurs besoins. La mention « Tous » signifie invariant transversal, non création d'un mécanisme parallèle.

## Vue des arbitrages

| ID | Objet | Priorité | Verdict |
|---|---|---|---|
| D01 | Now personnel/collectif : Corriger la composition de l'état sans snapshot; garder navigation et réessai pertinent, éventuelle reprise owner-safe si contexte établi. | P0 | Corriger après preuve et revue |
| D02 | Now : Qualifier fixtures payload owner réel, invalide/partielle/legacy; corriger garde locale si confirmé et si fraîcheur suffisante. | P0 | Corriger sous preuve |
| D03 | Toutes les surfaces de lecture : Conserver socle; inventorier occurrences réelles, mutualiser les règles de visibilité locales et dégrader section par section. | P0 | Généraliser seulement si lacune |
| D04 | Navigation personnelle/collective : Politique locale de restauration par surface/acteur, mémoire en session; persistance bornée uniquement pour continuités qui le nécessitent. | P1 | Expérimenter ciblé puis généraliser |
| D05 | Runtime et navigation : Tester invalidation/poll realtime/fermeture/legacy matériel, corriger uniquement fuite prouvée. | P0 | Conserver, qualifier, corriger si prouvé |
| D06 | Formulaire, Mark, préparations, conversation : Qualifier save/restore au bon cycle de vie, persister clé de reprise et version seulement au besoin; préserver le contenu original. | P0 | Généraliser après démonstration de lacunes |
| D07 | Now, Mes accès, Jour J, Live, Scanner, checkout, détail Journey : Contrat transversal d'affichage de conséquence, réconciliation propriétaire, test négatif sur actions sensibles. | P0 | Conserver et qualifier; corriger uniquement écart |
| D08 | Découvrir personnel/Space, recherche transverse : Qualifier état local corpus et reprise; ne pas recalculer pertinence ni introduire feed. | P1 | Conserver, corriger selon test |
| D09 | Makolo Mark personnel/Space : Ne pas redessiner Mark ni introduire Mes réceptions ; garder handoffs déterministes, qualifier share/camera/micro et reprise. | P1 | Conserver et qualifier |
| D10 | Métier, Nous, Piloter : Registre de composants typed local borné, compositions spécialisées; ne pas construire huit apps ni une seule fiche générique. | P1 | Mutualiser sous condition |
| D11 | Toutes destinations et composants : Audit ciblé des composants utilisés; fixer uniquement overflow, focus et accessibilité prouvés sans changer terminologie. | P0/P1 | Conserver charte, corriger écarts |
| D12 | Navigation, onboarding, Now, aide : Ne pas segmenter par comportement; contextualiser seulement gestes déjà exprimés et contraintes d'accessibilité locales. | P2 | Conserver / configurer seulement localement |
| D13 | Composition locale stable : Pilote Now d'abord, comparer code/test/UX avant généralisation ; aucune DSL interprétée, contrat de version si métadonnée réelle. | P1 | Expérimenter puis généraliser sous preuve |
| D14 | Form, Requirement, Journey, ressources : Réserver schéma versionné aux variations réelles; allowlist type, unknown fallback et validation owner. Pas d'universal remote UI. | P2 | Expérimenter conditionnellement / rejeter SDUI intégrale |
| D15 | Conversation, documents, brouillons : Conserver et qualifier; CRDT seulement si type collaboration exige fusion associative et sécurité contractuelle; pas de changement dans cette phase. | P1 | Conserver; rejeter CRDT généralisée |
| D16 | Compositions et préférences : N'ajouter config distant que si besoin de rollout démontré dans autre mandat, jamais autorité. Aucun A/B d'engagement. | P2 | Conserver; reporter remote flags |
| D17 | Découvrir, Mark, UI future : Reporter génération/personnalisation statistique et on-device, rejeter hallucination de CTA ou UI script; AI-assisted développement distinct produit. | P3 différé | Reporter / rejeter dépendance |
| D18 | Compte et accès : Ne pas inventer transitions ni réaffectation; décision hors étude, aucun déploiement sur contrôle rouge. | P0 hors implémentation | Reporter décision métier, conserver UI |

## Fiches détaillées (25 champs chacune)

### D01 — Corriger après preuve et revue

| Champ | Analyse |
|---|---|
| 1. ID | D01 |
| 2. Besoin utilisateur (lot 02) | NOW-001/002; UX-001 |
| 3. Situation d'utilisation | Premier lancement, cache nul, lecture locale terminée, réseau échec |
| 4. Surface | Now personnel/collectif |
| 5. Problème observé ou anticipé | Le cas utilisateur « Impossible d'afficher… / Réessayer » réduit la surface; C04-05 null sans erreur peut afficher Rien à afficher. |
| 6. Source documentaire | 04 C04-01/05, N04-01–03; S005/S007; A2 acceptance |
| 7. Comportement actuel vérifié | Lecture statique exact : _buildProjection attend Drift puis state view; pas de reproduction appareil du cas rapporté. |
| 8. Comportement souhaité | Séparer inconnu, chargement, vrai vide; destination stable; action utile seulement si réellement disponible. |
| 9. Capacités existantes | NowScreen, MakoloSurfaceStateView, projection/source store |
| 10. Technologies envisageables | T04/T08/T17/T22 |
| 11. Alternative plus simple | Adapter état et texte dans surface actuelle, aucun écran supplémentaire. |
| 12. Solution proposée | Corriger la composition de l'état sans snapshot; garder navigation et réessai pertinent, éventuelle reprise owner-safe si contexte établi. |
| 13. Justification | Un problème de transport n'est pas une situation métier; disponibilité des autres destinations ne dépend pas d'un GET. |
| 14. Responsabilité Flutter | Policy de présentation locale + state view existante |
| 15. Compatibilité métier | Ne crée aucune projection/décision Now; pas d'opportunités injectées. |
| 16. Compatibilité local-first | Local lu avant réseau; aucun blocage global. |
| 17. Stabilité ergonomique | Même Now et icônes, aucune salutation automatique. |
| 18. Accessibilité | Message court, focus et Semantics; 320dp/texte agrandi. |
| 19. Confidentialité | Pas de donnée autre scope; pas de télémétrie personnelle. |
| 20. Coût indicatif | S : 0,5–2 j + recette; estimation non engagée. |
| 21. Risques | État inconnu trop vague, CTA fictif ou répétition. |
| 22. Repli | Si contexte inconnu, navigation autorisée seule + explication utile sans faux calme. |
| 23. Critères de validation (lot 11) | V02/03/06/28/29; N04-T01/02 |
| 24. Priorité | P0 |
| 25. Décision recommandée | Corriger après preuve et revue |

### D02 — Corriger sous preuve

| Champ | Analyse |
|---|---|
| 1. ID | D02 |
| 2. Besoin utilisateur (lot 02) | NOW-002; UX-001 |
| 3. Situation d'utilisation | Calme acquis, invalidation, absence réseau ou fraîcheur owner ancienne |
| 4. Surface | Now |
| 5. Problème observé ou anticipé | C04-02 garde calmIsCurrent ne rejette pas refreshRecommended/sourceInvalidated; reachability unknown non exclue, cas statique non exécuté. |
| 6. Source documentaire | 04 C04-02/04, N04-T03–08; contrat NowMe §38; A2 |
| 7. Comportement actuel vérifié | Selector lit scope et freshness, isCalm exige empty/calm; test direct NowSelection ne démontre pas fraîcheur. |
| 8. Comportement souhaité | Calme seulement explicitement établi, y compris WAIT/MONITOR réellement compatible; ancien état non confondu avec actuel. |
| 9. Capacités existantes | NowSelector, FreshnessPolicy, C0 projection, state view |
| 10. Technologies envisageables | T04/T22/T23 |
| 11. Alternative plus simple | Renforcer prédicat de présentation sur vérité existante, pas TTL nouveau. |
| 12. Solution proposée | Qualifier fixtures payload owner réel, invalide/partielle/legacy; corriger garde locale si confirmé et si fraîcheur suffisante. |
| 13. Justification | Ne jamais inventer le calme, ne jamais supprimer phrase lorsqu'établie. Une ancienne observation n'est pas autorité actuelle. |
| 14. Responsabilité Flutter | Selector et fixture owner/control |
| 15. Compatibilité métier | Readiness/actions/attention définies par serveur. Si contrat manque un signal, classer hors périmètre. |
| 16. Compatibilité local-first | Cache utile, revalidation au point nécessaire. |
| 17. Stabilité ergonomique | Aucun déplacement de navigation, calme court. |
| 18. Accessibilité | État annoncé sans alerte récurrente, contraste/signification non couleur seule. |
| 19. Confidentialité | Scope courant obligatoire; pas d'analyse comportementale. |
| 20. Coût indicatif | M : 2–5 j selon investigation contrat. |
| 21. Risques | Sur-prudence (calme absent sur offline légitime); fausse garantie si invalidation ignorée. |
| 22. Repli | Afficher connaissance limitée avec actions existantes, sans conclure normalité. |
| 23. Critères de validation (lot 11) | V02/04/05/06/28; N04-T03–08 |
| 24. Priorité | P0 |
| 25. Décision recommandée | Corriger sous preuve |

### D03 — Généraliser seulement si lacune

| Champ | Analyse |
|---|---|
| 1. ID | D03 |
| 2. Besoin utilisateur (lot 02) | UX-001; DIS-002; NOW-001; ONG-001 |
| 3. Situation d'utilisation | Cache partiel/ancien utilisable, échec refresh automatique |
| 4. Surface | Toutes les surfaces de lecture |
| 5. Problème observé ou anticipé | Risque de globalisation du transport; code Now refreshErrorMessage null et freshness notice discrète : déjà bon pour une partie. |
| 6. Source documentaire | 04 C04-01/03/06; 08 F08-02; Local Data/Sync/A2 |
| 7. Comportement actuel vérifié | Static exact Now et 10 écrans échantillonnés; pas de mesure répétitions. |
| 8. Comportement souhaité | Lire local naturellement; erreur ciblée lorsqu'elle empêche décision/action; absence corpus complet explicitée sans répétition. |
| 9. Capacités existantes | Repository, watch, MakoloSurfaceStateView, MakoloFreshnessNotice, NetworkStateCue |
| 10. Technologies envisageables | T04/T17/T22 |
| 11. Alternative plus simple | Réutiliser politique existante, supprimer seulement messages démontrés inutiles. |
| 12. Solution proposée | Conserver socle; inventorier occurrences réelles, mutualiser les règles de visibilité locales et dégrader section par section. |
| 13. Justification | Réduction de friction sans cacher refus, expiration, indisponibilité effective. |
| 14. Responsabilité Flutter | État vue et assemblage des composants |
| 15. Compatibilité métier | Aucune vérité réévaluée client; 403/404 traités selon owner. |
| 16. Compatibilité local-first | Cache first, refresh asynchrone, pas de re-fetch à chaque build. |
| 17. Stabilité ergonomique | Squelette seulement sans contenu; ancre maintenue. |
| 18. Accessibilité | Pas de bruit de lecteur d'écran à chaque sync; erreur action ciblée. |
| 19. Confidentialité | Masquer/purger selon scope, aucun diagnostic sensible. |
| 20. Coût indicatif | M : 2–5 j par famille touchée, pas de refonte. |
| 21. Risques | Sur-silence causant malentendu; perte visibilité d'action refusée. |
| 22. Repli | Sur conséquence explicite, message et action de récupération ciblés. |
| 23. Critères de validation (lot 11) | V04/05/10/17/26/31/33, N04-T09–11 |
| 24. Priorité | P0 |
| 25. Décision recommandée | Généraliser seulement si lacune |

### D04 — Expérimenter ciblé puis généraliser

| Champ | Analyse |
|---|---|
| 1. ID | D04 |
| 2. Besoin utilisateur (lot 02) | UX-002; SRC-002; SPC-013; ONG-004 |
| 3. Situation d'utilisation | Retour de détail, onglet, changement orientation, nouveaux items |
| 4. Surface | Navigation personnelle/collective |
| 5. Problème observé ou anticipé | Scroll pixels préservé mais ancre identité non démontrée; déplacement, refresh et sélection peuvent interrompre lecture. |
| 6. Source documentaire | 03 U03-02/06/14; 05 E05-02/03/04; 08 F08-09 |
| 7. Comportement actuel vérifié | NowView ScrollController/selectedKey; rails/branche, compact PopScope; code observé, pas de preuve appareil. |
| 8. Comportement souhaité | Même destination, filtre/scroll/ancre et profondeur si toujours autorisés; restauration stable. |
| 9. Capacités existantes | go_router, persistent shells, controllers, stable ID |
| 10. Technologies envisageables | T05/T20 |
| 11. Alternative plus simple | Restaurer clés/scroll/filtres aux points utiles, s'appuyer sur route existante. |
| 12. Solution proposée | Politique locale de restauration par surface/acteur, mémoire en session; persistance bornée uniquement pour continuités qui le nécessitent. |
| 13. Justification | Navigation n'est pas un événement métier; l'app doit absorber interruption. |
| 14. Responsabilité Flutter | Navigation/présentation/restore |
| 15. Compatibilité métier | Si objet révoqué/disparu, route owner-safe ; aucune autorité locale. |
| 16. Compatibilité local-first | Pas de requête serveur juste pour retrouver scroll. |
| 17. Stabilité ergonomique | Identités stables, mouvement seulement explicable. |
| 18. Accessibilité | Focus restitué, clavier, orientation, reduce motion. |
| 19. Confidentialité | Clés de restauration isolées par backend/Profile/Space; pas de contenu sensible. |
| 20. Coût indicatif | M : 3–5 j pilote, autres surfaces conditionnées mesure. |
| 21. Risques | Restaurer état interdit, jump, doublons ; collisions IDs. |
| 22. Repli | Ancre voisine/racine autorisée, jamais ancien contexte. |
| 23. Critères de validation (lot 11) | V05/11/22/29/30/33; E05-T03/04 |
| 24. Priorité | P1 |
| 25. Décision recommandée | Expérimenter ciblé puis généraliser |

### D05 — Conserver, qualifier, corriger si prouvé

| Champ | Analyse |
|---|---|
| 1. ID | D05 |
| 2. Besoin utilisateur (lot 02) | PER-006/007/008; UX-004 |
| 3. Situation d'utilisation | Changement Profile/Espace/mandat avec requêtes en vol, réinstallation historique |
| 4. Surface | Runtime et navigation |
| 5. Problème observé ou anticipé | MOB18 origin garde codée; F08-03 fermeture realtime sans dispose explicite, risque non démontré. |
| 6. Source documentaire | 08 F08-03/04; mobile README, Local Data/Sync kernels; 04 N04-15/16 |
| 7. Comportement actuel vérifié | BackendStorageBinding, runtime close barrier, expectedProfileId, DB/outbox scoped; traces réelles; legacy device ouvert. |
| 8. Comportement souhaité | Aucune frame ou requête sous ancien contexte; brouillons préservés; refus installation/origine sûr. |
| 9. Capacités existantes | RuntimeCloseBarrier, actorContext, sync lifecycle, DB par Profile, secure storage |
| 10. Technologies envisageables | T17/T18/T20/T23 |
| 11. Alternative plus simple | Conserver barrières, qualifier annulation/race; pas nouveau kernel. |
| 12. Solution proposée | Tester invalidation/poll realtime/fermeture/legacy matériel, corriger uniquement fuite prouvée. |
| 13. Justification | Confidentialité prime priorité d'UI et continuité. |
| 14. Responsabilité Flutter | Lifecycle et stockage technique |
| 15. Compatibilité métier | Serveur décide autorité ; cache ne transmet pas Permission/Mandate. |
| 16. Compatibilité local-first | Séparation locale non négociable; pas effacement pour lever verrou. |
| 17. Stabilité ergonomique | Changement de contexte visible et prévisible; retour autorisé seul. |
| 18. Accessibilité | Feedback si changement impossible; focus racine sûre. |
| 19. Confidentialité | Aucune fuite même une frame, journaux sans PII. |
| 20. Coût indicatif | M : 2–5 j de recette et correctif si prouvé; appareil nécessaire. |
| 21. Risques | Course async, migration destructrice, absence attestation. |
| 22. Repli | Refus sûr + garder patrimoine, installation dédiée; pas d'auto-failover. |
| 23. Critères de validation (lot 11) | V06/08/09/16/21/24/32; N04-T12 |
| 24. Priorité | P0 |
| 25. Décision recommandée | Conserver, qualifier, corriger si prouvé |

### D06 — Généraliser après démonstration de lacunes

| Champ | Analyse |
|---|---|
| 1. ID | D06 |
| 2. Besoin utilisateur (lot 02) | JOU-012/015; MK-002/005; UX-005; TALK-002 |
| 3. Situation d'utilisation | Appel/pause/process kill/longue absence/stockage limité |
| 4. Surface | Formulaire, Mark, préparations, conversation |
| 5. Problème observé ou anticipé | Persistance présente, couverture process death inconnue; risque soumission multiple. |
| 6. Source documentaire | 03 U03-08/09; 08 F08-05/06; A2, action continuity kernel |
| 7. Comportement actuel vérifié | Drift drafts/outbox, mark_repository scoped, callbacks Journey; code + tests existants non tous exécutés. |
| 8. Comportement souhaité | Reprendre brouillon et position utile, courrier en attente distinct; ne jamais envoyer automatiquement un draft non autorisé. |
| 9. Capacités existantes | local_drafts, ProfileFileStore, owner-specific repositories, idempotence |
| 10. Technologies envisageables | T17/T18/T20/T21 |
| 11. Alternative plus simple | Réutiliser repositories et stockage, compléter les cases réellement non restaurées. |
| 12. Solution proposée | Qualifier save/restore au bon cycle de vie, persister clé de reprise et version seulement au besoin; préserver le contenu original. |
| 13. Justification | L'interruption n'est pas la volonté d'abandonner. |
| 14. Responsabilité Flutter | Lifecycle, restauration, brouillon local |
| 15. Compatibilité métier | Owner décide état et transitions; no blind replay. |
| 16. Compatibilité local-first | Saisie offline complète si autorisée, reprise durable. |
| 17. Stabilité ergonomique | Pas de wizard ni re-départ; même destination. |
| 18. Accessibilité | Focus champ pertinent, erreurs locales lisibles. |
| 19. Confidentialité | Pièces privées isolées, purge/rétention contractuelle. |
| 20. Coût indicatif | M par famille, 2–5 j ; tests A requis. |
| 21. Risques | Données perdues, duplication, fichier indisponible, mémoire excessive. |
| 22. Repli | Sauvegarder avant sortie quand permis; action distante séparément, erreur point précis. |
| 23. Critères de validation (lot 11) | V07/08/13/14/15/18/21/31 |
| 24. Priorité | P0 |
| 25. Décision recommandée | Généraliser après démonstration de lacunes |

### D07 — Conserver et qualifier; corriger uniquement écart

| Champ | Analyse |
|---|---|
| 1. ID | D07 |
| 2. Besoin utilisateur (lot 02) | ME-005; DAY-004/005/006; ECO-002; JOU-009; UX-004 |
| 3. Situation d'utilisation | Accès ancien, paiement ambigu, revalidation, erreur ou refus |
| 4. Surface | Now, Mes accès, Jour J, Live, Scanner, checkout, détail Journey |
| 5. Problème observé ou anticipé | Le rendu optimiste ne doit pas confirmer une vérité propriétaire; UI ne peut pas créer une délégation offline. |
| 6. Source documentaire | 04 N04-06/14/15; 08 F08-06; delegated-offline-authority |
| 7. Comportement actuel vérifié | Access vault, scoped scanner + owner revalidation, payment retry stable, Readiness server; pas de preuve appareil exhaustive. |
| 8. Comportement souhaité | Information lisible, action exacte/revalidation, état préparé/pending distinct de succès; refus précis. |
| 9. Capacités existantes | Owner-backed capabilities/outbox, access repository, scanner routes |
| 10. Technologies envisageables | T18/T21/T23 |
| 11. Alternative plus simple | Reprendre pattern existing preflight/reconcile, ne pas créer state machine métier. |
| 12. Solution proposée | Contrat transversal d'affichage de conséquence, réconciliation propriétaire, test négatif sur actions sensibles. |
| 13. Justification | Une erreur silencieuse entraînant paiement/droit faux est plus grave que bruit réseau. |
| 14. Responsabilité Flutter | Présentation et orchestration locale technique |
| 15. Compatibilité métier | Aucune règle métier ou droit calculé Flutter; policy action owner. |
| 16. Compatibilité local-first | Ne pas rejouer à l'aveugle; préparer localement si contrat permet. |
| 17. Stabilité ergonomique | Geste habituel, même emplacement de CTA. |
| 18. Accessibilité | États explicites, couleur+libellé, alternative à QR si owner. |
| 19. Confidentialité | Pas de secrets/QR en logs, aucun credential hors scope. |
| 20. Coût indicatif | M : 2–5 j de recette ciblée par famille; pas d'ajout systématique. |
| 21. Risques | Faux verdict, double paiement, cache expiré, refus masqué. |
| 22. Repli | Action indisponible pour cause concrète; revalidation ou sortie saine. |
| 23. Critères de validation (lot 11) | V12/15/18/19/20/24/27/32 |
| 24. Priorité | P0 |
| 25. Décision recommandée | Conserver et qualifier; corriger uniquement écart |

### D08 — Conserver, corriger selon test

| Champ | Analyse |
|---|---|
| 1. ID | D08 |
| 2. Besoin utilisateur (lot 02) | DIS-001–010; SRC-001/002 |
| 3. Situation d'utilisation | Découvrir filtre, carte, corpus partiel hors réseau, retour |
| 4. Surface | Découvrir personnel/Space, recherche transverse |
| 5. Problème observé ou anticipé | Corpus local incomplet, absence résultats peut être interprétée globalement; GPS/permission/cursor limites. |
| 6. Source documentaire | S006; 08 Découvrir MOB02; 04 N04-11; A2 |
| 7. Comportement actuel vérifié | Repository exige cursor signé, scope Space; recherche, pagination et carte présentes, tests historiques. |
| 8. Comportement souhaité | Recherche textuelle/filtre déterministe et borne corpus; contenu local, gestes de retour, actions autorisées. |
| 9. Capacités existantes | Discovery repository, projection/store, carte, filtres, scroll |
| 10. Technologies envisageables | T03/T17/T20/T22 |
| 11. Alternative plus simple | Reprendre contrôles existants, distinguer null/vide/couverture, préserver filtre. |
| 12. Solution proposée | Qualifier état local corpus et reprise; ne pas recalculer pertinence ni introduire feed. |
| 13. Justification | Le besoin se limite à opportunités disponibles et exploration. |
| 14. Responsabilité Flutter | Composition et sélection présentation locale |
| 15. Compatibilité métier | Pas de score inventé, pas de décision Readiness ou droit. |
| 16. Compatibilité local-first | Consulter corpus acquis ; action serveur si actuelle requise. |
| 17. Stabilité ergonomique | Même filtres et CTA, navigation distincte Now. |
| 18. Accessibilité | Clavier, alternatives carte/liste, libellé filtre. |
| 19. Confidentialité | Pas de demande GPS invasive, provenance et permission. |
| 20. Coût indicatif | M : 2–5 j pilote, extension si écart. |
| 21. Risques | Confusion corpus/absence globale ou fuite d'opportunité privée. |
| 22. Repli | Si carte impossible, liste légitime; si corpus absent inconnu. |
| 23. Critères de validation (lot 11) | V10–12/29; U03-T08 |
| 24. Priorité | P1 |
| 25. Décision recommandée | Conserver, corriger selon test |

### D09 — Conserver et qualifier

| Champ | Analyse |
|---|---|
| 1. ID | D09 |
| 2. Besoin utilisateur (lot 02) | MK-001–007; UX-005/007 |
| 3. Situation d'utilisation | Entrée texte/partage OS/document/audio, intention ambiguë, offline |
| 4. Surface | Makolo Mark personnel/Space |
| 5. Problème observé ou anticipé | Multimodal présent; risque confusion réception, traitement, confirmation et reprise; transcription intelligente hors phase. |
| 6. Source documentaire | 08 F08-05; 02 MK; contrat Mark consolidé |
| 7. Comportement actuel vérifié | mark_repository draftId par acteur, save/submit/continuation, endpoints owner et expectedProfileId; preuves ciblées, appareil non qualifié. |
| 8. Comportement souhaité | Original conservé, résultat déterministe réel, précision d'intention lorsque nécessaire; confirmation owner et reprise. |
| 9. Capacités existantes | Mark officiel, intake, file store, routes et draft store |
| 10. Technologies envisageables | T03/T07/T17/T20 |
| 11. Alternative plus simple | Réutiliser formulaire/composeur existant et owner action. |
| 12. Solution proposée | Ne pas redessiner Mark ni introduire Mes réceptions ; garder handoffs déterministes, qualifier share/camera/micro et reprise. |
| 13. Justification | Mark est un geste contextualisé, pas chatbot. |
| 14. Responsabilité Flutter | UI/drafts/ingress natif |
| 15. Compatibilité métier | Toute extraction indisponible reste inconnue; aucune IA obligatoire. |
| 16. Compatibilité local-first | Préparer hors connexion, soumettre selon owner. |
| 17. Stabilité ergonomique | Même marque et géométrie, aucune surface parallèle. |
| 18. Accessibilité | Semantics, boutons fichiers accessibles, alternative texte. |
| 19. Confidentialité | Droits du contenu, original isolé, permission micro/caméra à demande. |
| 20. Coût indicatif | M : recette 2–5 j + appareil; corrections si défaut. |
| 21. Risques | Perte original, double réception, faux traitement, divulgation. |
| 22. Repli | Conserver original et proposer seulement continuations déterministes autorisées. |
| 23. Critères de validation (lot 11) | V13/14/21/31; U03-T06 |
| 24. Priorité | P1 |
| 25. Décision recommandée | Conserver et qualifier |

### D10 — Mutualiser sous condition

| Champ | Analyse |
|---|---|
| 1. ID | D10 |
| 2. Besoin utilisateur (lot 02) | SPC-013/014; 8 archétypes lot 02; UX-003 |
| 3. Situation d'utilisation | Même besoin de repérer opérations, contextes collectifs et profondeurs différentes |
| 4. Surface | Métier, Nous, Piloter |
| 5. Problème observé ou anticipé | G1/G2/G3/G4 mutualisent; risque d'un modèle d'écran générique effaçant métier; preuve MT1–MT8 partielle. |
| 6. Source documentaire | S009; 08 F08-06; 07 inventaire composants; contrat mét. 31/10 |
| 7. Comportement actuel vérifié | space_work_surface et owner capabilities ; 27 tests MT8 exacts, pas tous gestes certifiés. |
| 8. Comportement souhaité | Partage de motifs visuels seulement, garder gestes et owner, N1-N3 selon archétype. |
| 9. Capacités existantes | SpaceWorkSurface, specialized collection/detail, design system |
| 10. Technologies envisageables | T01/T03/T08/T14 |
| 11. Alternative plus simple | Extraire primitives répétées seulement si sémantique identique. |
| 12. Solution proposée | Registre de composants typed local borné, compositions spécialisées; ne pas construire huit apps ni une seule fiche générique. |
| 13. Justification | Même repères ≠ même opération. Réduction duplication, pas réduction domaine. |
| 14. Responsabilité Flutter | Presentation et adaptativité |
| 15. Compatibilité métier | Capacité/permission owner; distinction Profil/Espace. |
| 16. Compatibilité local-first | Pas de requête supplémentaire pour choisir template. |
| 17. Stabilité ergonomique | Ancre/action essentielle par archetype. |
| 18. Accessibilité | Niveaux reflow, focus, contrôles selon charte. |
| 19. Confidentialité | Rendu owner scope, aucune extension de disclosure. |
| 20. Coût indicatif | M : analyse pilote puis M/L si plusieurs duplications démontrées. |
| 21. Risques | Abstraction prématurée, faux actions CRUD/unification. |
| 22. Repli | Garder widget spécialisé si différence métier ou tests impossibles. |
| 23. Critères de validation (lot 11) | V24/25/29/34 |
| 24. Priorité | P1 |
| 25. Décision recommandée | Mutualiser sous condition |

### D11 — Conserver charte, corriger écarts

| Champ | Analyse |
|---|---|
| 1. ID | D11 |
| 2. Besoin utilisateur (lot 02) | UX-006; NOW-003; PER-001; SRC-002 |
| 3. Situation d'utilisation | 320px, clavier, texte augmenté, tablet, mode sombre, TalkBack |
| 4. Surface | Toutes destinations et composants |
| 5. Problème observé ou anticipé | F08-09 overflow Objective corrigé au SHA; lecture statique E05-10 motion scroll à vérifier; charte déjà présente. |
| 6. Source documentaire | 05 E05-08–12; mobile-visual-charter-v1.1(-runtime); 08 F08-09 |
| 7. Comportement actuel vérifié | Thèmes explicites, tokens, adaptive rail, Mark sémantique, 320/393 test présent; pas certification appareil. |
| 8. Comportement souhaité | Reflow, focus, gestures stables, contraste et Reduce Motion y compris scroll programmatique. |
| 9. Capacités existantes | MakoloMotion, MakoloSurfaces, shared tokens, Semantics, LayoutBuilder |
| 10. Technologies envisageables | T01/T02/T03/T05 |
| 11. Alternative plus simple | Utiliser theme/MediaQuery, pas de framework visuel ou dessin marque nouveau. |
| 12. Solution proposée | Audit ciblé des composants utilisés; fixer uniquement overflow, focus et accessibilité prouvés sans changer terminologie. |
| 13. Justification | Accessibilité adapte la forme, pas l'itinéraire métier. |
| 14. Responsabilité Flutter | Design system et widgets |
| 15. Compatibilité métier | Aucun impact business/permissions. |
| 16. Compatibilité local-first | Layout ne déclenche pas fetch. |
| 17. Stabilité ergonomique | Repères et CTA essentiels stables, rail seulement large. |
| 18. Accessibilité | TalkBack, 2x scale, réduit motion, contraste, clavier. |
| 19. Confidentialité | Pas de capteur supplémentaire ; préférence locale système. |
| 20. Coût indicatif | M test multi-écran ; L seulement multi-surface prouvée. |
| 21. Risques | Design différent selon device, état perdu, animation inaccessible. |
| 22. Repli | Composant natif accessible et disposition plus simple. |
| 23. Critères de validation (lot 11) | V05/29/30/33/34; E05-T01–12 |
| 24. Priorité | P0/P1 |
| 25. Décision recommandée | Conserver charte, corriger écarts |

### D12 — Conserver / configurer seulement localement

| Champ | Analyse |
|---|---|
| 1. ID | D12 |
| 2. Besoin utilisateur (lot 02) | PER-001/004; UX-006; UX-001 |
| 3. Situation d'utilisation | Novice, expérimenté, retour après absence, utilisateur hésitant ou sans intention |
| 4. Surface | Navigation, onboarding, Now, aide |
| 5. Problème observé ou anticipé | Adaptation ressentie peut devenir instable/intrusive; onboarding et Brand Moment existent. |
| 6. Source documentaire | 03 U03-01/13/14; 05 E05-01/06/14; T14/T15 |
| 7. Comportement actuel vérifié | Source mobile A2 launch/onboarding; pas preuve personnalisation dynamique. |
| 8. Comportement souhaité | Même grammaire, aide au point du besoin, aucun tutoriel ni salutation répétitive. |
| 9. Capacités existantes | LaunchGate/onboarding, assistance contextuelle existante, local preferences |
| 10. Technologies envisageables | T14/T15 |
| 11. Alternative plus simple | Aide explicite à la demande, pas profil novice/expert inféré. |
| 12. Solution proposée | Ne pas segmenter par comportement; contextualiser seulement gestes déjà exprimés et contraintes d'accessibilité locales. |
| 13. Justification | Familiarité dépend cohérence plus que niveau détecté. |
| 14. Responsabilité Flutter | Session UI et préférences locales |
| 15. Compatibilité métier | Aucun changement owner. |
| 16. Compatibilité local-first | Fonctionne offline pour aide locale. |
| 17. Stabilité ergonomique | Pas de déplacement des destinations, pas nouvel accueil quotidien. |
| 18. Accessibilité | Libellés clairs, lisible, assistance optionnelle. |
| 19. Confidentialité | Pas de collecte navigation, profilage, analyse sentiments. |
| 20. Coût indicatif | S : qualification; M si aide réellement manquante. |
| 21. Risques | Aide répétitive, simplification infantilisante, segmentation cachée. |
| 22. Repli | Ne rien changer par défaut; aide déclenchée par demande explicite. |
| 23. Critères de validation (lot 11) | V01/02/28–30 |
| 24. Priorité | P2 |
| 25. Décision recommandée | Conserver / configurer seulement localement |

### D13 — Expérimenter puis généraliser sous preuve

| Champ | Analyse |
|---|---|
| 1. ID | D13 |
| 2. Besoin utilisateur (lot 02) | UX-001/002/003; toutes surfaces |
| 3. Situation d'utilisation | Contexte croisé écran/état/acteur/action au même instant |
| 4. Surface | Composition locale stable |
| 5. Problème observé ou anticipé | Explosion combinatoire si variantes par écran; risque moteur générique coûteux. |
| 6. Source documentaire | 07/09 ; 04 N04; T03/04/08/14/22/23 |
| 7. Comportement actuel vérifié | Riverpod/go_router, owner projections, repositories, selectors/state view; audit pas de moteur manquant démontré. |
| 8. Comportement souhaité | Surface stable, composants typés et règles facilitées, résolution par priorités bornées. |
| 9. Capacités existantes | Kernels, registry/components spécialisés, policies/freshness |
| 10. Technologies envisageables | T08/T14/T22/T23 |
| 11. Alternative plus simple | Selectors et compositions directes, quelques tables déclaratives locales si duplication prouvée. |
| 12. Solution proposée | Pilote Now d'abord, comparer code/test/UX avant généralisation ; aucune DSL interprétée, contrat de version si métadonnée réelle. |
| 13. Justification | Souplesse developer, prévisibilité utilisateur. |
| 14. Responsabilité Flutter | Client presentation/context resolution |
| 15. Compatibilité métier | Owner reste source vérité et actions; conflit résolu fail-closed. |
| 16. Compatibilité local-first | Pas de service composition obligatoire, aucun réseau presentation local. |
| 17. Stabilité ergonomique | Slots stables, contenus contextuels sans déplacer action essentielle. |
| 18. Accessibilité | Runtime accessibilité prime mise en avant. |
| 19. Confidentialité | Inputs minimaux, context UI local, pas de nouvelle table server. |
| 20. Coût indicatif | M pilote, L seulement si bénéfice mesuré. |
| 21. Risques | Surarchitecture, règles concurrentes, erreur difficile à déboguer. |
| 22. Repli | Rendu stable spécialisé existant, inconnu sûr. |
| 23. Critères de validation (lot 11) | V02/05/06/10/14/25/29/33/34 ; tests discriminants lot06 |
| 24. Priorité | P1 |
| 25. Décision recommandée | Expérimenter puis généraliser sous preuve |

### D14 — Expérimenter conditionnellement / rejeter SDUI intégrale

| Champ | Analyse |
|---|---|
| 1. ID | D14 |
| 2. Besoin utilisateur (lot 02) | JOU-010/012; SPC-014; ME-004 |
| 3. Situation d'utilisation | Formulaire/Questionnaire owner variable; nouveau type de contenu |
| 4. Surface | Form, Requirement, Journey, ressources |
| 5. Problème observé ou anticipé | Schéma dynamique pertinent dans formulaire déjà structuré, pas nécessité pour tous widgets. |
| 6. Source documentaire | T06/T07/T09/T10; 07/09; owner contracts |
| 7. Comportement actuel vérifié | Form/Requirement et DTO structurés existants, rendu à confirmer selon lot08. |
| 8. Comportement souhaité | Afficher champs/règles présentables owner et brouillon sûr, sans exécution arbitraire. |
| 9. Capacités existantes | Form/questionnaire repositories, typed widgets, DTO |
| 10. Technologies envisageables | Schema-driven, client-driven, SDUI sectionnelle bornée |
| 11. Alternative plus simple | Widget typé existant; accepter seulement champs déjà autorisés. |
| 12. Solution proposée | Réserver schéma versionné aux variations réelles; allowlist type, unknown fallback et validation owner. Pas d'universal remote UI. |
| 13. Justification | Le schéma doit protéger capacité et compatibilité, non recréer backend. |
| 14. Responsabilité Flutter | Renderer local et formulaire |
| 15. Compatibilité métier | Pas de validation autoritative locale; versions owner respectées. |
| 16. Compatibilité local-first | Fallback local, cache par scope, draft persisté. |
| 17. Stabilité ergonomique | Structure reconnaissable, types de champs constants. |
| 18. Accessibilité | Focus/erreurs, labels requis, reflow. |
| 19. Confidentialité | Pas de scripts distants ou exfiltration, données privées scoped. |
| 20. Coût indicatif | M/L seulement si duplications chiffrées et besoin réel. |
| 21. Risques | Contrats incompatibles, action arbitraire, perte saisie. |
| 22. Repli | Écran spécialisé existant; section inconnue non actionnable sans altérer brouillon. |
| 23. Critères de validation (lot 11) | V07/15/29/31/34 |
| 24. Priorité | P2 |
| 25. Décision recommandée | Expérimenter conditionnellement / rejeter SDUI intégrale |

### D15 — Conserver; rejeter CRDT généralisée

| Champ | Analyse |
|---|---|
| 1. ID | D15 |
| 2. Besoin utilisateur (lot 02) | UX-005; TALK-002; ME-004 |
| 3. Situation d'utilisation | Collaboration simultanée, réseau intermittent, édition/conflict |
| 4. Surface | Conversation, documents, brouillons |
| 5. Problème observé ou anticipé | Outbox et réconciliation existants. CRDT/optimistic universelle peut altérer vérités sensibles. |
| 6. Source documentaire | T18/T19/T21; 08 F08-03; Sync continuity kernel |
| 7. Comportement actuel vérifié | Outbox owner-specific/replay bound; aucune nécessité CRDT généralisée démontrée. |
| 8. Comportement souhaité | Préparer et synchroniser selon type; conflits explicites, sans fausse confirmation. |
| 9. Capacités existantes | SyncEngine/outbox, repository, owner revisions |
| 10. Technologies envisageables | CRDT/OT, optimistic state |
| 11. Alternative plus simple | Reconciliation et idempotence existantes, pending explicite. |
| 12. Solution proposée | Conserver et qualifier; CRDT seulement si type collaboration exige fusion associative et sécurité contractuelle; pas de changement dans cette phase. |
| 13. Justification | L'édition locale n'est pas la confirmation métier. |
| 14. Responsabilité Flutter | Sync/presentation |
| 15. Compatibilité métier | Les objets sensibles ne fusionnent jamais implicitement. |
| 16. Compatibilité local-first | Local-first sans convergence universelle; conserver drafts. |
| 17. Stabilité ergonomique | État pending au bon endroit; pas de compteur artificiel. |
| 18. Accessibilité | Libellés et action résolution accessibles. |
| 19. Confidentialité | Pas d'envoi/merge cross-scope; contrôle de version document owner. |
| 20. Coût indicatif | M qualification ; L/XL CRDT éventuel hors périmètre. |
| 21. Risques | Perte conflit, doublon, rétroactivité et métadonnées privées. |
| 22. Repli | Reprendre version confirmée owner, préserver le travail privé. |
| 23. Critères de validation (lot 11) | V07/08/17/18/21/22/31 |
| 24. Priorité | P1 |
| 25. Décision recommandée | Conserver; rejeter CRDT généralisée |

### D16 — Conserver; reporter remote flags

| Champ | Analyse |
|---|---|
| 1. ID | D16 |
| 2. Besoin utilisateur (lot 02) | UX-002/003; évolution développeur |
| 3. Situation d'utilisation | Version client inconnue/configuration indisponible, sortie progressive |
| 4. Surface | Compositions et préférences |
| 5. Problème observé ou anticipé | Flags distants/expérimentation peuvent déstabiliser repères ou créer dépendances réseau injustifiées. |
| 6. Source documentaire | T11–T13; mobile README runtime config; 09 |
| 7. Comportement actuel vérifié | MakoloRuntimeConfig compile-time, capacités conditionnelles; pas preuve besoin flag dynamique. |
| 8. Comportement souhaité | Fallback valide local constant, compatibilité des anciens clients; aucune décision utilisateur modifiée arbitrairement. |
| 9. Capacités existantes | Typed config et fallback existants |
| 10. Technologies envisageables | Feature flags/remote config/A-B, version locale |
| 11. Alternative plus simple | Configuration locale simple, contrôles build existants. |
| 12. Solution proposée | N'ajouter config distant que si besoin de rollout démontré dans autre mandat, jamais autorité. Aucun A/B d'engagement. |
| 13. Justification | Le produit doit fonctionner même sans provider ou config distante. |
| 14. Responsabilité Flutter | Runtime/presentation local |
| 15. Compatibilité métier | Flags != autorisations, aucun modèle/endpoint nouveau. |
| 16. Compatibilité local-first | Valeurs de repli locales, pas de remote startup gate. |
| 17. Stabilité ergonomique | Ne pas déplacer repères, transparence choix de préférence. |
| 18. Accessibilité | Fallback mêmes affordances/contraste. |
| 19. Confidentialité | Pas de groupes comportementaux/PII supplémentaires. |
| 20. Coût indicatif | S : étude et vérification config; M/L si futur besoin. |
| 21. Risques | Divergence, dépendance réseau, flags abandonnés. |
| 22. Repli | Valeur locale validée et renderer spécialisé. |
| 23. Critères de validation (lot 11) | V01/09/30/34 |
| 24. Priorité | P2 |
| 25. Décision recommandée | Conserver; reporter remote flags |

### D17 — Reporter / rejeter dépendance

| Champ | Analyse |
|---|---|
| 1. ID | D17 |
| 2. Besoin utilisateur (lot 02) | DIS-011; MK-008 et besoins déterministes DIS-001/MK-003 |
| 3. Situation d'utilisation | Demande contextualisation, rapports/assistance complexe |
| 4. Surface | Découvrir, Mark, UI future |
| 5. Problème observé ou anticipé | UI générative/agentic pourrait halluciner actions, rendre dépendant du LLM; mandat fonctionnel et présente étude interdisent intégration. |
| 6. Source documentaire | T16/T25a–c/T26; rapport clôture Q03/04; 02 besoins REPORT |
| 7. Comportement actuel vérifié | Contrats intelligents historiques conservés; P42/P45 CI intelligence rouge distincte, aucun ajout. |
| 8. Comportement souhaité | Navigation et Mark fonctionnels sans IA; intelligence éventuellement enrichissante, jamais condition de base. |
| 9. Capacités existantes | Rules déterministes, projection owner, objectifs, simple recherche |
| 10. Technologies envisageables | LLM, agentic, generative UI, on-device, low-code |
| 11. Alternative plus simple | Déterministe typed/local, composants existants. |
| 12. Solution proposée | Reporter génération/personnalisation statistique et on-device, rejeter hallucination de CTA ou UI script; AI-assisted développement distinct produit. |
| 13. Justification | Utilité avant sophistication; préserver acquis sans les activer. |
| 14. Responsabilité Flutter | Étude future présentation seulement |
| 15. Compatibilité métier | Aucune vérité ni action via génération non autorisée. |
| 16. Compatibilité local-first | Fonctionnalités accessibles sans clés/provideurs. |
| 17. Stabilité ergonomique | Aucune reconfiguration arbitraire de menus. |
| 18. Accessibilité | Aide explicite et compréhensible, alternative simple toujours. |
| 19. Confidentialité | Aucune télémétrie profilage/secret d'usage vers fournisseur. |
| 20. Coût indicatif | S : conserver décisions, aucun implémentation; futurs coûts non engagés. |
| 21. Risques | Biais, hallucinations, coûts, batterie et maintenance. |
| 22. Repli | Mode déterministe permanent. |
| 23. Critères de validation (lot 11) | V01/03/10/13/14/34 ; aucune clé LLM |
| 24. Priorité | P3 différé |
| 25. Décision recommandée | Reporter / rejeter dépendance |

### D18 — Reporter décision métier, conserver UI

| Champ | Analyse |
|---|---|
| 1. ID | D18 |
| 2. Besoin utilisateur (lot 02) | PER-009/010; UX-004; DEP qualification |
| 3. Situation d'utilisation | Préparation fusion, provenance et conflits; refus Device externe |
| 4. Surface | Compte et accès |
| 5. Problème observé ou anticipé | Exécuteur Q07 réellement incomplet, six décisions métier; ce n'est pas déficit presentation à combler. |
| 6. Source documentaire | 08 F08-07/08; rapport clôture Q07 arbitrage; 02 PER-009/010 |
| 7. Comportement actuel vérifié | UI préparation/withdraw/handoff, consentements; pas fusion réelle. Security CI rouge et Android partiel. |
| 8. Comportement souhaité | Présenter exactement possibilités et états; fermer uniquement après décision propriétaire et preuve. |
| 9. Capacités existantes | Account merge preparation, session/runtime, gates existants |
| 10. Technologies envisageables | T04/T22/T23 |
| 11. Alternative plus simple | Maintenir fallback préparation et message conséquence. |
| 12. Solution proposée | Ne pas inventer transitions ni réaffectation; décision hors étude, aucun déploiement sur contrôle rouge. |
| 13. Justification | La surface ne peut masquer une capacité métier absente. |
| 14. Responsabilité Flutter | Présentation existante et lien propriétaire |
| 15. Compatibilité métier | Q07 et sécurité restent dépendances de phase fonctionnelle. |
| 16. Compatibilité local-first | Draft/consentement suivent contrat owner, pas exécution offline. |
| 17. Stabilité ergonomique | Destinations constantes, action indisponible expliquée. |
| 18. Accessibilité | Libellé de limitation clair et sortie. |
| 19. Confidentialité | Aucun transfert, données privées protégées. |
| 20. Coût indicatif | S : documentation ; coût futur métier séparé. |
| 21. Risques | Surinterprétation de consentement, fausse attestation. |
| 22. Repli | Rester en préparation, retrait, sortie; pas d'exécuteur. |
| 23. Critères de validation (lot 11) | V08/09/24/27 |
| 24. Priorité | P0 hors implémentation |
| 25. Décision recommandée | Reporter décision métier, conserver UI |


## Phase II — décisions complémentaires (propositions)

La matrice CSV commune conserve les 25 champs historiques de phase I dans un schéma étendu de 31 champs du mandat plus surface et compatibilité métier. Les 18 fiches D01–D18 ci-dessus restent historiques et non validées ; les nouvelles dimensions explicites non mesurées ne deviennent pas des faits. **Les fiches exhaustives II sont dans le [CSV canonique](10-MATRICE-DECISIONS.csv)** ; le tableau de navigation résume les mêmes entrées, pas une deuxième source de décision. Toutes les propositions II sont à revue ; l'absence de preuve n'est pas une anomalie confirmée.

| ID | Chantier / besoin | Solution | Priorité | Validation cible | Statut |
| --- | --- | --- | --- | --- | --- |
| C01 | C / NC01 ; NOW-003 ; DIS-009 | Consolider liens et alias autorisés ; rejeter palette universelle concurrente | P2 | Q2C01, V14, V22 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C02 | C / NC02 ; ME-004 ; JOU-001 | Réutiliser owner et distinguer pièce de preuve et satisfaction | P1 | Q2C02, V15, V17 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C03 | C / NC03 ; JOU-001 | Piloter reprise et présentation par sections sur owner stable | P1 | Q2C03, V15, V31 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C04 | C / NC04 ; PER-004 | Pilote champs ordinaires; exclure KYC/preuve/secret et autre acteur | P2 | Q2C04, V06,V29 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C05 | C / NC05 | Pilote seulement action réversible répétée mesurée; pas batch mandat/paiement/Access arbitraire | P3 | Q2C05,V24,V25 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C06 | C / NC06 ; NOW-002 ; NOW-004 | Conserver automation owner existante et only notifications pertinentes | P1 | Q2C06,V22,V28 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C07 | C / NC07 ; ONG-004 | Consolider message de conséquence, pas undo universel | P1 | Q2C07,V18,V19,V21 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| C08 | C / NC08 ; DIS-005 | Conserver comparaison déterministe simple ; rejeter solveur universel | P2 | Q2C08,V15,V25,V29 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B201 | B2 / NB201 ; NC03 | Qualifer reprise/choix des pièces et chaînes owner existantes; pas QR/localisation automatique | P1 | Q2B201,V14,V31 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B202 | B2 / NB202 ; PER-006 | Conserver local par défaut, reporter synchronisation universelle des brouillons | P1 | Q2B202,V07–V10,V14 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B203 | B2 / NB203 ; ONG-005 | Qualifer égalité des résultats et conflit; ajouter revision seulement si défaut reproduit et revue | P1 | Q2B203,V15–V17,V33 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B204 | B2 / NB204 ; PER-003 ; PER-006 | Coordonner avec D, tester appareil réel, ne jamais promettre remote wipe offline | P0 avant bêta (critère, pas défaut prouvé) | Q2B204,V06,V16,V17,V24 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B205 | B2 / NB205 ; DIS-009 ; NOW-003 ; ME-007 | Qualifer transitions contractuelles et refus; aucun domaine orchestration ajouté | P1 | Q2B205,V14,V16,V20,V22 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B206 | B2 / NB206 ; NC02 | Qualifier envoi et reçu; n'introduire upload résumable que besoin quantifié | P1 | Q2B206,V17,V18,V31 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| B207 | B2 / NB207 ; NB201 | Qualifier même fixture, Web/mobile, différences documentées; aucun moteur UI partagé | P2 | Q2B207,V25,V29–V30 | Proposition non validée ; lecture statique, aucun nouveau scénario exécuté. |
| P2D01 | D / ND01 ; PER-002 ; PER-003 | Conserver flow local et qualifier récupération, rendre conséquence explicite sans formulaire forcé | P1 | Q2D01 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D02 | D / ND02 ; PER-006 ; PER-008 ; UX-004 | Consolider gestion owner existante, vérifier révocation ciblée avant proposition supplémentaire | P0 | Q2D02 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D03 | D / ND03 ; PER-006 ; UX-004 ; UX-005 | Qualifier perte clé, changement de scope et transfer OEM ; définir règles de purge réversibles | P0 | Q2D03 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D04 | D / ND04 ; PER-005 ; ME-004 ; SPC-010 | Consolider contrôles d'audience et minimisation, décider retention/portabilité par owner | P1 | Q2D04 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D05 | D / ND05 ; PER-007 ; DAY-004 ; ECO-002 | Qualifier révocation/reprise/concurrence avec exacts refus | P0 | Q2D05 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D06 | D / ND06 ; JOU-014 ; ME-005 | Matrice D ; pas de moteur générique de risque ni annulation mensongère | P1 | Q2D06 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D07 | D / ND07 ; PER-002 ; PER-003 | Pilote conditionnel après domaine, politique de récupération et bibliothèque validée | P2 | Q2D07 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D08 | D / ND08 ; JOU-014 ; ME-004 | Conserver et consolider ; reporter VC externe tant que B3 non justifié | P2 | Q2D08 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| P2D09 | D / ND09 ; PER-008 ; NOT-001 ; UX-004 | Consolider qualification E ; ne pas affaiblir CI | P0 | Q2D09 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B101 | B1 / NB101 ; MK-002 ; UX-007 | Qualifier/reforcer adaptateurs existants, pas de SAAS ni AI | P1 | Q2B101 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B102 | B1 / NB102 ; MK-006 ; UX-007 ; PER-006 | Consolider résolution et tester domaines/signature/versions | P0 | Q2B102 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B103 | B1 / NB103 ; NOT-001 ; NOT-002 | Consolider notifications et canal/lock-screen ; direct reply seulement pilote conversation | P1 | Q2B103 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B104 | B1 / NB104 ; NOW-002 ; ME-005 ; UX-007 | Consolider snapshot et clear ; afficher vrai calme seulement s'il est établi ; aucune DB métier ambiante | P1 | Q2B104 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B105 | B1 / NB105 ; MK-001 ; UX-007 | Piloter 1-2 entrées statiques non sensibles ; pas de dynamic historique ni tile pour ouvrir | P2 | Q2B105 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B106 | B1 / NB106 ; UX-006 ; UX-007 | Consolider respect OS, ne pas créer autre moteur de navigation | P1 | Q2B106 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B107 | B1 / NB107 ; DAY-003 ; DAY-007 | Reporter ; petit pilote seulement si suivi réel documenté et budgets E | P3 | Q2B107 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| B108 | B1 / NB108 ; UX-007 ; UX-008 | Reporter NFC/iOS/tiles ; rejeter tile simple lanceur | P3 | Q2B108 | Proposition phase II ; validation humaine non donnée ; aucune implémentation. |
| E01 | E / NE01 ; PER-001 ; UX-001 | Tracer phases, séparer seulement bootstrap facultatif prouvé coûteux du chemin utile, sécuriser l'ingress unique. | P1 | Q2E01, réutiliser V01–V03 et V09 ; 30 départs par classe ; refus attendu. | Proposition documentaire non validée, non exécutée |
| E02 | E / NE02 ; UX-003 ; UX-006 ; SPC-013 | Profil UI/raster/mémoire, extraire seulement hot path ; garder moteur. | P1 | Q2E02 et V29/V30/V33 ; latence frame et mémoire classées. | Proposition documentaire non validée, non exécutée |
| E03 | E / NE03 ; UX-002 ; UX-004 ; TALK-004 | Budget global par motif, priorité mutation sensible + racines, reprise du delta, conserver authority/scope. | P0/P1 | Q2E03, V05/V06/V16/V18/V21/V22; compteur fake transport + matériel. | Proposition documentaire non validée, non exécutée |
| E04 | E / NE04 ; ME-004 ; MK-002 ; UX-007 | Budget octets/stockage et vérification metadata+compteur; prioriser preview, annuler, ne pas auto-delete original. | P0/P1 | Q2E04 avec V13/V17/V31, faible disque et coupure. | Proposition documentaire non validée, non exécutée |
| E05 | E / NE05 ; NOT-001 ; NOT-002 ; TALK-004 | Borner tâches par scope/capacité ; vérifier arrêt old runtime ; split/retard seulement opérations légitimes. | P1 | Q2E05 avec V06/V21/V22, réel Android Doze. | Proposition documentaire non validée, non exécutée |
| E06 | E / NE06 ; DIS-002 ; SPC-011 ; UX-002 | Recette tailles réalistes et charge 1/10/30 ; corriger N+1/payload prouvé au owner. | P1 | Q2E06, V12/V15/V19/V25, données synthétiques. | Proposition documentaire non validée, non exécutée |
| E07 | E / NE07 ; PER-006 ; UX-005 | Tester N-1/N, reprise et crash/pression durant migration, comparer données/outbox sans exposer contenu. | P0 | Q2E07, V07–V09/V31, Android install N-1 et upgrade réel. | Proposition documentaire non validée, non exécutée |
| E08 | E / NE08 ; UX-006 ; UX-008 ; ONG-003 | Conserver repères, fix overflow et labels prouvés ; localisation par parcours, QA date timezone. | P0/P1 | Q2E08, V29/V30; FR/EN, timezone, text x2, TalkBack. | Proposition documentaire non validée, non exécutée |
| E09 | E / NE09 ; UX-004 ; UX-008 | Baseline tests et inventory des tests sélection/exécution ; gate exact et blocages explicites ; pas de rerun aveugle. | P0 | Q2E09, V34 et gates P47. Tous requis réussis au SHA release, sinon blocker. | Proposition documentaire non validée, non exécutée |
| E10 | E / NE10 ; PER-008 ; UX-004 | Allowlist dès collecte et redaction événement complet, TTL/quota borné; export explicite et test canari; reporter OTel multi-service. | P0/P1 | Q2E10 : canaris synthétiques, transport fictif et Sentry absent; 0 donnée interdite. | Proposition documentaire non validée, non exécutée |
