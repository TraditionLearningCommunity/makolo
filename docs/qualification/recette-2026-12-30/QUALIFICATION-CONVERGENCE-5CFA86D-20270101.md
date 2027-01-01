# Rejeu réel de la convergence MC-1 / Now — 1 janvier 2027

SHA effectivement testé : `5cfa86defc96a1964d093d491c9c58f1054d200b`. Arbre `eab1d65d82324e11f9b9c1466e30850a581ae1c0`. Deux parents `dd00474b1a1e081a619f6fa5f3dc289934eb7d3f` et `06edc0165f5e26ffccd96b0900c545aff9ede954`. Le rapport initial [CONVERGENCE-MC1-PUBLICATION-NOW-20270101.md](CONVERGENCE-MC1-PUBLICATION-NOW-20270101.md) retraçait un assemblage de source sans qualification combinée; le présent rapport enregistre le rejeu, sans réattribuer les qualifications historiques aux descendants.

## Intégrité et environnement

- Restauration de 5 059 blobs suivis Git; 5 059/5 059 vérifiés par SHA Git avant tests, puis encore identiques après collectstatic, build et génération Dart. Aucun accès aux bases utilisateur.
- Python 3.12.16 : environnement isolé, dépendances du requirements.txt effectivement installées, pip check réussi, Django 5.2.20. Ce n'est pas exactement Python 3.13 de la CI.
- Flutter 3.47.3, Dart 3.13.3; archive stable Linux vérifiée SHA256 `988665565cad9091db1baa54bf6d3868bb40e29719592f3c3a164deefd4208e1`. Résolution des dépendances verrouillées, pubspec.lock SHA Git `78781cdbbde54f08185ccd9d1fbc737596ac269d` intact. Build_runner selon README et CI. Un premier lancement Flutter sans fichiers générés a échoué à la compilation; considéré comme erreur de préparation de recette, pas comme RED produit; après génération, rejeu complet ci-dessous.
- Node v24.24.0, npm 11.21.3; npm ci --ignore-scripts, build canonique CSS/JS, comparaison empreintes static/dist strictement identique. Deux tests JavaScript de mentions réussis. Aucun navigateur ouvert.
- Django test SQLite neuf avec migrations historiques, médias/statique isolés, paiements sandbox, push désactivé. Collectstatic 254 fichiers; check et makemigrations --check --dry-run réussis; OpenAPI validé, 12 opérations protégées conservées, 8 fixtures C0 conformes.

## Tests effectivement exécutés

Django : 155 tests nominaux, **153 réussis, 2 ignorés, zéro erreur/échec** (58.894 s d'exécution des tests hors préparation des migrations).

```
organizations.test_space_activity_drafts
organizations.test_space_occurrence_drafts
organizations.test_space_work_mt3_native_create
activities.test_personal_occurrence
organizations.test_ws3_space_work_web
conversations.test_exchange_stream
core.test_z10_cross_surface_continuity
social.test_g7_bilateral_network
social.test_j0_conversations_preconvergence
organizations.test_space_history_transverse
organizations.test_ws4_space_web
core.test_z6_history_api
```

Flutter : **163/163 tests réussis** (22 suites), 44 secondes d'exécution après génération, analyse globale sans issue, format 741 fichiers 0 modification (y compris fichiers générés). Les avertissements de hit test observés n'ont pas causé d'échec; ils ne sont pas une preuve de recette visuelle.

```
api_client_test account_merge_preparation_screen_test
space_activity_draft_screen_test space_occurrence_drafts_screen_test
space_occurrence_handoff_test space_work_mt7_test
space_work_surface_test space_mature_composition_test space_work_commerce_create_test
conversation_exchange_stream_test now_owner_action_test now_screen_test
now_waitlist_decision_test now_conversation_focus_test account_logout_scope_test
architecture_guard_test session_recovery_test history_local_first_test
transverse_retrieval_screen_test space_retrieval_work_navigation_test
access_collection_screen_test access_collection_local_first_test
```

Source seule du merge intacte ; matrices originales et preuves des parents préservées. Comparaison avec c5b44933 : +15/-0, 80 chemins. CI distante de c5b44933 (et non du merge) : 18/19 workflows réussis, contrôle Supply chain Pillow en échec, centrale et APK réussis. Aucun affaiblissement des contrôles, aucune production.

## Limites et prochain contrôle

PostgreSQL, navigateur, APK de ce nouveau SHA, appareil Samsung, réception des anomalies et qualification générale finalisée ne sont pas revendiqués. Les statuts du registre restent à confirmer physiquement. Le SHA résultant de ce rapport et de travaux ultérieurs devra disposer de ses propres preuves ciblées et CI. Aucun déploiement ni fusion main.
