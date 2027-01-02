# Optimisation BDD Makolo — Palier Now personnel : résolution des Dossiers

Date : 30 décembre 2026. Base exacte : `539aebb1eccc6d5f0703c82e152c4fe26206de65`, PR #522, branche `fix/discover-a-continuation-context-20261014`. Ce palier relève des lots 2, 3 et 7 du mandat d'optimisation BDD. Il ne modifie pas Conversations ni Flutter.

## Cause établie

`core/home_presentation._dossier_actions` sélectionnait les trois Dossiers personnels les plus récemment modifiés (DRAFT/ACTIVE) et appelait `resolve_owned_dossiers_readiness`. La même projection Now appelait ensuite `core/api/now_composition_projection.dossier_dependency_now_situations` qui relisait les mêmes critères jusqu'à dix-huit Dossiers et réexécutait le même résolveur.

Le résolveur propriétaire vérifie l'appropriation de chaque Dossier, détermine la visibilité effective des démarches liées et assemble les résultats par Dossier. Les deux consommateurs peuvent donc réutiliser son résultat dans une seule construction de projection. La correction ne crée pas de Readiness alternative.

## Correction

- Un seul chargement des Dossiers ordonnés, limité à 18, et un seul passage du résolveur propriétaire par requête personnelle Now.
- Le consommateur historique des actions continue de limiter ses candidats aux trois premiers; la composition S5 conserve sa limite de 18. La pagination finale, les autres actions, les droits, les règles de visibilité, les admissions et les états ne changent pas.
- Le partage est une fermeture paresseuse locale à l'appel de `build_personal_now_projection`, et non un cache global, inter-utilisateurs, inter-requêtes ou persistant. L'ancien Web Home hors projection Now conserve son fonctionnement autonome.
- Pas de modification des modèles, migrations, données réelles, autorisations, mécanisme d'intelligence ou infrastructure.

## Mesures contrôlées

Banc synthétique distinct du poste utilisateur. Base SQLite créée à partir du schéma courant (`syncdb`), pas une migration intégrale. Fixtures de `Z12ProjectionPerformanceTests`: 2 puis 10 Dossiers personnels actifs avec démarches liées; un Dossier d'un autre Profile sert de contrôle d'exclusion. Le test appelle le véritable constructeur Now, les sélecteurs et le résolveur propriétaire. Les wrappers observent les appels sans remplacer la logique. Mesure par CaptureQueriesContext; aucun compteur ne sature.

| Volume possédé | Appels résolveur avant | Appels après | SQL avant | SQL après | Temps total avant | Temps total après |
|---:|---:|---:|---:|---:|---:|---:|
| 2 Dossiers | 2 | 1 | 52 | 34 | 8,53 s | 1,52 s |
| 10 Dossiers | 2 | 1 | 52 | 34 | 5,20 s | 0,96 s |

18 requêtes économisées dans chaque mesure (−34,6 %); nombre stable de 2 à 10 Dossiers. Les temps totaux sont des observations du banc sous charge, non une comparaison temporelle contrôlée ni une garantie de latence. Ne pas les confondre avec les 124–156 requêtes Now observées sur la base de l'utilisateur, ni extrapoler ce gain à ce corpus sans nouvelle mesure. Taille JSON, mémoire, temps SQL isolé, coût PostgreSQL et grands volumes restent à qualifier.

## Vérifications

- Nouveau test `core.test_z12_projection_performance.Z12ProjectionPerformanceTests.test_now_dossier_readiness_is_shared_across_sections` : rouge sur base historique (2 appels au lieu de 1) ; vert sur candidat (1 appel, 34 SQL aux deux volumes), Dossier étranger absent.
- Suite rapide : 58 tests exécutés, 56 PASS au premier passage, 2 erreurs de préparation liées à l'absence des seeds système dans le schéma syncdb (activity-manager et space.action_network.manage). Après application ciblée des fonctions historiques 0006/0007/0016/0017, les deux tests concernés passent. Aucune régression observée dans ces 58 contrôles; il ne s'agit pas d'une qualification de migrations complètes.
- PostgreSQL synthétique ciblé et qualification des migrations complètes : en cours séparément au moment de ce palier, résultats non revendiqués ici.
- CI distante et publication de branche : non revendiquées pour ce candidat détaché.

Fichiers concernés :
`core/home_presentation.py`,
`core/api/now_composition_projection.py`,
`core/api/personal_projections.py`,
`core/test_z12_projection_performance.py`.

## Registre transversal initial, autres pistes

Les observations suivantes sont établies par lecture du code; l'importance de leur coût et leur éventuelle correction ne sont pas mesurées.

| Surface | Cause/piste précise | Contrôle prioritaire | État |
|---|---|---|---|
| Now personnel, `core/api/personal_projections.py` | Deux sélections Journey par PK/beneficiary pour occurrence_id et activity_id; fusion potentielle des colonnes, même autorisation. | Vérifier exactitude des liens/occurrences et médias publics. | Détecté |
| Now personnel, médias de démarches | Tous les JourneyArtifact éligibles sont parcourus; trois médias maximum par démarche sont émis. La réduction SQL des lignes doit préserver la sélection, le type et la confidentialité. | Volume de fichiers, SQL, mémoire et égalité du résultat; ne pas limiter avant exclusion des fichiers absents. | Détecté |
| Now personnel, `core/home_presentation._journey_actions` | get_hazards et get_action_advices invoqués par occurrence de chaque démarche (candidats limités à 20). | Mesurer les requêtes propriétaires et séparer les calculs purs des lectures; ne pas substituer un résultat Now à un résultat métier. | À diagnostiquer |
| Now collectif, `organizations/api/space_attention_projection._space_context` et `select_space_now` | Contexte des mandats chargé avant sélection; vérifier les lectures d'autorité potentiellement redondantes. | Périmètres Space/Activity, vue de responsabilité et révocation. | À diagnostiquer |
| Moi, `core/api/me_projection._support_summary` | exists/count sur mêmes collections Loyalty/Partners, lectures fixes potentiellement redondantes. | Mesurer coût, préserver les counts autoritatifs. | Détecté |
| En cours, `core/read_models/personal_ongoing.py` | Réduction de budget déjà fournie par Z12; ne pas dupliquer le chantier. | Rejouer tests de pagination/résolveur et croissance. | Contrôles historiques disponibles |
| Access, Z12 | Test historique de croissance constante et non-chargement des credentials du bénéficiaire chez acheteur. | Préserver ces invariants. | Contrôles historiques disponibles |
| Conversations | Lot prioritaire confié séparément à son propriétaire. | Comparaison API/Attention et droits; pas de mutation dans ce palier. | En cours indépendant |
| Autres projections, écritures, Drift | Non examinées dans ce palier. | Étendre au fur et à mesure avec mesures discriminantes, données synthétiques. | À examiner |

L'objectif de la prochaine tranche est une cause mesurée, pas une réduction artificielle du nombre SQL. Aucun changement de politique utilisateur, aucune migration, aucun déploiement.
