# Convergence MC-1 publication/édition Space et décision Now

**Intégration source détachée, qualification combinée NON EXÉCUTÉE.** Le runtime de qualification local a été interrompu et l'environnement réattaché ne disposait plus du checkout de travail ni des outils de test. Les preuves ciblées des lots parents sont intactes dans GitHub. Ne pas présenter ce candidat assemblé comme qualifié avant le rejeu effectif.

## Intégrité Git

Parent commun exact `c6e96f154277fa5614165ce5724ce182d152ab96`.

- MC-1 publication/édition (inclut les convergences dates, recherches, mentions, Q07) : `dd00474b1a1e081a619f6fa5f3dc289934eb7d3f`, arbre `f41d4eab81633f7c9e9ae1957fb6cf97a4c95870`, +4/0 depuis parent commun, 34 fichiers.
- Now/Social, décision éclairée sur proposition : `06edc0165f5e26ffccd96b0900c545aff9ede954`, arbre `6078a8be4f9f87e84995701fc5ab4d19f3ed03fb`, +2/0, 14 fichiers.
- Intersection exacte des chemins de diff : **vide** (48 chemins source distincts). Le nouvel arbre prend dd00474 comme socle et ajoute les 14 blobs exacts du parent Now. Les deux matrices de recettes du parent Now descendent du Q07 et ne sont pas modifiées par l'autre chaîne depuis le parent commun ; elles sont donc conservées intégralement, sans recalcul ni fusion manuelle de lignes. Les deux parents sont conservés ; aucun ref, aucune prod ni donnée réelle.

## Acquis propres aux parents (non attribués au merge)

- [MC-1 publication/édition](MC1-SPACE-EDITION-PUBLICATION-BROUILLONS.md) : 32/32 Django SQLite avec migrations historiques ; 33/33 replay synthétique incluant chaîne quatre archétypes ; 103/103 Flutter, analyse/format, build sans drift et OpenAPI/C0. Publication Activity seule, aucune activation implicite des dates/offres, édition stale et session-bound.
- [Now/Social, décision éclairée](AUDIT-NOW-DECOUVRIR-DEUX-RECETTES.md) : 51/51 Django SQLite sur schéma synthétique avec catalogue d'autorité canonique, 57/57 Flutter, analyse globale et format. Les limites distinctes du consentement sur les faits présentés restent consignées dans son rapport ; aucun élargissement d'autorité.
- [Convergence Q07 / MC-1](CONVERGENCE-Q07-MC1-20270101.md) : 97/97 Flutter, aucune preuve de fusion effective des comptes. [Convergence dates/recherche/mentions](CONVERGENCE-MC1-DATES-RECHERCHE-MENTIONS.md) : 54 Django dont 52 réussis, 2 PostgreSQL ignorés, 47 Flutter, 2 JS et artefacts conformes. Ces preuves ne sont pas réexécutées ici.

## Qualification à reprendre sur le candidat exact

Après restauration d'un environnement isolé et écrivable, récupérer les sources correspondant exactement au SHA de ce merge, vérifier les objets et dépendances verrouillées, collectstatic, Django check, migrations sans drift, OpenAPI + C0, build frontend et comparer `static/dist`. Rejouer au moins les suites Django `organizations.test_space_activity_drafts`, `organizations.test_space_occurrence_drafts`, `organizations.test_space_work_mt3_native_create`, `activities.test_personal_occurrence`, `organizations.test_ws3_space_work_web`, `conversations.test_exchange_stream`, `core.test_z10_cross_surface_continuity`, `social.test_g7_bilateral_network` et `social.test_j0_conversations_preconvergence` avec base de recette isolée et migrations historiques. Distinguer les skips PostgreSQL et le replay synthétique si utilisé. Rejouer Flutter : `api_client_test`, `account_merge_preparation_screen_test`, `space_activity_draft_screen_test`, `space_occurrence_drafts_screen_test`, `space_occurrence_handoff_test`, `space_work_mt7_test`, `space_work_surface_test`, `space_mature_composition_test`, `space_work_commerce_create_test`, `conversation_exchange_stream_test`, `now_owner_action_test`, `now_screen_test`, `now_waitlist_decision_test`, `now_conversation_focus_test`, `account_logout_scope_test`, `architecture_guard_test`, `session_recovery_test` et analyse/format des chemins concernés. Reprendre CI/Samsung/PG selon leurs portes. Ne pas publier une nouvelle qualification sans résultats effectifs et maintenir la sécurité Pillow.

Observation CI sur la référence distante c5b44933 (pas sur le candidat) au moment du travail : 17 succès, blocage Security supply chain (53120931905), CI complète encore en cours (53120931870), Mobile DEV APK réussi. Aucun résultat de ces runs n'est attribué à ce merge. Aucun ref déplacé.
