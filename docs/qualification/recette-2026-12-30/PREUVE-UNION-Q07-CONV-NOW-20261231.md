# Preuve de réconciliation Q07 / Conversations / Now — convergence finale

Base exacte : `f51a8b72f49bda2fd483c2a657f8d72f6f2a6299` ; candidat code détaché `4ec4ae84f43523545ba8cfe1fa4cf76607c0e698` ; arbre `338f48de0cd930c5dd1cddfc44d16c403d2ee4d5`. La branche de travail #522 n'est pas modifiée par ce contrôle.

## Réconciliation réelle

Trois deltas sont repris par leurs OID exacts, à partir de leurs parents respectifs : Q07 v14 `988981fec7de8dbd2d522c0f99bba187a27f55b1` (16 chemins, parent 6694139), CONV34/35 `81f0912e10aa5b4fdfb355b3eef37205b7a16a27` (3 chemins, parent 2bbd81e), R05 final `477ba7d3097cacaa9df49f95d6255663280a6754` (5 chemins, parent 46d931e). Sur les arbres complets, 24 chemins distincts, zéro conflit de contenu ou mode, zéro collision de préfixe et 24/24 blobs exactement conservés. Tous les autres chemins sont inchangés. Base 5004 blobs, union 5010. Aucune reprise de l'ancien candidat R05 3f81ec0. Les cinq OID d'origine de R05 sont identiques entre son parent et f51a8b.

Le diff de `core/api/personal_projections.py` sur f51a8b ne touche que deux hunks de focalisation d'un Point owner déjà admis et conservation du handoff Web précis au lieu d'un fallback, sans recalcul/élargissement des admissions. Tous les mécanismes Now search/filtres/continuation de la base sont conservés.

| Chemin | OID Git exact dans l'union |
|---|---|
| `accounts/merge_plan.py` | `f04ade8885c3a7dc02778eba8f8e4b0660930f1e` |
| `accounts/test_account_merge_open_to_choices.py` | `aef77ccddc315199e1f71cd6081b607d0425c702` |
| `accounts/test_q07_asset_originals.py` | `b1e2eddd5b5f79a1e1529a57fa1a43d874553f92` |
| `accounts/test_q07_bookmark_dispositions.py` | `d520d33601c7ab6a31d9556d2472a13a7bb124d2` |
| `accounts/test_q07_credential_preservation.py` | `f0448d76de36b2c41cb71b2a0347bba19624737c` |
| `accounts/test_q07_financial_originals.py` | `b4b6d1cb20e611c7d09dbf19f14680a673209b54` |
| `accounts/test_q07_funding_originals.py` | `e0820e40fffa8aff61514071fc7f8b368e40600e` |
| `accounts/test_q07_group_transmission.py` | `9682d6f9d83fee2179f815098559c408ff90fe6f` |
| `accounts/test_q07_identity_declarations.py` | `ea22364ace9762b9b9a1e2793d0c42cf381bfc41` |
| `accounts/test_q07_identity_evidence.py` | `7d46a2d1f26afa774f450a76de15c4f36937d2e0` |
| `accounts/test_q07_identity_revision.py` | `72444dc869e405b89a6755821c27d79287bae2c5` |
| `accounts/test_q07_mandate_review.py` | `ce6149658a5eed2a77a06c1619e89aa8975ac04b` |
| `accounts/test_q07_preparation_ack.py` | `81dbada0a7db64aa6059cb3f6a5c7a9c23a67213` |
| `accounts/test_q07_relation_review.py` | `e574b5b5e3dfb66d2b3421eab01dd7a1a3b3201e` |
| `accounts/test_q07_recognition_originals.py` | `086a4fc2fdc5cd1923c4324b3c89fdf2a8f67be1` |
| `docs/implementation/functional-completion-2026-12-28/Q07/RECOGNITION-ACTOR-ORIGINAL-V14.md` | `dfeac08c037424003fbc1e74a4f20683ee6367f7` |
| `mobile/lib/features/continuity/conversation_exchange_sheet.dart` | `fcbbc3446465d427a42191aa639140dbbb12335f` |
| `mobile/test/conversation_exchange_stream_test.dart` | `944cec6ddef3ec169636ee27d6103ff899903357` |
| `docs/qualification/recette-2026-12-30/CONV-34-35-RECHERCHE-ECHANGE.md` | `a4d38c26d878c8361da7605abb433150d6d1fe7e` |
| `core/api/personal_projections.py` | `ec5bc20ee85a7a977da8a1c0c8c113f2233929d6` |
| `core/test_now_conversation_focus.py` | `0823c844c36e7dc5273f39f645dba283d93782e8` |
| `docs/qualification/recette-2026-12-30/CONV-R05-NOW-POINT-EXACT.md` | `dd11361c5b13cea0e505d1737234c675ecc10ae4` |
| `mobile/lib/navigation/deep_link_resolver.dart` | `93433358be5f417a92f1a9c9f063ffc543e37be6` |
| `mobile/test/now_conversation_focus_test.dart` | `f36972005d3d391ce45ecf67529be721f9c395b9` |

## Qualification effective

La copie locale backend correspond à **3262/3262 blobs non documentaires et non mobiles** de l'arbre union, vérifiés par SHA Git. Python 3.12, Django 5.2.20 et requirements épinglés, environnement restauré après perte de l'ancien projet cloud ; aucune ressource payante. SQLite de test isolé créée puis détruite, migrations historiques exécutées par runner. Une tentative préalable à R05 final a été arrêtée pendant les migrations (aucun test compté).

Commande ciblée :

```text
manage.py test [tous les modules accounts.test_q07_* et accounts.test_account_merge_*]
recognition.tests
core.test_now_targeted_search core.test_now_acquisition_performance
core.test_now_continuation core.test_now_conversation_focus
organizations.test_space_now_domain_signals
conversations.test_exchange_stream conversations.test_exchange_directory
conversations.test_contact_start_api conversations.test_j5_contact_routes
conversations.test_c3_conversation_details
core.test_z7_mark_api organizations.test_mark_mature_contract
core.test_now_web_acquisition_presentation
```

**Résultat 250 tests nominaux, 238/238 exécutés réussis, 12 ignorés**, 0 erreur et échec, 40,415 s pour le corps des tests, sortie runner 0 et contrôle système sans anomalie. Les tests reproduisent les refus attendus de permission et conflits métier ; aucune de ces réponses n'est une anomalie de suite. Les budgets d'acquisition Now restent 32 requêtes SQL à la première page et 24 en continuation sur 50/100 situations, couverture de 90 situations et jeton maximal 1996 octets dans les tests de qualification.

Les preuves individuelles restent conservées dans [Q07 v14](../../implementation/functional-completion-2026-12-28/Q07/RECOGNITION-ACTOR-ORIGINAL-V14.md), [CONV34/35](CONV-34-35-RECHERCHE-ECHANGE.md) et [R05](CONV-R05-NOW-POINT-EXACT.md). Les 82 tests Flutter distincts du candidat R05 et les preuves du candidat CONV34/35 restent des preuves de ces candidats, pas une exécution de l'union. **Flutter union non exécuté**, SDK disparu lors de la réinitialisation cloud. PostgreSQL, CI distante et recettes réelles demeurent à qualifier. Aucun changement de workflow, déploiement, distribution ou fusion de comptes. Aucun résultat ne ferme artificiellement Q07 ou les deux registres Samsung.
