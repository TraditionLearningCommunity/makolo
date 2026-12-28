# Qualification d'intégration ciblée — palier 03 (28 décembre 2026)

Base palier 02 : 5a6b869ee2fcf15ac2d64cc147fba9fd71652b74. Environnement uniquement synthétique local. Les travaux A/B/M-SLAB sont distincts. Aucun déploiement, aucune donnée réelle, aucun fournisseur IA ni fusion de compte réelle.

## PostgreSQL 16.2 réel, extension pg_trgm 1.6

- Palier 02 : sur une base réellement migrée, 229 méthodes exécutées ; 228 réussies et un skip justifié car injection d'une exception spécifique SQLite. Contrôles de concurrence PostgreSQL maintenus.
- Palier 03 : migration additive sharing.0010 exécutée localement, manage.py check et makemigrations --check --dry-run réussis. Premier lot sur base de test conservée : 36 erreurs de setup, toutes dues au catalogue des rôles système absent après le flush TransactionTestCase précédent (24 space-owner, 12 activity-manager). Ce n'étaient pas des résultats de parcours. Pour la reprise, vérification du nom exact de la base test locale, absence d'utilisateurs et de mandats, restauration uniquement des 20 rôles système, 84 permissions et 179 liaisons, provenant d'un schéma SQLite synthétique déjà migré. La recette n'a créé aucune autorité arbitraire.
- Deuxième exécution corrigée de l'environnement : 77 méthodes, 75 réussies, une ignorée SQLite, une erreur réelle PostgreSQL. replace_resource tentait un verrou FOR UPDATE sur l'occurrence optionnelle d'une jointure externe. Verrou ciblé sur Resource et Activity non nullable; nouvelle vérification du mandat après verrou. Le test préexistant est conservé, un nouveau contrôle occurrence préserve scope, provenance et refus d'un tiers.
- **Exécution finale intégrée : 78 méthodes, 77 réussies, 1 skip SQLite**, 61,476 s. La nouvelle Course de deux confirmations concurrentes Mark produit un seul document, une version, et les octets d'origine. Le remplacement de ressource sans occurrence et avec occurrence est validé; la concurrence checkout gratuit reste validée. Tests sur Mark, Preparation, commerce MT5, Accounts et checkout, pas qualification globale de tous les domaines.

Commandes : dans une base PostgreSQL de test isolée correctement initialisée, sans clés fournisseurs, utiliser `python manage.py check`, `python manage.py makemigrations --check --dry-run`, puis `python manage.py test core.test_mark_receipt_continuations core.test_mark_space_document_concurrency sharing.test_mark_inbound_bundle organizations.test_space_work_mt5 accounts.test_account_merge_preflight accounts.test_account_merge_preparation accounts.test_account_merge_indirect preparation.tests commerce.test_native_activity_checkout_api`. Lors d'un --keepdb après flush, réinitialiser le catalogue des rôles système versionné, non les autorisations métier d'individus.

## Flutter

SDK canonique, résolution des dépendances réelle, génération Drift & DTO avec build_runner. Les deux générés sont ignorés Git. Contrôle format exact et `flutter analyze --no-pub` : 0 issue. Les tests ciblés exécutés sur copies indépendantes sont 48 Mark, 65 Q05/Work/Appuis et Commerce, 17 Access/Q06, 1 Journey artifact. Les preuves exactes sont dans preuves/palier-03. Le nombre de fichiers formatés inclut les générés et ne mesure pas la couverture. Tests de l'interface Flutter locale, pas Android sur appareil. Une suite globale de 265 fichiers de tests a été lancée, résultat non final à la date de ce rapport. Les éventuels échecs sont à qualifier, non à masquer.

CI GitHub : précédents workflows action_required, aucune certification distante. Une analyse sans erreur et ces simulations de parcours ne démontrent pas l'achèvement des huit lots.

## Étapes restantes

Poursuivre les comportements non implémentés ou non raccordés (notamment autres propriétaires Mark, gestes collectifs et économiques, continuations Journeys/Access/Requirements, préparation finale de fusion et décisions propriétaires), vérifier les parcours de bout en bout avec droits, transitions/révocations et réconciliation. Examiner les erreurs Flutter globales une à une sans réécrire des acquis ni contourner les permissions. Les intégrations avancées d'intelligence demeurent reportées. Aucun déploiement ni main.
