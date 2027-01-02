# F2/F05 — Comparaison préparatoire des versions d'une même offre

Base exacte `45f1e47276f80e1281f99ca662ac45237e5d91ea` (#522, convergence Platform). Contrat [§213.4](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md), [F2](platform-operator-revision-2026-12-31/F2-offres-abonnements.md) et [matrice F05](platform-operator-checkpoints.md). La fabrication d'une offre comprend la préparation, la relecture et la publication distinctes ; la comparaison de composition et de conséquences était encore peu utilisable. L'atelier savait préparer un remplacement complet, modifier ses données et afficher la fiche titulaire, mais la relecture du remplacement obligeait à passer entre deux longues fiches sans indiquer ce qui diffère de la version courante.

## Raccordement

- `subscriptions/catalog_comparison.py` construit la comparaison en lecture seule à partir de la version sélectionnée et du pointeur courant réel du même Plan publié. Elle revalide une autorité de consultation/gestion de catalogue déjà existante. Ni consultation générale des titulaires, ni nouvelle source de données ou nouvelle permission.
- Les rubriques : présentation et accès au catalogue, tarif et conditions de facturation (absence distincte d'un prix nul), avantages par position, conditions de l'offre par clé stable, fonctionnalités par FeatureDefinition et conditions par clé stable dans cette fonctionnalité. Les copies ont des identifiants d'objets enfants distincts ; ils ne constituent pas une différence de contenu. Une position d'avantage n'est pas une identité historique. La note de changement, l'auteur, les dates et le numéro de version restent des métadonnées historiques, non comparées comme composition. La comparaison n'est pas un calcul de droit ni un résultat d'évaluation.
- Les différences de conditions apparaissent par nature de modification, sans copier de configuration, de clé, d'évaluateur ou de titre/description non publics dans le résumé. Les affichages détaillés protégés déjà existants ne sont pas étendus. Le comparateur ne consulte aucun titulaire et n'évalue aucune condition. Les valeurs de capacités appartiennent aux versions, pas à des droits effectifs. Les définitions de fonctionnalité conservent leur propriétaire ; le libellé courant n'est pas présenté comme libellé historique immuable.
- `OperationsPlanVersionView` et le partial Web rendent accessibles les différences avant publication, avec lien exact vers la référence ; pas de nouvelle route ni double écran. Absence de version courante signalée, copie conforme distinguée d'une comparaison inexistante, offre inactive identifiée. Les différences ne publient rien, et le fingerprint de la décision de publication reste celui de l'owner. Si la version courante change après lecture, la relecture existante du fingerprint demeure nécessaire. Le contenu publié ne change pas et les abonnements acquis restent attachés à leur version. Un opérateur de lecture du catalogue ne peut pas publier.
- Aucun changement des domaines financiers, des transitions, des règles d'admission ou de la publication ; pas de nouveau calcul de prix, ni abolition de condition au motif d'une comparaison. Aucune migration, donnée réelle, secret, fournisseur, paiement réel, coût ni fonctionnalité IA.

## Qualification ciblée exécutée

Commit de code détaché `980d2f4d17c6da9f55657e19debb465c0768c5c1`. Les cinq fichiers ont été relus sur GitHub :

| Fichier | Blob |
|---|---|
| subscriptions/catalog_comparison.py | f50c4bfa8860938d48842cb58eb2e0fb966f7613 |
| operations/subscription_views.py | 333aea272ffb1d120fcdbef3d0dde0a935146829 |
| operations/templates/operations/subscription_version.html | 335a4ca563a2a37e82fbca3e81bf739dbbcf3051 |
| operations/templates/operations/_subscription_catalog_comparison.html | 1fc328cf2833e94f4e99659463c524083d135d78 |
| operations/test_subscription_comparison.py | 54004deb0b4fa113307a37d13d61b9dc481859c0 |

Django, Python 3.13, SQLite synthétique isolée avec migrations réelles et destruction de la base de test. Rejeu équivalent :

```sh
python manage.py test operations.test_subscription_comparison operations.test_subscription_version_prepare operations.test_subscription_draft_edit operations.test_subscription_requirement_edit operations.test_subscription_benefit_edit operations.test_subscription_entitlement_edit operations.test_subscription_billing_terms_removal operations.test_subscription_offer_preparation_preview --noinput --verbosity 2
```

**29 tests : 27 PASS, 2 ignorés PostgreSQL, 0 échec et 0 erreur ; 13.665 s hors migrations ; system check 0.** Les deux ignorés sont les épreuves historiques de concurrence sur édition metadata/terms et changement concurrent de positions Benefits, non qualifiées sur SQLite. Le rejeu a réellement injecté les nouvelles sources et deux templates par loader en mémoire (copie de qualification en lecture seule, logging fichier désactivé seulement pour cet essai). Sept blobs de départ ont été vérifiés byte à byte égaux à 45f1 : vues, template, product_read, services, catalog_addition et tests de préparation/conditions. La copie de qualification comporte d'autres écarts indépendants (2 tests Platform et 1 test Catalogue précédemment corrigés, documentation, snapshots Web et Flutter) ; elle n'est pas présentée comme un checkout intégral bit-à-bit de 45f1. Les labels de ce groupe ont été exécutés sans mutation applicative de ces écarts.

Nouveaux parcours : (1) deux Spaces et deux titulaires distincts, premier acquiert la version v1 ; opérateur prépare v2 par route owner, comparaison sans différence malgré identités d'enfants différentes ; édition du quota 8→12 par service owner, retrait de Terms de 0 USD et changement de présentation, modification de la configuration d'une condition interne. Comparaison rend ces différences, ne révèle pas de secret interne dans le partial et n'exécute pas l'évaluateur ; aucun log d'intervention, item, obligation ni décision supplémentaire par GET. L'ancienne confirmation échoue à publier ; la confirmation relue publie distinctement et le second titulaire peut acquérir v2, tandis que v1 demeure liée au premier et son droit effectif initial reste disponible, le nouveau droit est bloqué par la condition modifiée. La comparaison historique pointe ensuite vers v2, et la fiche de v2 courante ne se compare pas à elle-même. (2) Première version sans référence, Plan inactif synthétique, autorité catalogue en lecture seulement, tiers refusé, publication directe refusée et révocation effective.

La qualification n'est ni une réception UX sur navigateur réel (pas de Playwright/axe/build exécuté pour cette tranche) ni un test PostgreSQL de concurrence. Les fusions des preuves et la requalification CI du SHA définitif restent à l'intégrateur.

## Réserves distinctes

F05 désactivation globale d'une offre : le contrat S1 interdit retrait direct de la version courante sans remplacement ; les conséquences de Plan.is_active sur BASE par défaut, renouvellements et transitions engagées demeurent à arbitrer. Aucun bouton de désactivation ni réactivation n'est créé. F03 et F07/F08 de distribution des connexions/protocole, autorité fine, quota, consentement, coût et publication réelle demeurent des arbitrages, et ne sont pas dissimulés par un catalogue fictif. F4/F5 périmètres des référentiels communs, promotions et finance restent soumis à leurs propriétaires. Qualification physique, navigateur, PostgreSQL et CI restent nécessaires. Aucun déplacement de ref ou déploiement.
