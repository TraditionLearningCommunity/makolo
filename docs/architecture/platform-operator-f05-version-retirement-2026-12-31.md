# F05 — Retrait confirmé, motivé et tracé d'une version d'offre

Base : union détachée `1f85fc0bfe2c5f3918cfa016c7d94683c3ef7e31` (#539). Contrat [§213.4](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md) et [rapport F2](platform-operator-revision-2026-12-31/F2-offres-abonnements.md), qui identifie explicitement le retrait confirmé parmi les suites de publication.

## Réalisation

Le retrait d'une ancienne version encore publiée existait via `operations:subscription-version-retire` et `subscriptions.services.retire_plan_version`. L'interface n'expliquait pas la conséquence et ne recueillait ni confirmation ni motif ; la publication, pour sa part, disposait déjà d'un parcours de revue et de trace.

- L'atelier version présente les conséquences, le motif et la confirmation explicite avant le retrait autorisé. Son état provient de la version, de la version courante du plan et de la permission catalogue existante. La version courante ne propose pas ce retrait direct.
- La vue POST reprend le mécanisme de révision du catalogue existant. Elle relit l'état owner avant d'appeler le service canonique, sans y ajouter de nouvelle politique. Le retrait et sa trace d'intervention sont dans la même transaction ; le journal distingue publication et retrait par des libellés humains.
- Le retrait ne modifie pas les conditions des titulaires, la référence historique de la version, les droits acquis ou la nouvelle version courante. Le service propriétaire demeure seul responsable de la transition. Aucun nouvel accès, achat, paiement, mécanisme de revue, migration ou dépendance.

## Qualification

**18/18 tests SQLite réussis** au rejeu final sur base synthétique neuve (migrations appliquées ; base détruite ; 3,795 s hors migrations), modules `operations.test_subscription_version_retirement`, `operations.test_subscription_catalog_workshop`, `operations.test_subscription_features_workshop`, `operations.test_subscription_support_history`, `subscriptions.test_f2_billing`. Premier rejeu 18/18, puis renforcement des assertions de la version courante et de l'autorité avant rejeu final. Les trois nouveaux tests confirment l'acquisition réelle d'une version par le titulaire synthétique, la publication suivante, le retrait confirmé de l'ancienne sans mutation de l'abonnement acquis, la trace unique malgré rejeu, le refus avant confirmation, la révision devenue périmée, le refus de retrait courant, la cohérence transactionnelle de la trace et l'autorité. Le contrôle Django réussit ; aucune migration détectée. Aucun changement de données réelles, aucune qualification PostgreSQL/navigateur à ce stade, aucun déplacement de ref, fusion ou déploiement.
