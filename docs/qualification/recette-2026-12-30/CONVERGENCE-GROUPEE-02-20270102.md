# Convergence groupée 02 — continuités owner et native

Base gelée du premier regroupement `32b442afad4d604b2a214521ca6f77f67755f36e`, arbre `277099dfa32ec1e3b1e0253ec8abb9231eee5889`. Cette deuxième tranche reste détachée ; elle ne modifie pas la référence de la PR #522, ni la qualification du premier regroupement. Aucun test exécuté sur cet arbre combiné par le coordinateur.

## Provenance et limites

| Lot | Référence exacte | Preuve attribuée |
|---|---|---|
| Conversations native | `aa2ae22a4ea35218d8496012a0f577aafa900375` (reconstitution exacte du commit local `90c93ac47d833d89758ba152aab39176aa77eefe` sur cette base) | 5 blobs d'origine identiques, rapport prolongé de 6 lignes sans effacement ; formatage Dart réalisé, 3 tests préparés, pas exécutés ici. Les 35/35 SQLite et 35/35 PostgreSQL concernent le précédent owner/Web, pas ce client. |
| Now mobile | `797ac2d0f96322289f796889a00b43f214aff69d` sur `c93c2330295fe61fa575cc8a6ea56ae8d78b36ba` | Dart 3.13.3 formatage réalisé ; 4 nouveaux contrôles de reprise et header naturel préparés. Aucune exécution Flutter dans cette tranche. |
| Commerce G3 puis Education G2 | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` (4 commits sur `af3285829cb34c67a2976e2c0c2d3358e815376c`) | 37/37 puis 51/51 SQLite migrations exécutées avec overlay exact des fichiers concernés, arbre de copie non attesté globalement, groupes non cumulables ; Flutter formaté/tests préparés. |
| Réservation autonome G1 | `ec3485e0a77813ffb434e44d5f2ea7356dac4e1c` (code `a7f6bdef9fa08fb1d90d59be8f75eba1542a6bb0`, sur `57ed95dbcc3a9cc990c5650b374eb970db399bed`) | 2 succès SQLite + seul résiduel 1/1 après correction de la fixture d'expiration, code applicatif inchangé ; 3/3 ciblés par conservation des acquis, pas un nouveau run global. |

La couverture G1 concerne la réservation autonome Generic/Community bénéficiaire Profile avec autorité Requests VIEW exacte; demande réelle non expirée, refus et rejet du rejeu distincts d'un accès/paiement. G3 parent Commerce distingue Activity publiée et offre activée par son owner. G2 Programme publié ne planifie ni Session DRAFT, ni inscription, ni Live. Les verticales, financements, admission, récurrence et lieu restent distincts. La continuité native Conversations ne crée pas de demande ou droit fictif ; les suites reçues/envoyées restent indépendantes et liées à l'acteur. Now préserve les résultats en panne de transport, sans vrai vide ni calme extrapolé.

## Recollement exact

32 occurrences de chemins, 31 distincts avant ce document. Aucun autre chemin partagé. Les 30 chemins non communs ont été comparés au blob du parent exact ; aucun écart de base. Deux rapports MC1 ont perdu uniquement leur ligne vide finale pour la propreté Git. Le rapport Conversations est un appendice dont le préfixe est byte-identique. Les autres blobs sont inchangés par l'intégration. La projection propriétaire `organizations/api/space_work_projection.py` est le seul fichier commun : base `f04a10f6cc5a0cf6b8e340a2cecd052f27074834`, G2/G3 `475b15b61c967c1164dfc0a23b842a7623567664`, G1 `c9ea60f052939ddf7bb76b6cb01007e4ed0528d3`, résultat `350637992f3c27f13d03e4a287c8e1e1f400a374`. LCS exact, chaque série de hunks reproduit seule le blob source, aucune intersection (indices 0-based demi-ouverts; troisième valeur = nombre de lignes ajoutées). G2/G3 `[[1211,1211,1],[1216,1217,2],[1219,1219,4]]` ; G1 `[[5,6,1],[24,24,1],[835,835,9],[836,839,4],[840,840,1],[851,851,4],[863,864,1],[867,868,3],[870,872,2],[874,875,1],[876,877,0],[878,878,11],[887,888,1]]`. Fusion ordonnée de ces hunks uniquement, 1302→1336 lignes. Aucun droit ou règle inventés par le regroupement.

## Qualification ciblée à exécuter après la première tranche

En environnement jetable avec fixtures synthétiques et véritables migrations ; réutiliser le SDK Flutter verrouillé, analyse et format en vérification, aucun fournisseur ni paiement réel. Exécuter ensemble les suites avec intersections dédupliquées, conserver refus, tests de concurrence PostgreSQL et gardes actuelles. Ne pas multiplier les relances globales.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test organizations.test_space_activity_drafts organizations.test_space_occurrence_drafts organizations.test_space_work_mt3 organizations.test_space_work_mt4 organizations.test_space_work_mt5 commerce.test_native_activity_checkout_api.ActivityCheckoutAPITests
# PostgreSQL synthétique : mêmes six labels sur base test fraîche (ne pas assimiler SQLite à PostgreSQL)
# Mobile, dossier mobile :
flutter analyze
flutter test --no-pub test/conversation_contact_start_test.dart test/conversation_mature_repository_test.dart test/conversation_person_context_test.dart test/now_progressive_acquisition_test.dart test/now_screen_test.dart test/now_modernization_test.dart test/dynamic_header_navigation_test.dart test/space_activity_draft_screen_test.dart test/space_occurrence_drafts_screen_test.dart test/space_work_surface_test.dart test/space_retrieval_work_navigation_test.dart
```

Vérifier les routes Web G1/G2/G3 et retours dans le navigateur headless local, sans annoncer une recette visuelle ou appareil à partir des seules assertions Django. Les preuves des précédents lots ne deviennent pas celles du SHA combiné. Préserver les gates existantes en CI ; appareil Samsung, réseau/cycle réel, confirmation transactionnelle réelle et droits révoqués en conditions d'usage restent des validations distinctes. Aucun déploiement ni ref déplacée.

## Manifeste exact des 31 blobs hors ce document

| Chemin | Blob final | Provenance |
|---|---|---|
| `activities/space_activity_draft.py` | `93980a4aa9371abe875ed56e9c0adbaa9d116c8e` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `docs/qualification/recette-2026-12-30/CONV-B-R01-DEMARRAGE-PERSONNEL-MOBILE.md` | `9e90b24c03ef66c90e1a4b18a46dcaf7b454e23d` | `aa2ae22a4ea35218d8496012a0f577aafa900375` |
| `docs/qualification/recette-2026-12-30/LOT-METIER-RESERVATION-G1.md` | `72f21be1b959de0af0b18123fc41f5a7d9692d57` | `ec3485e0a77813ffb434e44d5f2ea7356dac4e1c` |
| `docs/qualification/recette-2026-12-30/MC1-SPACE-DATES-BROUILLONS.md` | `343619dcf6fdfe891725fe01f71ecc144114e358` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` ; retrait ligne vide finale seul |
| `docs/qualification/recette-2026-12-30/MC1-SPACE-EDITION-PUBLICATION-BROUILLONS.md` | `97e888464b8f66d0d454525b24732a7d9f9a0177` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` ; retrait ligne vide finale seul |
| `docs/qualification/recette-2026-12-30/NOW-MOBILE-CRITERES-CONTINUATION-20270102.md` | `32e185316af8998ad82ba58caabb50fdbd93fb8b` | `797ac2d0f96322289f796889a00b43f214aff69d` |
| `journeys/selectors.py` | `46610f4797d3564fb6f946d0ff21c624de009851` | `a7f6bdef9fa08fb1d90d59be8f75eba1542a6bb0` |
| `mobile/lib/features/continuity/conversation_repository.dart` | `1fd401b9bfd8c4eefb65d2655dbba71dea9118bb` | `aa2ae22a4ea35218d8496012a0f577aafa900375` |
| `mobile/lib/features/continuity/conversation_screens.dart` | `0d672c515e7be805baedba92fdd13715921f80ad` | `aa2ae22a4ea35218d8496012a0f577aafa900375` |
| `mobile/lib/features/continuity/conversation_start_screen.dart` | `22fe2271e7e209589a8388c4ec95e0619cd869b4` | `aa2ae22a4ea35218d8496012a0f577aafa900375` |
| `mobile/lib/features/now/now_screen.dart` | `f86c9b0ed743f4310fece08db0d61c7acb0cf61e` | `797ac2d0f96322289f796889a00b43f214aff69d` |
| `mobile/lib/features/space/space_occurrence_drafts_screen.dart` | `46f8ada43d65cf3267fa74cae20fd0c3e0adfdf1` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `mobile/lib/features/space/space_work_create_activity_screen.dart` | `89795dc6549dd598a3a8506e9c6a99b28c51e163` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `mobile/lib/features/space/space_work_owner_actions.dart` | `f3f16f0b806b8781c2b3da77287feeec970d1125` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `mobile/test/conversation_contact_start_test.dart` | `0a912a1644e0d62169d4b80b2567d97cee859517` | `aa2ae22a4ea35218d8496012a0f577aafa900375` |
| `mobile/test/now_progressive_acquisition_test.dart` | `d881c30ea91a1bf397436e21e68689956d9e67a6` | `797ac2d0f96322289f796889a00b43f214aff69d` |
| `mobile/test/space_activity_draft_screen_test.dart` | `8eff15e0870c7ae83908045525483b06c1e69e2b` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `mobile/test/space_occurrence_drafts_screen_test.dart` | `e63a441c418debaa2a443eae10bbd9aed35d656a` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/api/space_activity_drafts.py` | `b183a23bff0f345338025587267b785006197076` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/api/space_occurrences.py` | `dbed5e885a9ac97286ed799fd853a811b6b3a589` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/api/space_work_projection.py` | `350637992f3c27f13d03e4a287c8e1e1f400a374` | G1 + G2/G3, recollement disjoint vérifié |
| `organizations/space_activity_draft_context.py` | `e945dddf56fa0ac73daa46ec190377b607b661b4` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/space_activity_draft_web.py` | `aee6118acbefba5d561a647aa43bb508e97fdbc8` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/space_occurrence_web.py` | `7fe2aeb3eda798ac8444b085f661e37a23b06b53` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/space_work_g2_web.py` | `1dac1ff1b5a8ea2b2063794e54681f631ad25224` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/space_work_g3_web.py` | `d62248ed590ba515a12ee3b0fb2db1530cec77f5` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/test_space_activity_drafts.py` | `0afa291aae01ec0e8aa394c2f2133976215c3535` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/test_space_occurrence_drafts.py` | `7de0809687a7a5ade5fc7a6dfd928cc8b66cad4d` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `organizations/test_space_work_mt3.py` | `ddc6408a342c2935e7180d379ef0a0693e42402a` | `a7f6bdef9fa08fb1d90d59be8f75eba1542a6bb0` |
| `templates/organizations/space/work_occurrence_dates.html` | `e1b1c52cfe4a6176a61a033824fd40e32cd74495` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |
| `templates/organizations/space/work_occurrence_form.html` | `1380fe7c4c132009414a8561b252c68405c5541e` | `44f7eb9ec5a68e06d8d9ad90b9b72724b863502e` |

## Qualification locale réellement exécutée de cette tranche

Source exacte bdacc85423d76f6b6f6fa72f237d5a0fb25e51de checkout propre et git diff --check conforme. Python 3.13.5, Django 5.2.20, Pillow 13.1.0, exigences identiques au groupe précédent : check et dérive migrations propres, migrations SQLite complètes, six suites indiquées ci-dessus **77/77 PASS**, 38,977 s hors migrations, zéro échec/erreur/skip. Ces tests incluent la réservation G1 réellement raccordée et les parcours Commerce/Éducation distincts ; ni planification opérationnelle, ni paiement réel, ni recette physique.

Flutter officiel 3.47.3/Dart3.13.3, lock identique et deux fichiers générés réutilisés à partir du premier groupe avec entrées de génération identiques. Tous les 11 fichiers Dart modifiés formatés sans diff. Analyse initiale : trois diagnostics d'accolades (Conversations), correction seule mise en forme des blocs dans ff28e90997980ad78ca102bb6666d60e04ae72ca. Tests ciblés initiaux **125/127 PASS**, deux régressions de retour des critères Now (Profile/Space) révélant que le caret du champ réappliquait une remontée à 16 px après restauration de l'offset précédent ~940 px. Correctif de restauration différée et gardée par génération/contexte, aucune modification de contrat, critères ou collection, dans 73d065a74430b22ee58387f6cd258f2fe02dec03. Suite Now complète 19/19 PASS réellement chez l'intervenant, assertions initiales inchangées, couvre les deux cas (ne pas additionner aux 125 réussites). Journal intervenant SHA-256 f3ec0ddd7f96e5a33505e2144c2db26fae7cf5a3339cda0c43ccaaaa9b93cc. Root : nouveau contrôle officiel de format sur les trois fichiers correctifs 0 changement, `flutter analyze --no-pub` **No issues found**, 56,7 s.

Les preuves sont par arbres compatibles exacts, pas une affirmation d'un nouveau passage complet de toutes les 127 assertions après correction. La qualification CI globale, PostgreSQL, navigateur et Samsung restent distinctes. Cette tranche ne déplace ni référence #522 ni main. Le premier regroupement et ses corrections de contrat CI doivent d'abord être intégrés; conserver les deux tranches et ne pas écraser les modifications communes de Work.

### Blobs correctifs postérieurs
- mobile/lib/features/continuity/conversation_screens.dart : 1b1b3ec80d387ec9e2d93278966f0b2d366c1bf6 (ff28e909)
- mobile/test/conversation_contact_start_test.dart : 242bc31d97e80d885b89c23b0643c343c3a11d4c (ff28e909)
- mobile/lib/features/now/now_screen.dart : 2943a38ab97f545ae2bce9947a8ee4372b14b6e5 (73d065a7)

## Recollement sur le premier lot effectivement publié

Base #522 vérifiée `2c8ac3e5c353d0451f448a0f0ecb04bcfb0a078a` (premier groupe et corrections de contrat CI). Depuis `32b442afad4d604b2a214521ca6f77f67755f36e`, le premier groupe publié porte six chemins additionnels de tests/preuves, aucun n'intersecte les 32 chemins de la chaîne groupée 02 `e31dbf1fcf619cbf0df3cddb68a658dadd71470e`. Comparaison stricte des blobs initiaux et de la base publiée : 32/32 concordants. Conservation des corrections F2 Subscription, F18/F22 Notifications, Recognition et de leurs preuves par non-chevauchement, sans reconstitution du code. Les 31 blobs hors rapport proviennent exactement de la chaîne qualifiée ; ce rapport ne reçoit que le présent complément.

La matrice existante des deux recettes est actualisée à périmètre borné : 37 observations sur 513 (33 identifiants distincts), anciennes lignes, constats et preuves conservés, aucune nouvelle validation physique. Blob CSV `e2eb1b970d8b89338ca2c6fdd824f95682507d3c`. Ne pas confondre le G1 réservation autonome désormais raccordé avec la couverture des verticales et des obligations de paiement restantes. Le reste des 476 lignes est inchangé. Les résultats SQLite 77/77 et Flutter 125/127 puis Now19/19 sont ceux des candidats exacts précédents, pas une nouvelle CI de l'union. Les événements, requêtes et preuves d'opération restent propriété de leurs domaines. Les nouvelles CI de la base publiée doivent achever leurs contrôles utiles avant publication de ce regroupement. Aucun déplacement de branche, aucune fusion main, aucune migration ou opération réelle, aucun déploiement.
