# Jour J et Makolo Live — éligibilité temporelle et continuité personnelle

Base examinée : `56fd8cd3f81a0251db4511e37c27138b7630d136`. Prolongement de [PP04–05](PP04-05-DATES-JOUR-J-PERSONNELS.md), [PP06–09](PP06-09-DATES-SCANNER-PERSONNELLES.md) et de la qualification Q06. Aucune nouvelle surface personnelle ou collective ; les destinations communes restent contextualisées par les relations et droits directs.

## Contrat et constat reproduit

Sources : `docs/ux/Makolo_Contrat_Jour_J_et_Makolo_Live_Gele_2026-10-07.md`, contrats de projection API et d'expérience unifiée, propriétaires Activity/Occurrence, Access et Mandate. Une date proposée ne publie pas une occurrence ; Live requiert une occurrence planifiée, l'activation explicite et une phase pertinente ; après la fin et l'annulation, conserver l'historique sans annoncer une opération en cours.

Sur la base exacte, deux assertions nouvelles échouaient : une occurrence DRAFT et une occurrence COMPLETED dont l'horaire proposé englobait le moment de consultation étaient toutes deux projetées en phase `live`. Le scénario synthétique HTTP côté bénéficiaire lié et responsable habilité confirmait, dans les deux cas : Jour J 200, Live 200, lien Scanner proposé, credential présentable. Ces résultats ne démontrent ni l'utilisation effective d'un accès ni une validation physique.

## Correction

- `operations/occurrence_live.py` fait précéder la phase temporelle par le statut propriétaire : DRAFT → préparation, COMPLETED → après. L'admission Jour J exclut DRAFT ; Live exige SCHEDULED, opt-in et arrival/live.
- `operations/occurrence_experience.py` et `operations/participant_occurrence_live.py` appliquent l'admission commune ; la continuité historique demeure, les destinations Live et Scanner opérationnelles ne sont plus proposées après la fin ou l'annulation.
- `organizations/api/space_work_projection.py` réutilise la même décision Live au lieu de confondre disponibilité Jour J et activation Live. Aucune nouvelle page Space/Profile.
- `scanner/space_context.py` ne présente pas de capacité opérationnelle de scan pour DRAFT/COMPLETED/CANCELLED. L'absence de Jour J sur DRAFT est conservée. Le contrôle effectif du scan demeure sous son propriétaire existant ; aucune modification du chemin de mutation de scan ou des utilisations d'accès.
- `access/selectors.py` ne présente plus un credential associé à une occurrence explicitement terminée. Le droit Access, sa preuve et ses historiques ne sont pas supprimés ni modifiés. Aucune création de AccessUse par ces projections.

Les tests historiques de Live et du Scanner qui décrivaient explicitement une date opérationnelle disposent désormais d'un statut SCHEDULED explicite dans leurs fixtures : assertions initiales conservées. Les nouvelles assertions ajoutent les statuts négatifs ; aucun affaiblissement du contrôle.

## Qualification automatisée

`operations.test_personal_live_eligibility` vérifie quatre cas : brouillon avec horaire, opt-in et lien historique incohérent ; occurrence terminée avec relation cumulative, droit préservé et credential non présentable ; occurrence planifiée, révocation d'une responsabilité sans effacer la participation, puis annulation et tiers refusé ; projection collective existante, opt-in et fin. Les tests s'appuient sur les propriétaires réels, fixtures synthétiques uniquement, sans base réelle ni appareil physique.

Suite de régression (15 modules) : `operations.test_personal_live_eligibility`, `operations.test_occurrence_experience`, `operations.test_occurrence_experience_live_optin`, `activities.test_personal_occurrence`, `scanner.test_personal_contexts`, `scanner.test_occurrence_control_l5`, `core.test_z6_day_of_api`, `core.test_z6_makolo_live_contract`, `operations.test_o4_occurrence_live_api`, `organizations.test_zs3_space_work_api`, `operations.test_experience_certification_l7`, `operations.test_experience_continuity_l6`, `operations.test_experience_depths_l5`, `core.test_m8c_journey_occurrence_action`, `scanner.test_web_scanner_ui`.

Résultat local SQLite : **126 réussis sur 126, aucun échec, aucune erreur, aucun ignoré**, Django 5.2.20, schéma synthétique aligné sur les modèles courants avec données d'autorisation canoniques du propriétaire (notamment migrations 0003/0004/0008/0009/0011/0012). Les reprises initiales ont identifié des seeds manquants dans ce harnais puis des fixtures historiques implicitement DRAFT ; tous les tests ont ensuite été exécutés ensemble sans suppression ou modification de leurs assertions. Aucun historique complet de migrations certifié par ce lot. PostgreSQL, CI et appareil : non exécutés dans ce lot local, à réconcilier séparément.

## Restes de qualification

- Samsung réel : une date planifiée (horaire exact et date seule), un bénéficiaire, un mandataire, rôle cumulé, révocation à distance, reprise après interruption, échéance et fin, opt-in Live, contrôle physique Scanner sur données de recette autorisées. Vérifier sur l'interface commune que chaque destination est proposée seulement lorsqu'elle est pertinente. Aucune recette physique n'a été exécutée.
- Flutter, lecture locale/offline/notifications : non qualifiés par ce correctif serveur ; aucune prétention sur des projections déjà stockées sur appareil.
- L'API historique opérationnelle brute et les mutations du propriétaire restent distinctes de la couche d'admission Jour J/Live ; le lot garantit les projections communes et les liens vérifiés, sans étendre les règles de validation d'un AccessUse. Les possibilités de placement, délivrance, paiement, file d'attente, capacité et transitions de Services restent sous leurs propriétaires respectifs.
- Aucune migration, aucune donnée réelle modifiée, aucune fusion, ni déploiement, ni traitement d'IA.

Qualification PostgreSQL complémentaire le 31/12 : copie locale de réalisation dont les **11 blobs source/test modifiés** ont été contrôlés à l'identique contre `0c4c40799f549091f1d5c05348d954b82bc4a3a0`. **126/126 PostgreSQL 16.2**, même suite 15 modules, 60,399 s, aucun échec, erreur ou ignoré. Schéma courant et seeds propriétaires du banc; cluster neuf isolé, arrêté après essai. Aucune recette physique ou requalification des mutations de scan, ni déploiement.

## Réconciliation sémantique #536 — acteur et préparation (31 décembre)

Base de convergence `d32be08ca658c9eff5cee91da96afb871d114ee0` ; la PR historique [#536](https://github.com/TraditionLearningCommunity/makolo/pull/536), tête `a1e111b3eace75b0d82b03a1a9b0788a40bd5c72`, a été lue comme source historique, non fusionnée. Le code actuel des deux propriétaires de présentation (occurrence_experience 23fdee9, occurrence_web_depth 2ba4fc9) est contrôlé contre les blobs GitHub, ainsi que les 38 blobs du montage précédent. Références maintenues : contrat gelé Jour J/Live (acteur = Profile personnel ou Space collectif ; viewer humain ; composition ≠ transfert de droit), L6/L7, PP04–09 et preuve de cycle propriétaire ci-dessus.

### Écarts effectivement reproduits

Les six nouveaux essais sur le code de base ont échoué : cinq assertions et une absence du chemin scoped. Les trois causes sont liées :

1. Dans un même contexte Space, le viewer pouvait être projeté aussi comme bénéficiaire personnel (et ses propres capacités), y compris lorsqu'il consulte le Journey d'un Space bénéficiaire. Une personne demeure libre d'utiliser sa perspective personnelle cumulée, mais le Space n'hérite pas de son droit personnel.
2. Dans Jour J personnel cumulé, la profondeur intitulée « Ma préparation » sélectionnait par défaut les contributeurs opérationnels au lieu des faits personnels, par exemple `operations.authority` au lieu de `operations.access.me`. L'API historique de préparation choisit légitimement la perspective la plus opérationnelle ; elle ne pouvait pas servir sans ambiguïté de lecture personnelle explicite.
3. La supervision Platform d'un viewer entrait dans la projection d'un acteur Space alors que son mandat réel n'autorisait que le Scanner. L'absence d'autorité Operations Space ne doit pas être remplacée par une autorité de supervision personnelle.

### Correction et compatibilité

- `operations/occurrence_experience.py` : les sections personnelles dans la projection unifiée sont admises seulement lorsque l'acteur est le Profile, avec cumul bénéficiaire/responsable maintenu. Dans le contexte Space explicite, Operations (lecture/gestion), Scanner et supervision sont évalués avec le mandat propriétaire et la séparation réelle de plateforme, sans élargir la permission ni changer les modèles. Les Journeys institutionnels sont conservés séparément selon leur propriétaire.
- `operations/occurrence_web_depth.py` : lit la préparation du territoire annoncé. La forme Jour J personnelle actuelle regroupe déjà les faits autorisés en ready/interventions/waiting/blockers ; elle ne possède pas la structure brute contributors de l'ancienne proposition. Réutiliser ces groupes préserve le rendu personnel ; aucune substitution par les informations opérateur même si le viewer y a droit ailleurs.
- `operations/live_api.py` : la même route readiness accepte désormais une lecture explicite `territory=participant|organizer|platform` et un `actor_space` valide si applicable. Les résolveurs propriétaire existants et la projection canonique revalident la relation à chaque lecture; absence de scope, territoire étranger, révocation ou identifiant invalide → 404. La réponse scoped est privée/no-store, porte le territoire exact et l'identité de l'acteur Space quand applicable. Le comportement historique **sans territory** est préservé et vérifié.
- Le descripteur de profondeur conserve son `read_path` historique exact afin de ne pas casser les consommateurs actuels de Flutter qui comparent cette valeur. Il propose aussi `scoped_read_path` uniquement pour readiness. Aucun deuxième endpoint, aucune autre application, aucune mutation ou modification de l'API legacy. Les liens historiques Jour J/Live restent inchangés ; Web et routes Flutter utilisent déjà leurs contextes explicites. Le client Flutter doit maintenant consommer le chemin scoped de préparation et qualifier sa transition de contexte, chantier séparé : sa recette et le comportement des caches historiques ne sont pas certifiés par cette correction backend.

### Preuves

Rejeu ciblé initial : **44/44** SQLite réussis (six nouveaux cas et les modules historiques d'éligibilité, Experience L6/L7/L5, legacy O4), aucune omission. Rejeu final : **132/132 réussis, aucun échec, erreur ni ignoré** (32,101 s), Django check sans problème, même code propriétaire, ajout d'assertions sur la lecture API Platform explicite, les deux territoires personnels indépendants et les refus outsiders. Reprise de la suite historique 126 et six nouveaux scénarios `operations.test_actor_scoped_readiness` : 
- Profile cumulant légitimement Access personnel, Journey et mandat opérateur d'une occurrence de Space : lecture personnelle cumulative, Space uniquement owner, pas de représentation/identifiant du droit personnel dans le Space ; Day Of et Live, vrai rendu Web.
- Préparation Web personnelle contenant la vérification réelle de l'Access, sans autorité opérationnelle ; préparation Space présentant les faits opérationnels sans vérification personnelle.
- API scoped suivant le chemin annoncé, réponse personnelle et collective correcte, legacy intacte, refus de mauvais territoire, mauvais Space, identifiant malformé et tiers.
- Révocation du mandat : préparation Space retirée, participation et Access légitimes conservés, aucun AccessUse créé.
- Viewer avec supervision Platform et mandat Scanner réel : plateforme dans la projection personnelle, Scanner dans le Space légitime, pas de gestion Operations ou préparation plateforme dans ce Space.
- Space bénéficiaire d'un Journey distinct : seule continuité institutionnelle admise dans ce contexte, sans héritage du droit/mandat personnel du viewer.

Django 5.2.20, schéma SQLite courant synthétique avec seeds propriétaires, pas de nouvel historique de migrations. PostgreSQL : non exécuté sur ce candidat ; l'environnement local avait déjà interdit la création d'un socket pour un cluster synthétique dans le lot précédent et aucune protection n'est contournée. Test PostgreSQL et CI du candidat à réconcilier séparément. Aucun Samsung, QR réel, mutation AccessUse, déploiement, fusion, ni déplacement de branche.

### Contre-épreuve PostgreSQL du candidat exact 4c1d85b

Le 31 décembre, les cinq blobs modifiés ont été matérialisés et vérifiés contre GitHub sur la base de convergence locale précédente (38 blobs déjà contrôlés) avec la preuve d32be08. PostgreSQL 16.2 isolé sur un cluster synthétique neuf et loopback seulement : **132/132 tests réussis, zéro ignoré, échec ou erreur**, 60,244 s. Suite identique aux quinze modules historiques listés ci-dessus, plus `operations.test_actor_scoped_readiness`. Schéma courant et graines propriétaires ; aucune prétention de qualification de l'intégralité des migrations historiques PostgreSQL puisque pg_trgm est indisponible dans le moteur embarqué. Base de test détruite et cluster arrêté. Les refus 404 journalisés appartiennent aux tests négatifs attendus. Contrôle Django sans anomalie. Aucun changement de code ou de test entre la preuve SQLite et cette contre-épreuve. Flutter scoped readiness, Scanner/QR sur appareil, CI du candidat consolidé et recette humaine restent ouverts ; aucune ref, production, fusion ou déploiement.

## Requalification des fixtures historiques de la CI — 31 décembre, 13 h 09 CAT

[CI sur bce0ade, job Django](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52943439772/job/163915068549) : **4 643 tests recensés, 100 ignorés, 7 échecs, aucune erreur**, 3 566,163 s. Les sept échecs sont des réponses 404 au lieu de 200 dans trois familles historiques : 
- `core.test_live_planned_timing_web.LivePlannedTimingWebTests` : horaires exacts planifiés, début sans fin connue et date entière sans minuit inventé (3).
- `core.test_occurrence_experience_web.CanonicalOccurrenceWebTests` : Jour J sans Live et activation Live par propriétaire puis accès bénéficiaire (2).
- `journeys.test_space_beneficiary.SpaceBeneficiaryJourneyTests` : Jour J commun sans Dossier pour les membres mandatés et rendu Web pour l'Espace bénéficiaire d'un prestataire externe (2).

Cause commune vérifiée par lecture des trois fixtures et du propriétaire actuel : les instanciations d'Occurrence omettent le statut ; le modèle `activities.models.Occurrence` crée donc explicitement un DRAFT par défaut. Le garde `occurrence_day_of_eligible` exclut légitimement un brouillon, même quand une date proposée, un Journey ou un opt-in Live sont présents. La CI révèle que ces anciennes fixtures donnaient lieu à des situations opérationnelles implicitement DRAFT ; supprimer le garde réintroduirait le défaut démontré précédemment. Aucun nouveau défaut du propriétaire n'est déduit de ces seuls résultats.

Candidat strictement test-only `e0ac8999dd7d90e8e1741003a325655d5c44f73b`, parent `5d04f9fd0b1d8ad4973b861bef3a831aeede6b6a` : les trois modules importent OccurrenceStatus ; les fixtures dont le scénario décrit une Occurrence effectivement planifiée sont désormais explicitement SCHEDULED. Toutes les assertions, données, dates, droits, opt-in et refus sont inchangés. Cela comprend la fixture négative `test_selected_space_cannot_read_another_spaces_institutional_journey` : elle doit aussi être planifiée afin que le 404 vérifie réellement la frontière d'acteur, et non l'exclusion préalable d'un brouillon. Les tests explicites DRAFT/COMPLETED et refus d'activation, permissions et révocations restent présents et inchangés. Aucun état métier de données réelles, modèle, migration ni runtime modifié.

Rejeu local **non exécuté** par cette tranche (environnement de calcul revenu en lecture seule, archive consolidée locale indisponible). Le résultat de la CI antérieure est vérifié dans ses logs. Rejouer les trois modules complets et les 132 tests de la qualification contextuelle sur le candidat ; publier le résultat réellement obtenu séparément. Aucune qualification verte présumée, aucune fusion, aucun déplacement de branche ni déploiement.
