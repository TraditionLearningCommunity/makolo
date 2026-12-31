# Audit de rapprochement — En cours, Métier, Activity, Journey, Dossiers/Projets, Jour J / Live

Référence analysée : `0fe006dd82633233cacc57aef54bebc942d565f8` (#522). Les deux registres originaux, la matrice PP01–40 et les contrats Journey, Ongoing, Jour J / Live ont été rapprochés des sources du candidat courant. Les chemins d'implémentation majeurs ci-dessous ont été contrôlés par Git blob du HEAD contre l'archive source. Aucun changement applicatif n'est apporté par cette note. Les constats statiques ne représentent ni une exécution, ni une nouvelle recette Samsung. On ne présume pas l'absence d'une capacité métier à partir d'une capture, et on ne marque aucun ID « validé » faute de recette physique.

## Références de lecture

Chemins relatifs à la racine du dépôt, lignes au SHA analysé. Les alias permettent de garder les lignes du tableau lisibles.

- O: `mobile/lib/features/ongoing/ongoing_screen.dart`; OC: `mobile/lib/features/ongoing/ongoing_calendar_screen.dart`.
- J: `mobile/lib/features/journey/journey_detail_screen.dart`; JT: `mobile/lib/features/journey/journey_time_presentation.dart`.
- MO: `mobile/lib/features/continuity/objective_organizer_screen.dart`; MOD: `mobile/lib/features/continuity/objective_organizer_data.dart`; MOR: `mobile/lib/features/continuity/objective_repository.dart`; MOC: `mobile/lib/features/continuity/objective_create_screen.dart`.
- D: `mobile/lib/features/continuity/dossier_workspace_screen.dart`; DP: `mobile/lib/features/continuity/dossier_people_screen.dart`; DS: `objectives/dossier_workspace.py`.
- P: `mobile/lib/features/continuity/project_workspace_screen.dart`; PI: `mobile/lib/features/continuity/project_invite_sheet.dart`; PA: `objectives/project_api.py`.
- DA: `mobile/lib/features/discovery/discovery_screens.dart`; SAVE: `mobile/lib/features/me/me_saved_screen.dart`.
- SW: `mobile/lib/features/space/space_work_surface.dart`; SC: `mobile/lib/features/space/space_work_collection_screen.dart`; SD: `mobile/lib/features/continuity/space_retrieval_owner_screen.dart`; SA: `mobile/lib/features/space/space_work_owner_actions.dart`.
- OD: `mobile/lib/features/occurrence/occurrence_owner_depth_screen.dart`; OE: `mobile/lib/features/occurrence/occurrence_experience_content.dart`; OS: `mobile/lib/features/occurrence/occurrence_scanner_screen.dart`.
- Contrats : `docs/architecture/ux-ongoing.md`, `docs/ux/journey-n3-specification-implementation-2027-pr522.md`, `docs/ux/makolo-mes-demarches-projets-dossiers-journeys-experience.md`, `docs/ux/Makolo_Contrat_Jour_J_et_Makolo_Live_Gele_2026-10-07.md`, `docs/ux/Makolo_Contrat_Jour_J_et_Makolo_Live_Gele_Implementation_API_v1_2026-10-08.md`, `docs/ux/Makolo_Jour_J_et_Live_Contrat_Cible_Mature_Unifie_2026-11-09.md`, blueprint et runbook.
- Preuves historiques : [matrice PP](MATRICE-SUIVI-PP01-40.md), PP01–03 personnel (création/lecture, limites publication/verticales), PP04–05 dates/Jour J, PP06/09 Scanner, PP18–20 transitions/objectif, PP21–24 temporalité, [qualification Flutter PR540](QUALIFICATION-FLUTTER-PR540.md). Les fichiers de tests cités ci-après indiquent une couverture explicite existante, non un nouveau résultat de test.

Légende : **Confirmée** = code reproduit le constat textuel ou l'écart structurel ; **Partiellement corrigée** = un mécanisme pertinent est avéré mais le parcours reste incomplet ; **À examiner** = la preuve statique ne décide pas le comportement réel ; **En attente de recette physique** = acquis/hypothèses suffisamment matérialisés par code et preuve précédente, sans nouvelle certification. La colonne « suite » inclut les besoins d'appareil. Toutes les observations constituent des lignes distinctes même quand une correction commune peut couvrir plusieurs IDs.

## Registre 1 — activité, continuité, calendrier

| ID | État proposé | Constat et preuve au SHA étudié | Suite |
|---|---|---|---|
| ACT-01 | Partiellement corrigée | SAVE 374–416 ouvre l'Activity par ID ; DA 2649 et 2850–2927 séparent Activity, dates et Occurrence, avec accès détail. PP01–05. | Vérifier parcours depuis Enregistrements, Découvrir et Space sur mêmes entités ; préserver profondeur utile et actions owner ; Samsung. |
| ACT-02 | À examiner | DA 2897–2924 affiche état et temporalité distincts de la projection de chaque Occurrence. JT 63–83 compare date civile selon fuseau ; PP04–05 datation. | Refaire cas exact novembre / janvier sur fixture de dates passées/futures ; ne pas déduire l'observation d'un événement de sa date prévue. |
| ACT-03 | Partiellement corrigée | DA 2853–2865 distingue état et disponibilité ; modalités d'Occurrence 2877–2927. DA 2935–2946 affiche limitation de projection sans continuation à cet endroit. | Vérifier autorisations/capacités, dates utiles, parcours concret et continuation de dates ; ne jamais assimiler publication à disponibilité. |
| ACT-04 | Confirmée | DA 2850 affiche résumé non vide sans comparaison sémantique avec titre ; actualisation disponible vers 2815 et cartes génériques 2893+. | Composition sobre, média légitime, déduplication title/résumé, actualisation passive si possible ; recette visuelle. |
| REV-034 | Partiellement corrigée | O 1170–1199 déduplique faits, 1400–1427 propose aperçu et actions génériques encore possibles ; `ongoing_screen_test.dart` tests N1 action réelle et action calme 244–300. | Contrôler nom de l'action owner et sens de « De votre côté » ; chemin direct, média et partage A-21 ; Samsung. |
| REV-035 | Partiellement corrigée | J 565–582 assemble le détail ; 617–645 objectif de demande encore affiché séparément ; 1718–1840 groupes Readiness/Requirement distincts, avec suppression première redondance de blocage/attente. | Recette des parcours réels de préparation, historique et accès ; ne pas dédupliquer des ressources homonymes. Revoir REV-J01/02. |
| REV-036 | Partiellement corrigée | OC 14–42 tri à venir puis passé récent, 150–188 sépare tri/filtre dates ; `ongoing_screen_test.dart:128` prévoit vérification de l'ordre. PP21 calendrier owner. | Vérifier significativité des faits TEMPORAL_FACTS, cas toutes dates passées, chevauchements et fuseau ; appareil. |

## Registre 1 — Mes démarches

| ID | État proposé | Constat et preuve | Suite |
|---|---|---|---|
| MD-01 | Partiellement corrigée | MO 150–264 lit collection et source scoped, acquisition première page ; 1061–1115 distingue aucune première page/chargement/erreur. | Reproduire sur les deux comptes avec base synthétique équivalente et volumes différents ; mesurer cause, aucune preuve que l'ancien compte soit réparé. |
| MD-02 | Partiellement corrigée | MOR 113–173 pages d'organizer avec limite, offset, clé personnelle/Space ; `objectives/organizer.py:23–51` pagination ; MOD 246–291 rassemble pages d'une même acquisition avec identité. | Mesures SQL, HTTP, parse/rendu, 0/73/100+ éléments et transitions d'acteur ; tests de pagination existants à rejouer. |
| MD-03 | Partiellement corrigée | MO 1082–1102 distingue indisponibilité owner, not_found et erreur et réserve la phrase réseau au booléen offline. | Vérifier signification réelle de offline (ne pas attribuer 5xx au réseau), absence de messages inutiles sur données locales utilisables. |
| MD-04 | Partiellement corrigée | MOC 109–159 dates optionnelles/choix + 177–230 brouillon restauré + 341–444 effacement et création owner. `objective_creation_draft_test.dart:89,122,166,202,243,363` reprise, non-rejeu, isolation. | Valider champs et date fin/début, keyboard, confirmation et parcours Samsung. |
| MD-05 | Partiellement corrigée | `project_invitations_screen.dart:34–63,110–123` distingue collection jamais acquise et liste obtenue vide, mais garde ancienne liste si nouvelle lecture échoue ; PP20 atteste invitation scoped, pas droits implicites. | Cas invitation collection jamais chargée / chargée vide / invitation en attente / acceptée, deux comptes. |
| MD-06 | Confirmée | MOD 221–226 conserve littéralement « Et 1 autre dossier chargé » ; MO 1187–1210 cartes. | Compteurs fidèles à couverture sans jargon ; compacter et éviter doublons. |
| MD-07 | À examiner | MO 1211–1214 liste plate partage les entrées et _row ; affichage en mode liste. | Mesurer densité visuelle, hauteur / titres longs / accessibilité, sans perte type-parent-état. |
| MD-08 | Partiellement corrigée | MOD 112–176 construit arbre par IDs, lien primaire stable et liens additionnels conservés, racines lorsque parent non acquis. MO 1215–1222 arbre. `objective_organizer_data_test.dart:180,233,242`. | Navigation physique, plusieurs dossiers liés, parent partiel et tri contextualisé. |
| MD-09 | Partiellement corrigée | MO 174–207 préserve recherche et mode en stockage ; 1145–1222 les trois modes consomment mêmes entrées ; PP39 et `objective_organizer_view_modes_test.dart`. | Tester absence de re-fetch à changement de mode, position/tri/acquisition sur téléphone. |
| MD-10 | À examiner | MOD 48 état humanisé séparément de dates ; PP19/21 cycle et temporalité. | Retrouver fixture et fait owner exact de l'entité du 30 janvier, pas d'auto-annulation selon date future. |
| MD-11 | À examiner | MO 502–667 composition du filtre, reset/tri et sheet. | Qualifier superpositions, actions appliquer/effacer, lecteur écran et petits écrans ; pas de nouvelle navigation. |
| MD-12 | Partiellement corrigée | MOD 48+ état lifecycle ; D 1343–1366 et P 815–817 respectent Readiness distincte ; PRO-09 complément. | Vérifier dimensions outcome/situation/lifecycle avec owners, maintenir transitions autorisées ; pas d'enum exclusive universelle. |
| MD-13 | Partiellement corrigée | MO 394–398 tri selon date/nom ; 630–667 sélecteurs ; 966 maintien du chemin arbre lors filtre ; MOD 112–176 structure par ID. | Date nulle, facettes combinées et ergonomie tri/filtre à rejouer. |

## Registre 1 — Démarche, Dossier, Projet

| ID | État proposé | Constat et preuve | Suite |
|---|---|---|---|
| DEM-01 | Partiellement corrigée | J 565–582 détail Journey autonome et callbacks Activity/Occurrence/DayOf/Live ; O 1427 ouverture depuis En cours. | Vérifier provenance et contexte continuité depuis trois destinations, préserver composants utiles sans duplication. |
| DEM-02 | À examiner | J 615+ demande distincte du statut ; JT 48–83 dates civiles avec fuseau owner. | Cas billet Canada et plage horaire, désambiguïser année, état vs situation. |
| DEM-03 | Partiellement corrigée | J 1718–1840 sépare Requirement et readiness ; PP16–17 mécanismes owner et preuve ≠ satisfaction. | Rejouer l'exemple « 1 point vérifié » ; une phrase d'état n'est pas un Requirement ni une preuve. |
| DEM-04 | À examiner P0 | J 1953–1991 tuile ne contient pas de cast bool→double direct ; correction de borne de scroll MAKOLO-19 distincte. Source exacte du cast restant inconnue. | Capturer trace et fixture, qualifier parsing des ressources et rendu aperçu réel, ne pas considérer écran rouge clos sans repro ni Samsung. |
| DEM-05 | Partiellement corrigée | J 787–854 aperçu de ressources conditionnel, lien owner si aperçu vide, tuile 1953+ lecture du détail. | Tester les mêmes quatre ressources avec aperçu + écran dédié ; conserver données/identités et aucun faux vide. |
| DEM-06 | Partiellement corrigée | J 817–854 carrousel hauteur 120 / quatre tuiles max de l'aperçu et bouton global ; J 1953–1991 icône selon type, même callback de collection. | Afficher gestes contextuels appropriés à chaque document, titre, contenu ; test physique densité et types. |
| DEM-07 | À examiner | J 1953–1991 bordures, grandes icônes et hiérarchie actuelles. | Revue réelle clair/sombre et accessibilité ; appréciation visuelle non déduite du code. |
| DOS-01 | Partiellement corrigée | D 781–797 action compacte 36dp et 847–865 entête attachée à ses vues ; `dossier_compact_layout_test.dart:9,88`. | Samsung et zones tactiles, petits écrans, textes agrandis. |
| DOS-02 | Partiellement corrigée | D 199–204 watch detail+source, 1364–1366 couverture explicite, 1459–1465 distingue incomplet et vide ; `dossier_2027_overview_test.dart:113`. | Vérifier chargement section par section ; message sous données partielles reste technique. |
| DOS-03 | Confirmée | D 1036 porteur + 1193–1212 preview assignments/mandates ; DS 199–212 compose people_preview sans owner ; DP 201–216 affiche simultanément owner et « Aucune personne visible » si deux listes vides. | Distinguer porteur et collaborateurs (pas de faux droits), afficher Moi via profil self ; aligner D et DP, tests owner/absence de collègue. |
| DOS-04 | Partiellement corrigée | D 1343–1351 reprend action readiness et 1371–1399 ouvre vrai Journey ID ; 1437–1453 filtre compteurs. | Vérifier répétition des libellés et action owner, scénario Samsung. |
| DOS-05 | En attente de recette physique | D 800–844 menu conditionné aux capacités explicites edit/dependency/project/lifecycle ; PP20 historique lien/révocation sans transfert implicite. | Qualification mutation/mandat en contextes mixtes sur appareil, ergonomie commune avec Projet. |
| DOS-06 | Confirmée | D 1364–1366 gate complète ; 1410 libellé « démarches visibles terminées » non grammatical à 1 ; 1428 jargon partiel, 1095–1110 quatre vues. | Corriger accord et sens sans faux total + tester 0/1/n, chacune des vues. |
| PRO-01 | Partiellement corrigée | P 1358–1380 composants de vue partagés avec D, option synthèse/dossiers/calendrier, changement mode local. | Préserver contexte, position et lisibilité icônes ; Samsung. |
| PRO-02 | Confirmée | P 884–898 titre owner holder exact même si profil self, 1041–1052 distingue cible de navigation self/public. | Label « Moi » au contexte légitime, nom réel disponible ailleurs, tests non-self. |
| PRO-03 | En attente de recette physique | PI 84–127 recherche owner et invitation avec role_code ; P 853–858 refresh expéditeur sans Mandate synthétique. PP20 lien/invitation/revoke. | Deux comptes, invitation sans droit avant acceptation, refus/révocation et scope owner. |
| PRO-04 | À examiner | PI 166–208 champs/MediaQuery clavier/avatars et 252–321 sélecteur rôle et action. | Qualifier clavier + résultats nombreux, scroll/actions, composants de sélection partagés ; thème et texte agrandi. |
| PRO-05 | Partiellement corrigée | P 371–458 crée+rattache, 467–491 sélection existants et PA 392–418 service owner distinct. | Vérifier identité Dossier, état permission, liaison/déliaison, message humain et révocation ; recette. |
| PRO-06 | En attente de recette physique | P 1489–1492 compteurs sur rows obtenues, P 749–761 protection snapshots antérieurs aux droits. Observation initiale positive non certification. | Rejouer 4→5, persistance après retour et permissions, couverture connue vs partielle. |
| PRO-07 | Partiellement corrigée | P 1767–1785 fixe filtres séparés, 1827–1864 filtre checked dans popup mais message vide générique « Aucune échéance visible » pour 30 jours. | Exposer filtre actif, distinguer période vide et absence, conserver dates nulles et combinaisons pertinentes. |
| PRO-08 | À examiner | P 599–691 dialogue modif scrollable, sélecteurs dates et effacement ; MOC contient draft mais pas preuve draft edit Projet. | Vérifier titre long, effacement seulement défini, interruption/restauration du brouillon d'édition. |
| PRO-09 | Partiellement corrigée | P 560–564 consomme allowed_transitions owner, P 815–817 sépare état/readiness ; pas de preuve d'une dimension résultat complète. | Examiner transitions légitimes, articuler lifecycle/blocage/résultat sans inventer état ni mutation ; owner/recette. |
| PRO-10 | À examiner | P 1325 label humain et 1304–1309 palette thème ; P 1438 état dossier textuel. | Contrastes clair/sombre et distinction état/attention/résultat, pas de code couleur seul. |

## Registre 1 — En cours contextualisé

Les IDs ENC-01/02 sont dans le premier registre et repris dans le deuxième ; les lignes de rapprochement communes figurent ci-après. Le fait qu'un test PostgreSQL couvre un owner de Journey n'atteste pas la bonne expérience d'En cours.

## Registre 2 — Journey et En cours

| ID | État proposé | Constat et preuve | Suite |
|---|---|---|---|
| ENC-01 | Partiellement corrigée | O 56–94 LoadedContextSearch partagé ; 241–281 seulement filtre titre/synthèse local ; O 522–529 pagination automatique interrompue en recherche et 609–613 continuation manuelle. PP22 filtre local CI #540. | TR-R04–07 : acquisition complémentaire ciblée même avec une correspondance locale, annulation/actor scope. Coordination avec lot Now/search, aucun correctif concurrent ici. |
| ENC-02 | Partiellement corrigée | O 467–482 sauvegarde/restaure offset, 522–529 règles de pagination ; pas de preuve facettes rapides et tri contexte complet. | Qualifier contrôle filtre/tri et retour, local-first, corpus partiel. |
| REV-J01 | Partiellement corrigée | J 1718–1840 groupes readiness et suppression première répétition ; 617–645 demande objective non dédupliquée ; composition en 565–572. | Rejouer Accueil stagiaire et trois textes distinctement identifiés ; une source commune ne doit pas rendre trois fois le même état. |
| REV-J02 | À examiner | J 951–1064 routes actions réelles et document/occurrence owner ; JT 63–83 temporalité. | Identifier échéance particulière Now via même fait owner, l'expliquer dans Journey s'il en possède une projection autorisée. |

## Registre 2 — Métier Space et socle commun

Source d'appui : tests `space_work_surface_test.dart`, `space_work_g1_realizations_test.dart`, `space_work_g2_depth_test.dart`, `space_work_g3_depth_test.dart`, `space_work_g4_depth_test.dart`, `space_work_mt7_test.dart`. Ils documentent les contrats d'autorité, pagination, temporalité et rendu par archétype ; la CI historique n'est pas une nouvelle recette Space.

| ID | État proposé | Constat et preuve | Suite |
|---|---|---|---|
| SP-MET-01 | À examiner | SW 373–409 carte, 415–478 colonne de métadonnées et icône. | Visualiser 8 archétypes et densité, petites tailles. |
| SP-MET-02 | Partiellement corrigée | SW 420–428 omet work_label égal au titre, 447–448 omet activityTitle égal ; 430 résumé toujours rendu si non null. | Dédupliquer par sens et facts, pas titres d'entités ; préserver composition distincte par archétype. |
| SP-MET-03 | Confirmée | SW 443–445 `spaceStateLabel(state)` sans objet explicitant ce qui est confirmé, SD 434–442 même logique. | Qualifier type et état du lien owner ; nommer clairement confirmation uniquement si confirmée. |
| SP-MET-04 | À examiner | SW 345–361 affiche Activity/lieu/prix ; pas de bénéficiaire explicite dans cette portion, G2 profondeur dédiée inscriptions. | Contrat MinimumDisclosure, rôle et perspective ; vérifier si une identité doit être visible, jamais ajouter données privées. |
| SP-MET-05 | Partiellement corrigée | SW 345–361, 447–456 présente lieu/prix/activité/prochaine date si fournis ; SD 462–507 timing/place/capacité et blocages. | Scénarios engagements différents même titre, bénéficiaire/operator légitimes ; compléter projections owner si réellement nécessaires. |
| SP-MET-06 | Partiellement corrigée | SW 149–151 commande recherche transverse `/space/search`, SC 152–156 uniquement section/offset/responsibility. | Recherche et filtres de collection contextualisés (pas une autre app), autorité et complément ciblé commun. |
| SP-MET-07 | Partiellement corrigée | SC 138–196 valide page/acteur/responsabilité, fusion identité kind:id ; 199–209 efface données révoquées. | Tester exhaustivité, changement actor/pages et faible réseau ; persistent local-first et recherche encore distincts d'Ongoing. |
| SP-MET-08 | Partiellement corrigée | SC 153–156 perspective responsibility et contrôle 163–168 ; SW 363–379 view owner, 345–347 Activity context. | Tester possédée, auprès d'un tiers, responsabilité mandatée réelle en parallèle, preuve end-to-end. |
| SP-MET-09 | Confirmée | SD 399–403, 425–431 bouton retour à Métier + AppBar. | Supprimer doublon seulement si retour contextuel reste correct en deep link et collection, test chemins. |
| SP-MET-10 | Confirmée | SD 362–366 titre AppBar « Métier » pour tout workSection, SC 219 label générique Métier si label non fourni. | Rendre titre de profondeur métier précis sans changer destination ; vérifier écran réellement concerné. |
| SP-MET-11 | Partiellement corrigée | SW 447 ignore titre Activity identique, SD 434–437 header et 618–624 affiche activité liée sans comparaison. | Identifier recette 2 et éviter répétition uniquement du même fait, conserver lien canonique utile. |
| SP-MET-12 | Partiellement corrigée | SW 363–379 choix route selon capacités, 471–477 chevron commun sans destination textuelle explicite. | Action lisible selon type (ex détail vs Jour J), accessibilité ; ne pas inventer capacité. |
| SP-MET-13 | Partiellement corrigée | SW 486–501 types distincts, SD 412–418 lien Activity, 533–608 profondeurs spécialisées Activity/Occurrence/G1–4. | Qualifier mêmes entités depuis personnel/collectif ; Journey distinct. |
| SP-MET-14 | Partiellement corrigée | SD 609–617 rend `owner_handoffs` selon payload ; SW 42–47 capacité création ; SA filtre liens. | Identifier véritables actions mandatées absentes du parcours, PP01–10 pour personnel ne certifie pas Space. |
| SP-MET-15 | À examiner | SD 434–442 résumé/état et 462–617 détails conditionnels réels ; certaines profondeurs sont donc justifiées. | Parcours direct si aucune valeur ajoutée, valider retour, garder profondeurs qui apportent travail. |
| SP-MET-16 | À examiner | SW 345 et 443–456 état+prochaine date ; DA 2853–2865 état publication et disponibilité déjà différents. | Retour owner exact Activity/Occurrence, capacité/date/autorisation ; aucune disponibilité fictive. |
| SP-MET-17 | Partiellement corrigée | SD 591–608 G1 affiché selon related_occurrences ; test G1 7 (Activity valide sans Occurrence), 31 (pagination). | Distinguer corpus local incomplet/absence réelle, vérifier état de collection et dates. |
| SP-MET-18 | Confirmée | O 241–281 et SW 373–479 rendent deux surfaces indépendantes ; SC 138–196 possède sa propre acquisition. | Mutualiser progressivement recherche, composition de faits, routes ; garder intitulés et rôles, aucune copie générale de l'interface. |
| SP-MET-19 | Partiellement corrigée | SD 412–418 et 609–624 routes owner communes dans Space, DA Activity pour personnel, J détail Journey ; OE partagé par SpaceOccurrence (L274–282). | Vérifier cohérence owner/projections et accéder aux mêmes faits à travail équivalent sans effacer spécificités. |
| SP-MET-20 | Confirmée | SD 425–442 retour/context header supplémentaire et L618–624 lien activité ; O N1→N2→N3 utilise ses propres compositions. | Supprimer duplications prouvées, garder gestes actuels utiles. |
| SP-MET-21 | Partiellement corrigée P0 | SW 363–371 view requis, 459–466 Jour J conditionné ; SC 163–171 acteur/responsabilité/section, 199–209 révocation ; SD 609–617 owner_handoffs. | Qualification des rôles et révocation en cours, isoler Profile/Space ; ne pas déduire fuite de cette observation. |
| SP-MET-22 | Partiellement corrigée | O local-first filtre+continuation ; SC pages scope/dedup et SW search distinct. | Mutualiser le mécanisme déterministe sans rendre méthodes de qualification ou filtre métier interchangeables. |
| SP-MET-23 | Partiellement corrigée | SW 486–501 iconographie contextualisée, SD 509–608 spécialise 4 familles G1–G4 ; tests G1–G4 et MT7. | Examiner huit archétypes réels et identifier ce qui doit rester spécialisé vs socle, pas huit moteurs ni aplatissement. |

## Registre 2 — Jour J / Makolo Live

Les preuves PP05/PP06/PP09 établissent les contrats historiques opt-in de Live, rôles multiples et Scanner distinct. OS 66–68 consomme les chemins context/control Scanner indépendamment d'un Jour J/Live. Pas de nouveau test physique. Un premier candidat applicatif **détaché, non intégré** `5f8159a3a79a8d36974b6d116c2c8e9298177c24` (parent 0fe006d) corrige les P0 de rendu de profondeur et faits Live. Format canonique Dart 3.13.3 passé sur ses six fichiers ; tests Flutter ajoutés/renforcés mais non exécutés par cet audit. Aucune permission, mutation, source ou endpoint n'a été modifié. Les états du tableau décrivent le HEAD analysé avant ce candidat.

| ID | État au HEAD étudié | Constat et preuve | Suite |
|---|---|---|---|
| JJ-R01 | Confirmée P0 | OD 589–638 imprime maps génériques ; 938–980 détail et rows ; `operations/checkpoint_api.py:138–160` payload propriétaire typed checkpoint + completed/next. | Candidat cartes humaines des étapes ; exécuter test spécifique et recette physique étapes obligatoires/bloquées/accomplies. |
| JJ-R02 | Confirmée P0 | OD 638+ récursion, 778–790 action quitter séparée. `operations/queue_api.py:57–75` row canonique, `core/api/day_of_projection.py:235–258` label autorisé de la même entrée. | Candidat projection locale par exact entry+queue, labels humains, mutation owner inchangée ; rejouer annulation et refus, Samsung. |
| JJ-R03 | Confirmée P0 | OD 935–980 state/contributors et rendu générique ; scope de territoire existant 113–153. | Candidat rend seulement états/messages de préparation humains ; tests de scope/révocation existants renforcés, qualifier. |
| JJ-R04 | Partiellement corrigée | OE 453–552 actions access/timing/destination/queue/placement, capacités owner ; PP05 admission. | Revue complète de composition, action actuelle prioritaire, différents rôles et état de suivi. |
| JJ-R05 | Confirmée | OE 465–468 affiche date/time/timezone brut ; OE 640–646 instant brut prévu/observé. | Candidat formate dates de Live et observations profondes en heure locale explicite, sans faux minuit. Reste véritable fuseau de l'Occurrence, harmonisation UI et qualification. |
| JJ-R06 | Partiellement corrigée | OE 410 profondeur intitulée autorisations, 457–552 cartes par fait ; OD 929 AppBar refresh ; OD owner revalidé. | Simplifier navigation/refresh sans réduire sécurité ni inventer « votre tour » ; candidat label queue appelé, action actuelle reste à valider. |
| LIVE-R01 | Confirmée | OE 600–720 affiche couverture, temps/lieux, liste de propriétés puis changements. | Candidat initial rendu des faits ciblés, refonte globale de l'usage réel et validation visuelle encore à faire. |
| LIVE-R02 | Confirmée P0 | OE 72–82 récursion de toutes clés/valeurs, 683–697 source et horaire brut ; `operations/occurrence_experience_facts.py` déclare kind/value/truth réels. | Candidat whitelist des kind et labels sémantiques sans identifiants ni sources, date humaine, tests. |
| LIVE-R03 | Confirmée | OE 613–626 couverture et heure lecture, 656–657 position inconnue répétée, 720 « Aucun fil Live… ». | Candidat retire discours et préserve vérité factuelle/état absence ; revue après tests et recette, laisser signal de fraîcheur si décision affectée. |
| LIVE-R04 | Partiellement corrigée | OE 7–10 renderer unique Jour J / Live, branches séparées ; `operations/occurrence_experience_facts.py` distingue planned/observed et pas de faux stream. PP05 opt-in et plusieurs rôles. | Préserver partage de composants et distinction métier, vérifier cas sans Live et révoqué/expiré, scanner autonome. |

## Conclusion opérationnelle et limites

- Écarts textuels précis encore présents : MD-06, DOS-03/06, PRO-02/07, SP-MET-03/09/11/12, JJ/LIVE P0 et jargon. Le candidat Jour J/Live reste isolé jusqu'à qualification.
- Les mêmes décisions de composition et continuité doivent couvrir Profile et Space quand le travail est le même. Ne pas faire d'une collection de recherche un owner d'Activity/Journey, et ne pas transformer un identifiant de rôle en permission.
- Les écarts de données et de performance (MD-01/02/10, ACT-02/03, REV-036, SP-MET-16/17, DEM-04) nécessitent reproduction synthétique et/ou recette réelle ; ne pas corriger en comparant naïvement dates, texte ou volumes.
- Pas d'invention de succès, champ source ou droit. Un test en suite verte historique ne retire aucun ID ; les candidats techniques non exécutés ne sont pas intégrés. Pas de modification de base réelle, de CI, de main ni de déploiement.
