# F04 — Consulter les définitions de fonctionnalités et les offres correspondantes

Base exacte de travail : `c2c3f2c71f644d775f06865408ad974aaa039caa` (#539). Contrat [§213.3 F04 et §213.4](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md). Suite de [F2](platform-operator-revision-2026-12-31/F2-offres-abonnements.md), dans l'atelier déjà raccordé par [F8](platform-operator-f8-workshop-shell-2026-12-31.md).

## Constat et correction

Les fonctionnalités définies dans Subscriptions existent et les formulaires propriétaires les emploient pour configurer les offres, mais l'opérateur ne pouvait pas découvrir leur définition et retrouver les versions d'offres correspondantes depuis un catalogue transversal.

- Nouvelle destination de lecture « Fonctionnalités » dans le même atelier Abonnements : `operations:subscription-features`. Recherche bornée par nom/référence, filtres destinataire et état de la définition ; pagination 25, ordre déterministe.
- La destination de détail `operations:subscription-feature` utilise la même FeatureDefinition et les compositions PlanEntitlement existantes. Elle explique le type de valeur, bornes/valeurs possibles, combinaison et règle prévue ; les références techniques restent secondaires. Les compositions d'offres sont paginées (25) et leurs liens mènent exactement aux versions propriétaires, qu'elles soient en préparation, courantes ou historiques. Aucun droit de titulaire ni donnée de souscription individuelle ne sont lus par cette projection.
- Les deux vues utilisent directement `SubscriptionCatalogViewMixin`, donc les seules autorités de catalogue existantes `platform.subscriptions.catalog.view/manage`, et le shell F8 de l'atelier Abonnements. Ce sont des consultations, sans formulaire d'écriture ni opération de disponibilité. Aucun nouveau modèle, mécanisme d'enforcement, droit, provider, paiement, dépendance ou IA.
- Définition enregistrée et active ≠ capacité effectivement opérationnelle ; valeur d'une offre ≠ droit effectif individuel. Le texte et la navigation ne prétendent pas certifier ce qui n'a pas été qualifié. Aucun catalogue fictif de fonctions non implémentées ni certification d'usage à partir d'une définition.

## Réconciliation #522 / #539

Relecture du HEAD réel de #522 : `fcf7b2af2f3911815c5b46210073c7c258a6c0f7`. La branche conserve les raccordements owners `activities/services.py` (création d'activité), `organizations/services.py` (capacité des membres d'équipe) et `authorization/services.py` (rôles personnalisés) signalés par F2. Ces services ne sont pas modifiés ni copiés vers Platform. La preuve de l'usage réel après acquisition, des limites et du retrait doit être rejouée sur la convergence de ces propriétaires. Les définitions existantes restent chez Subscriptions et les vérifications dans le domaine qui réalise l'action. L'absence de publication d'une nouvelle fonctionnalité technique est ici volontaire tant que livraison et procédure owner ne sont pas qualifiées.

## Qualification

**11/11 tests SQLite réussis** sur base synthétique neuve (migrations appliquées et base de test détruite) : `operations.test_subscription_features_workshop`, `operations.test_subscription_catalog_workshop` et `operations.test_subscription_grant_queue`. Les trois nouveaux tests vérifient 27 définitions retrouvées en deux pages sans doublon, les filtres, les trois versions historiques/courantes/brouillon liées à la même définition, les valeurs, les URLs réelles, l'autorité de catalogue et le caractère lecture seule. Les régressions F2 et Grants ont été rejouées. `manage.py check` : PASS ; `makemigrations --check --dry-run` : aucune modification. Aucun essai Postgres, navigateur ou appareil réel de cette tranche. Aucun ref distant modifié ni déploiement. Les limites F2 concernant la qualification effective des fonctions et l'interopérabilité demeurent applicables.
