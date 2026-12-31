# Suivi consolidé des deux recettes Samsung

Mandat du 31 décembre 2026 à 20 h 54, PR #522. Le [registre 01](REGISTRE-ANOMALIES.md) et le [registre 02](REGISTRE-ANOMALIES-02.md) demeurent intacts. La [matrice commune (CSV)](MATRICE-SUIVI-DEUX-RECETTES.csv) prolonge la [couverture personnelle PP01–40](MATRICE-SUIVI-PP01-40.md) sans lui substituer une nouvelle nomenclature.

## Référence et dénombrement

HEAD d'ouverture de cette consolidation : `0fe006dd82633233cacc57aef54bebc942d565f8`. Main : `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Le dernier SHA qualifié applicativement est `0a205cd7bbc8f1f9b9a7d29c3c3648f183fc00dc` : 4 699 collectés Django dont 101 ignorés, 216/216 PostgreSQL Conversations, six partitions PostgreSQL vertes, 178 scénarios Web réussis (+2 ignorés), 18/19 workflows verts. Pillow reste non résolu ; aucune dérogation, aucun déploiement.

513 lignes de suivi (246 registre 01, 267 registre 02), après expansion des plages/références groupées explicites. Il s'agit de **références documentaires**, pas de 513 bugs : les alias et observations répétées entre campagnes sont conservés, ainsi que les observations positives ou non démontrées. Les références PP-01–05 du registre 01 concernent la présentation de personnes et ne sont pas les mêmes identifiants que les PP-01–40 du document autonome. CONV-01–21 et NOW-12–13 non établies dans la collecte ne sont pas inventées. Les sections non numérotées et les critères de recette des deux registres restent obligatoires ; le CSV contient des extraits courts et le chemin/ligne exact du constat complet.

État d'ouverture : 492 à examiner ; 6 références de recherche confirmées par inspection du code (une famille de cause) ; 13 partiellement corrigées d'après les preuves historiques ; 1 en attente de recette physique (A-01, cause reproduite et correctif présent) ; 1 reportée explicitement (NOW-16, pertinence avancée). Ces états ne constituent pas une revalidation des 513 références. Une cellule vide signifie non établi, pas conforme. HEAD d'audit renseigné uniquement là où un constat ou rapprochement initial existe.

## Tranches de correction

Les tranches correspondent aux lots existants, non à un nouveau programme : Now/Découvrir (M31–M34), En cours/Métier et Jour J/Live (M10), Mark (M41), conversations/relations (M10), Moi/Nous (M10), transverses (M21–M29). Audit préalable par identifiant ; les fichiers réellement modifiés, SHA, tests et observations sont ensuite inscrits dans la matrice. L'intégrateur qualifie chaque candidat sur sa base exacte, puis réconcilie les chemins, en conservant les contrats Profile/Space et les huit archétypes.

Priorités concrètes ouvertes :
- Recherche Now : le code `mobile/lib/features/now/now_screen.dart` au HEAD arrête la continuation pendant le filtrage et filtre les situations acquises ; le complément ciblé automatique même avec un résultat local n'est pas établi (TR-R04/05/07, NOW-R47/48/49).
- Jour J / Live : le registre 02 documente des représentations techniques ; confirmer les chemins propriétaires et remplacer les dumps par des faits compréhensibles, sans inventer de progression.
- Conversations : vérifier le parcours de création Web et le doublon panneau/page, même si les tests de domaine sont verts.
- Mark : qualifier la destination/action déterministe et les clarifications utiles selon le contexte, sans IA.
- Gouvernance, acteurs, sécurité et stabilité : préserver autorités, données et preuves anciennes ; aucun changement réel de données de recette, aucune fusion de compte réel.
- Design : corriger les causes communes, reproduire en petits écrans, thèmes clair/sombre et grands caractères. L'appareil Samsung reste une recette distincte.

Pour toute nouvelle correction, la matrice doit distinguer constat utilisateur, cause vérifiée, qualification statique, tests effectivement exécutés, résultat physique et limites. Les preuves historiques [convergence 01](CONVERGENCE-2026-12-31.md), [convergence 02](CONVERGENCE-2026-12-31-02.md), [revue Flutter A/B](REVUE-FLUTTER-A-B-PP36-PP39.md) et [acquisition Now](NOW-ACQUISITION-COUVERTURE-PERFORMANCE.md) sont réutilisées avec leur SHA propre.

Cette ouverture est documentaire, sans nouvelle certification ; les corrections applicatives sont engagées dans les tranches indépendantes. Aucun changement main, déploiement ou Platform #539.


## Première convergence locale — 31 décembre, 21 h 20 CAT

Référence d'intégration attendue : le commit contenant cette section, construit sur le HEAD documentaire `0c1e126c86a42eae0a238dacb8807139b0990ceb` et le code de base exact `0fe006dd82633233cacc57aef54bebc942d565f8`. Sept tranches applicatives réconciliées sans chevauchement de chemins ; 58 chemins applicatifs/tests, sept rapports, deux ajustements de lint (Mark et Occurrence à l'intégration) ; aucun changement de workflow, contrat propriétaire, modèle, migration ou dépendance.

| Tranche / preuve | Candidat source détaché | Résultat et limite |
|---|---|---|
| [Now/Découvrir](AUDIT-NOW-DECOUVRIR-DEUX-RECETTES.md) | b16c1c10ee1207f3d35afc4b02562c19b216e5e7 | Recherche ciblée owner par intitulé automatique même si résultat local ; autres champs/producteurs, filtre-only Jour J/Live et Web encore ouverts. |
| [Conversations](CONVERSATIONS-RECETTES-01-02-REVISION.md) | 996201e583315c7395cb466f48b799206e03f535 | Nouvelle conversation Web, consentement/demande, panneau redondant retiré. Flutter nouveau fil et ancrage exact à poursuivre. |
| [Journey/Métier](AUDIT-RECETTES-JOURNEY-METIER-20261231.md) | 5f8159a3a79a8d36974b6d116c2c8e9298177c24 + audit 0e02c64e464814091fa12844a5089512b7f1a66a | Mes étapes, Ma file, Ma préparation et Live : faits présentés au lieu de dump ; vrais états et owner actions maintenus. Autres écarts Métier/Dossier/Projet, visuel global et terrain ouverts. |
| [Mark](MARK-AUDIT-DEUX-RECETTES.md) | c7c6b4c794f11ad6efb29a04386dd820fb501568 | Intentions déterministes de création/collections, clarification, scope/identité. Isolation brouillon par perspective, filtres précis et recette réelle à compléter. |
| [Moi/Nous](AUDIT-MOI-NOUS-PILOTER-2026-12-31.md) | 72abf935948e4c6d442e4a156e1419532a07d50b | Piloter, historique, connexions, enregistrements/suivis, labels abonnement ; gouvernance et couverture ressources/Trust/Appuis à approfondir. |
| [Socle transversal](AUDIT-DEUX-RECETTES-TRANSVERSAL.md) | 4b1ccf99a2e87057979c4547b795029efc72e8a3 | État vide neutre, récupération et squelette en hauteur bornée, RED/GREEN sur défauts reproduits. Double header et navigation à traiter. |
| [Comptes](AUDIT-DEUX-RECETTES-COMPTES.md) | 2b9d828acb021d2448581ab900a00ea4667fd3bf | Initiales du nom, compte actif, conditions utiles, liste compacte et erreur locale distincte de vrai vide. Session/stockage propriétaires inchangés. |

**Qualification réelle sur les fichiers combinés :** Flutter 3.47.3 / Dart 3.13.3 officiels, `pub get --enforce-lockfile` et build_runner réussis ; format canonique 713 fichiers, zéro écart ; analyse sans anomalie. **372/372 Flutter** dans 43 fichiers ciblés (Now/Discovery, Journey, Mark, comptes et navigation/reprise, Moi/Nous et composants transverses), 58 s de corps de tests ; zéro échec/skip. Les suites antérieures de 21, 69, 79, 320 et 52 étaient des étapes/rejeux chevauchants et ne s'additionnent pas. Première tentative compile bloquée par les fichiers générés ignorés absents dans l'archive, réglée par le codegen canonique. Quatre lints des candidats Mark/Occurrence ont été corrigés avant le passage final.

**Django SQLite**, migrations normales sur base de test synthétique neuve, aucune donnée réelle : `manage.py check` PASS, `makemigrations --check --dry-run` aucune dérive ; **108/108** tests, 15,266 s hors création/migrations, zéro échec/ignoré, base de test détruite. Modules : core.test_now_targeted_search, core.test_now_continuation, core.test_now_m31_backend, core.test_now_acquisition_performance, core.test_z7_mark_api, organizations.test_mark_mature_contract, organizations.test_ws5_space_day_of_live_scanner_mark_web, conversations.test_start_web, conversations.test_j5_contact_routes, conversations.test_participation_inbox, organizations.test_ws4_space_web, objectives.test_dossier_actor_context, authorization.test_dossier_scope. Budgets Now 32 SQL première page 10/50/100, 24 SQL continuation 50/100, 90 étapes admises. `npm run build` réussi, 10 bundles SHA256 identiques à la base. PostgreSQL/CI et E2E réel de cette convergence restent à exécuter ; pas de recette Samsung ni de nouvelle distribution Firebase.

Les 513 références ont désormais un rapprochement de sources dans le CSV, mais ne sont **pas toutes qualifiées ni reproduites** : 17 en attente de recette physique, 140 à examiner, 29 confirmées, 326 partiellement corrigées/éprouvées, 1 reportée avec justification. Ces catégories dénombrent des lignes/alias, pas des défauts uniques. Les corrections de la tranche ne justifient aucune clôture globale. Reprendre les causes restantes en parallèle, en particulier les parcours Space, recherche complète, Flutter Conversations, autorité et sécurité, et la qualification physique. Le [plan directeur, §10](../../ux/makolo-2027/implementation/README.md) est mis à jour selon le mandat ratifié à 21 h 18 : MC-1 à MC-4 au-delà de R7 bêta ; toutes les réalisations convergent vers #522, aucun ancien chantier déjà absorbé n'est rouvert. Aucun merge main ni production sans accord.

## Deuxième convergence candidate — 31 décembre 2026, soirée

Base exacte `fcf7b2af2f3911815c5b46210073c7c258a6c0f7` ; aucune modification de main, aucun déploiement, aucun APK supplémentaire. Les candidats d'origine sont conservés et identifiables. Le tableau distingue leur qualification propre de la preuve sur l'union. Les 513 lignes sources sont conservées ; 18 lignes de suivi mises à jour (27 en attente de recette physique, 139 à examiner, 322 partielles, 24 confirmées, 1 reportée). Une ligne « en attente de recette physique » n'est pas une réception utilisateur. Les observations groupées non complètement qualifiées restent ouvertes.

| Candidat source | Correction ciblée | Preuve propre |
|---|---|---|
| `99ae9b19acdac0c6799c1cd09b29a69c95ee8c4d` | A-04 en-tête Moi en profondeur | 62/62 Flutter, RED reproduit |
| `c85c172e5b5c5402061e2d9a6789b9583558500d` | CONV-56 durée de vie contrôleur invitation | 39/39 Flutter, RED reproduit |
| `e995ebdf447af5b3c66974f98f333946e43811bf` | Dossier, porteur Moi/Nous, cohérence et libellés | [preuve](PREUVE-DOSSIER-PORTEUR-20261231.md), reprise ciblée union |
| `660591ff76d70467594023a050ea52037af684ba` | Mark isolation brouillons/reçus | 90/90 Flutter |
| `a831e35f6430808e98012370ceb777b6e797d709` | En-tête pilote commun | 40/40 Flutter |
| `6af470e0e67aabb707a97e998f01a582380d6f7a` | Now recherche ciblée et filtres rapides | 38/38 SQLite, 62/62 Flutter |
| `f016d4610af3638113bab4b548c39029be7a249f` | Métier profondeur, retour et titre | Trois parcours de régression exécutés en union ; deux lints test corrigés |
| `676e6311365021364270962a9787c4b5ab535dfa` | CONV-B/R01 contact Web/mobile owner commun | 11/11 SQLite, 37/37 Flutter |
| `a8e193c2568013dc6a97b18b6e07d46ae3022f07` | Q07 consultation du patrimoine personnel, sans transfert | 32/32 SQLite exécutés, 2 cas PG concurrentiels non exécutés |
| `89a77dca671a8be87fe3b5f96b51317cb898c9d5` | Découvrir recherche compacte, texte agrandi | 90/90 Flutter, RED reproduit |
| `76cc61d72a45eb49d53363b3b35e207cb17fafc0` | Test en-tête + recherche combinés à 360×800 | 46/46 Flutter |
| `55c1e5802ca94514c12609b219f96a9465a454c3` | Revue sélective #536 | [rapport](PR536-CONTRE-VERIFICATION-SCANNER-QR.md) ; aucun ancien code réintroduit |

### Réexécution sur union

60 chemins initialement distincts, tous les blobs récupérés et vérifiés contre les identifiants Git, puis un rapport et le test combiné de header ajoutés/remplacés ; correction limitée à deux avertissements de style dans le test de profondeur Métier. Sur la copie locale, Flutter 3.47.3 / Dart 3.13.3 : **38/38** tests ciblés sur huit fichiers (header, Discovery, Métier, Now, contact, Dossier, Mark actor et reçu). Après amélioration du test header et correction de lint : **6/6** tests rejoués (header, Métier, Discovery), non cumulables ; format 722 fichiers, zéro changement ; analyse complète sans anomalie. L'essai antérieur interrompu lors du chargement `guest_router_test.dart` n'est pas comptabilisé. Les avertissements ponctuels de base SQLite simulée dans les tests Flutter ne sont pas des tests PostgreSQL réels.

Django : nouvelles base et migrations SQLite, **31/31** sur les labels `core.test_now_targeted_search organizations.test_space_now_domain_signals conversations.test_contact_start_api accounts.test_account_merge_preparation` ; check et contrôle de dérive de migrations réussis. Cette union n'a pas été qualifiée PostgreSQL ni navigateur ; aucune recette Samsung. CI de la base `fcf7b2a` au dernier contrôle : 17 succès, 1 CI générale active, 1 contrôle supply chain rouge (Pillow, suivi séparément). Ne pas attribuer ces CI au candidat. Aucune annulation de CI utile. La poursuite de Now, la qualification Space, le véritable exécuteur Q07 et les autres références des deux registres demeurent à traiter selon les contrats.

## Troisième convergence candidate — 31 décembre 2026, soirée (2)

Référence locale qualifiée : `ce7f77a1d147fa3090d1edb2b5a4d280fd9f6b62`, parent `3b97b11903d268158543d9c1e28bee90af9ca70e`. 36 chemins réconciliés, 5 004/5 004 blobs Git distants vérifiés, aucun changement de domaine hors périmètre ni déploiement. Onze documents historiques différaient ou manquaient dans la copie locale ; ils sont préservés exactement dans l'arbre distant. Les sources et tests de l'union étaient exacts. Le CSV conserve 513 références (11 mises à jour supplémentaires : 33 en attente de recette physique, 133 à examiner, 322 partiellement corrigées, 24 confirmées, 1 reportée).

- **A-20 et A-21** : menu de partage commun, distinction explicite entre opportunité publique et démarche privée. Candidats 62a7baa et d977e53. [Partage](AUDIT-DEUX-RECETTES-PARTAGE.md), [contexte](AUDIT-DEUX-RECETTES-PARTAGE-CONTEXTE.md).
- **Mark A-26/A-27 et SP-MARK-14** : expressions plurielles personnelles et collectives déterministes, collections réellement disponibles, perspective et mandat exacts, révocation ; pas de sélection forcée, aucune autorité créée. Candidats 4cb85b5 puis c46a9e6. [Audit Mark](MARK-AUDIT-DEUX-RECETTES.md). Les autres intentions, critères temporels précis et recette physique restent ouverts.
- **CONV-41, CONV-37/38** : accès direct à l'annuaire des échanges et au Point via sheet canonique, cache scoped et révocation, nom du document préservé et retour unique. Candidats 25d2bab et 2bbd81e. [Échanges](CONV-41-ANNUAIRE-ECHANGES-MOBILE.md), [lecteur et export](CONV-37-38-EXPORT-LECTEUR.md). Aucune opération Android réelle, aucune validation Samsung.
- **M26 contraste et Reconnaissance** : thème commun actions sombres 1,86–2,41:1 → 6,81–8,85:1, focus 2,25→8,24, CTA marque 7,40 inchangé; débordements d'Appuis jusqu'à 435 px corrigés par reflow, droits préservés. Candidats 637af4a et 46d931e. [Contraste](AUDIT-DEUX-RECETTES-CONTRASTE-ACTIONS.md), [Appuis](AUDIT-DEUX-RECETTES-APPUIS-RECONNAISSANCE.md).
- **Q07** : lien propriétaire vers Mes démarches et prévisualisation Sharing, strictement entre consentements et contexte de compte; aucun transfert ni partage automatiques, aucun exécuteur de fusion. Candidat 6694139, [rapport](../../implementation/functional-completion-2026-12-28/Q07/JOURNEY-PREVIEW-HANDOFF.md).

**Qualification effectivement exécutée de l'union** : 140/140 Flutter ciblés sur treize fichiers, exécution séquentielle en 27 s ; 127/127 Django SQLite sur base synthétique, 20,143 s hors migrations. Analyse et format 19/19 sans anomalie/changement, check Django et contrôle de dérive migrations réussis. Une suite Flutter élargie interrompue après 193 réussites affichées et un échec environnemental de compilateur lors d'une tentative parallèle sont exclus du décompte. Ces résultats ne sont pas cumulables avec ceux des tranches individuelles. PostgreSQL, CI et Samsung non exécutés sur ce SHA. Aucun de ces constats ne ferme la totalité des deux registres ou des huit archétypes. La ref #522 reste inchangée au moment de ce candidat tant que la CI générale de fcf7b2a continue ; contrôle supply chain Pillow distinct, aucune dérogation.

## Quatrième convergence candidate — 31 décembre 2026, fin de soirée

Union code `4ec4ae84f43523545ba8cfe1fa4cf76607c0e698`, parent `f51a8b72f49bda2fd483c2a657f8d72f6f2a6299` ; [preuve d'union](PREUVE-UNION-Q07-CONV-NOW-20261231.md) sur `37479ec44a141cc9b74989aa6034812d937ac311`. 24 chemins réconciliés sans collision, 3 262/3 262 blobs backend locaux vérifiés. La matrice conserve 513 références, quatre lignes supplémentaires actualisées : 36 en attente de recette physique, 133 à examiner, 320 partielles, 23 confirmées, 1 reportée. Aucun registre d'origine modifié.

- Q07 v14 (`988981fec7de8dbd2d522c0f99bba187a27f55b1`) : conserver l'acteur historique du ledger Recognition, sans transfert de compte/solde/droit/autorité. Version et hash distincts de v13, confirmations historiques préservées et non rejouables, registre strict sans classification manquante. 135/135 exécutés, 10 ignorés lors de la reprise SQLite propre. Cinq portes de fermeture Q07 restent ouvertes ; aucun exécuteur de fusion synthétisé ou aucun compte réel modifié.
- CONV-34/35 (`81f0912e10aa5b4fdfb355b3eef37205b7a16a27`) : résultat de recherche dédié et non dupliqué, sélection retrouve le message en contexte via le propriétaire, retour et effacement. 43/43 Flutter ciblés sur candidat original, analyse conforme ; suite large interrompue non comptabilisée. [Preuve](CONV-34-35-RECHERCHE-ECHANGE.md).
- CONV-R05/NOW-R34 (`477ba7d3097cacaa9df49f95d6255663280a6754`) : Now adresse le Point exact de la Conversation via projection propriétaire ; lien legacy sans focus conservé, aucun nouveau droit, pas d'admission Space inventée. 27/27 SQLite et 17/17 tests présentation Web, 82 Flutter distincts réussis sur candidat original. [Preuve](CONV-R05-NOW-POINT-EXACT.md).

**Qualification exécutée sur l'union code** : 250 tests nominaux, **238/238 exécutés réussis, 12 ignorés**, SQLite synthétique, zéro erreur/échec, 40,415 s hors migrations. Budgets Now 32 requêtes initiales / 24 continuation sur jeux 50/100, 90 situations admises, token maximum 1 996 octets. Les suites candidates Flutter sont qualifiées séparément ; **Flutter sur cette union non rejoué** après perte du SDK local ; PostgreSQL, CI, navigateur et Samsung non exécutés sur cette référence. Les résultats des différentes unions ne sont pas additionnés. Le registre canonique de clôture produit MC1–MC4 reçoit en outre un delta documentaire ciblé : récupération couplée DB/médias privés, mise à niveau même ID/signer/version, critères et limites. Cette documentation n'établit aucun test physique ni aucune permission de déploiement.
