# Convergence ciblée MC-1 : dates, recherche Métier et mentions

Branches de travail détachées dans #522. Intégration en source sans déplacement de ref, sans migration, sans BDD réelle ni déploiement.

## Parents et preuve de convergence

Parent commun : `33556c5ee02800702d0460e2e3ee1a6e1c8a2bc4`, arbre `aa79f57cb382267661e750eea12503308eb0bf37`.

- Chaîne recherche Métier et mentions : `66cb01c33e128ba36973a7f53906aaea440c37f9`, arbre `de5b05e041c20f18193204b9741d6e00edbaad21`, +4/0 depuis parent commun, 23 fichiers.
- Dates Activity/Occurrence Space : `c2ed388c485af6a30f6198fb18290c370344ce17`, arbre `7e7fbdb660d5a32d7f342c8f35b89aec8cee60e7`, +1/0, 21 fichiers. [Preuve de lot](MC1-SPACE-DATES-BROUILLONS.md).

Intersection exacte des deux ensembles de fichiers modifiés : `mobile/lib/app/router.dart` uniquement. En particulier, `organizations/api/space_work_projection.py` (dates), `organizations/space_work_web.py` (recherche Web), `space_work_collection_screen.dart` et `space_work_surface.dart` (recherche Flutter) ne se chevauchent pas dans les changements. Les sources et les matrices des recettes restent conservées.

Les trois versions exactes du routeur ont été récupérées/vérifiées : base `af984d2f0049321b9fbf553b210e76220555ec1b`, recherche `9fb65acaddff27eba9b45fe3e73935efc2681a0e`, dates `50afb314e1f5856685e0305c956b8ef9acdc58fe`. La fusion textuelle 3-way sans conflit a donné `1debda9be6eae3744fd76c676ed043641bc6bffc`. Diff contre 66cb : unique import de l'écran des dates et ajout de sa route native `/space/:slug/work/activities/:id/occurrences`. Diff contre c2ed : seul passage des paramètres initialQuery/initialTitleOnly à la collection Métier. Les routes et leurs contrôles d'acteur existants restent présents, ni substitution d'un des routeurs à l'autre, ni élargissement de permission. Les 22 blobs non chevauchants de 66cb et les 20 blobs non chevauchants de c2ed correspondent octet pour octet aux objets distants ; les 42 blobs sont conservés dans leur version de parent respectif. L'arbre de 66cb est le socle de convergence, les dates sont ajoutées par leurs blobs qualifiés exacts et le routeur fusionné. Les deux parents sont conservés.

## Qualification du candidat assemblé

- Django : replay SQLite avec migrations historiques complètes, 54 tests au total (52 réussis, 2 ignorés, aucun échec ni erreur), 19,195 s après création de la base de test isolée. Suites `organizations.test_space_occurrence_drafts`, `organizations.test_space_work_mt3_native_create`, `activities.test_personal_occurrence`, `organizations.test_ws3_space_work_web`, `conversations.test_exchange_stream`. Les deux tests de concurrence `test_distinct_concurrent_sends_get_distinct_sequences`, `test_same_intent_concurrent_replay_is_one_message` sont ignorés explicitement : preuve de verrou Exchange requiert PostgreSQL. Passage synthétique distinct du schéma courant avec fonctions de seed canoniques droits et abonnements : 54 tests, 52 réussis, mêmes deux ignores, aucun échec/erreur, 20,573 s ; ne pas substituer cette preuve à celle des migrations.
- Flutter : 47/47 PASS sur six suites `space_occurrence_handoff_test.dart`, `space_occurrence_drafts_screen_test.dart`, `space_work_mt7_test.dart`, `space_work_surface_test.dart`, `space_mature_composition_test.dart`, `conversation_exchange_stream_test.dart`. Analyse Dart des 14 fichiers concernés : aucune issue ; formatage canonique des 14 fichiers, zéro changement.
- JavaScript : Node v24.24.0, syntaxe `static/js/conversations-messaging.js` valide ; `node --test tests/javascript/conversations-mentions.test.cjs` 2/2 PASS.
- Frontend : package-lock vérifié identique à l'environnement de dépendances déjà installé (blob 8776bd4bc17b333cde482921a4cd950647a0e0a3), exécuté `npm run build` en copie isolée. Code retour 0 et diff récursif du dossier `static/dist` avant/après vide ; aucun blob de build à remplacer. Collectstatic exécuté sur environnement de recette : 2 statiques copiés, 252 inchangés, 1 159 post-traités.
- Django `manage.py check` sans problème ; `makemigrations --check --dry-run` : aucune modification de schéma. OpenAPI généré/validé ; 12 opérations protégées préservées et validation 8 exemples de surfaces C0 réussie.

Les preuves historiques des parents restent propres à leur SHA, non transférées automatiquement. Les tests ici sont des vérifications locales ciblées à partir des blobs des deux lots, non une qualification intégrale de toute l'application ni une recette physique. Aucune preuve PostgreSQL concurrente, navigateur réel/Samsung ou CI distante du merge. Publier/éditer les Activity generic Space représente une tranche ultérieure distincte. Maintenir les restrictions de sécurité actuelles et contrôles de CI, conserver les limites documentées dans les rapports des parents.
