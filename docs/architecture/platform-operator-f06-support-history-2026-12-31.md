# F06 — Continuité des dossiers de support et de la file d'examens

Base exacte : `c2c3f2c71f644d775f06865408ad974aaa039caa` (#539). Référence [§213.4](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md). Complément de [F2](platform-operator-revision-2026-12-31/F2-offres-abonnements.md) et [F8](platform-operator-f8-workshop-shell-2026-12-31.md).

## Constat et correction

Dans le même dossier d'abonnement propriétaire, les transitions étaient plafonnées aux 20 plus récentes sans continuation, les obligations de paiement étaient plafonnées aux 20 plus récentes avec mention de couverture partielle ; les examens et droits exceptionnels étaient présentés sans limite de pagination. Une transition ou obligation ancienne pouvait donc être introuvable du dossier.

- `OperationsSubscriptionSupportDetailView` : les quatre collections utilisent maintenant des pages indépendantes de 20 avec ordre déterministe. Chaque contrôle de continuation préserve les positions des autres collections sans ajouter de diffusion ou de collecte. Les mêmes routes, formulaires et droits effectifs s'appliquent. Le calcul propriétaire des droits n'est pas réduit à une page d'exceptions.
- Les examens à traiter du détail et de la file globale utilisent maintenant le vocabulaire propriétaire des transitions ouvertes ; les décisions déjà closes ne constituent pas de nouvelles tâches. Les faits historiques et décisions sont conservés dans les modèles propriétaires. Aucune nouvelle mutation, ni changement d'état ou réouverture de transition.
- Le badge des droits exceptionnels distingue retrait/non-retrait, avec période prévue ; il ne prétend pas déduire la disponibilité actuelle du fait qu'une exception n'est pas retirée. Le calcul de disponibilité reste chez Subscriptions.
- Les obligations de facturation continuent à être projetées à partir de leur lien canonical Payment ; aucune action de paiement, nouvelle obligation de production ou donnée de titulaire additionnelle n'est introduite.

Les droits de catalogue, support, examen et exception restent indépendants. Les deux modifications sont limitées aux deux méthodes de contexte existantes et au template support : aucune dépendance ou migration, pas de nouvelle route.

## Qualification

**17/17 tests SQLite réussis** sur base de recette synthétique neuve, migrations appliquées et base de test détruite. Suites `operations.test_subscription_support_history`, `operations.test_subscription_catalog_workshop`, `operations.test_subscription_grant_queue`, `core.test_platform_subscription_review_handoff` et `subscriptions.test_f2_billing`. Les deux nouveaux tests retrouvent sans doublon 21 transitions, 21 obligations et 21 exceptions par les deux pages indépendantes ; ils retrouvent 21 examens effectivement ouverts, excluent les 21 examens issus d'une transition close de la file de travail sans effacer leurs enregistrements, et contrôlent le maintien des autorités spécialisées. Le contrôle système Django réussit ; aucune migration détectée. Cette correction prépare la continuité, elle ne certifie pas l'intégralité des politiques de facturation ou de support. Pas de PostgreSQL, navigateur, appareil ou données réelles sur cette tranche. Aucun déploiement ni changement de ref.
