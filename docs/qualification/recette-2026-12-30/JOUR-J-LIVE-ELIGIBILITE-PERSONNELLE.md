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
