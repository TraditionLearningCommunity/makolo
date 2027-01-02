# Platform — F8 : continuité de l'atelier des abonnements

Référence de conception : `Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md`, §213, F8. Base exacte du travail : `e2a492f42de65fff9cdf365aa5ee2b2dca6b239c` (suite F2/F8).

## Constat et correction

Les huit destinations de gestion des abonnements (synthèse, catalogue, plan, version, support, détail, examens, droits exceptionnels) ainsi que le détail de droit réutilisaient le template de travail personnel `base/app.html`, malgré leur appartenance à Platform. Cela faisait coexister deux navigations et chargeait le runtime personnel, étrangers à ce travail opérationnel. L'ancien retour vers Platform seul ne suffisait pas à assurer la continuité.

L'atelier étend désormais le shell Platform existant (`templates/platform/page.html`) à travers `templates/platform/workshop.html` ; les composants de formulaire déjà utilisés sont conservés comme styles, sans charger le runtime personnel. La navigation latérale, les responsabilités, le retour et le compte sont ceux du shell commun. Les onglets des ateliers conservent les permissions effectives existantes, utilisent les mêmes URLs et indiquent la destination active. Aucun changement de route, de modèle, d'autorité, de contenu métier, de transition ni de stockage. Les vues propriétaires gardent leurs autorisations et le contrôle de cache F2/F8. Aucune session réelle ni instance de production utilisée.

## Qualification

- **14/14 tests SQLite réussis** sur base synthétique neuve (migrations exécutées), modules `operations.test_subscription_catalog_workshop`, `operations.test_subscription_grant_queue`, `core.test_platform_subscription_review_handoff`, `core.test_platform_subscription_observation`. Le contrôle des huit destinations inclut leur réponse 200, l'unique h1, le shell Platform, l'absence de navigation/runtime personnels et le retour sur Platform ; la surface personnelle reste inchangée pour le titulaire. Les permissions spécialisées/révocables, le cache privé et les transitions propriétaires restent couverts par ces tests. PostgreSQL non rejoué sur ce candidat de présentation.
- `manage.py check` : PASS, aucun problème signalé. `makemigrations --check --dry-run` : aucune migration.
- Spec Playwright `e2e/specs/platform-subscription-workshop.spec.mjs` : syntaxe Node validée ; couvre la navigation réelle des surfaces, le retour, la séparation de contexte et l'accessibilité à 390, 820 et 1280 pixels. **Exécution navigateur non réalisée** : l'exécutable Chromium local est absent et le précédent téléchargement officiel a été refusé. Aucune affirmation de qualification visuelle ni mobile à ce stade.
- Le chargement de feuilles de style communes ne crée pas de dépendance additionnelle ni nouveau runtime. La validation navigateur reste indispensable pour les proportions et contrastes des ateliers historiques.

## Limites

La portée concerne l'atelier des abonnements. Les autres ateliers propriétaires, les détails des champs historiques du catalogue et la recette de l'ensemble des territoires ne sont pas certifiés par cette correction. Aucune extension des permissions ni de la politique commerciale. Les résultats du candidat intégrateur et la recette humaine restent distincts de cette preuve.
