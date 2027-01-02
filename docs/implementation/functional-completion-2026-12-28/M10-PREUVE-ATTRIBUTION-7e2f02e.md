# M10 — Rejeu effectif de l'attribution humaine des Points

Base PR #522 7e2f02ed43468542c035e4ca9c53640e755f0548. Reprise des deux constats et du candidat be3bb68 documentés dans [M10-REPRISE-STATIQUE-2136f6e.md](M10-REPRISE-STATIQUE-2136f6e.md) et [M10-DIAGNOSTIC-MOBILE-2136f6e.md](M10-DIAGNOSTIC-MOBILE-2136f6e.md). Ces documents étaient déjà présents et identiques au HEAD ; aucun écrasement de travaux parallèles. Les deux blobs Dart candidats ont été confrontés à 2136f6e et 7e2f : mêmes blobs de base, zéro collision. Aucun code M25/F3 ni changement d'autorité.

## Reproduction RED sur HEAD publié

Flutter 3.47.3 / Dart 3.13.3, cache local, pub get offline, test no-pub concurrency=1. Les deux tests originaux ont effectivement exécuté et échoué :
- represented Point names the person and shows Space separately : Patrick absent.
- own represented Point remains attributed to a person : Vous absent.

Le candidat affiche le libellé auteur déjà présent dans la projection propriétaire et le contexte de l'Espace séparément. Le nom peut s'enrouler ; le CTA profil et action secondaire restent distincts, aucun accès ou nouveau rôle. Les deux assertions originelles sont conservées, deux cas nouveaux : Point personnel et largeur 320/texte 1.6 avec validation des callbacks. Une première reprise a obtenu 4/4 PASS mais l'analyse signalait une info `use_null_aware_elements`; correction syntaxique Dart >=3.13 (élément nullable `?headerActions`) équivalente. 

## Rejeu et qualification finale

Objet code/test `48d70d2e3bb1c1cb809b736813b03a4889f01d8a` ; arbre exact local `9768d143cc72ca1b0dc1f2ec2725da99034ed2eb`.

Le premier test additionnel UX Point n'a pas chargé, faute des fichiers ignorés générés makolo_database.g.dart et projection_meta_dto.g.dart dans la copie. Les artefacts locaux réutilisés proviennent de la reproduction précédente documentée ; les deux fichiers source générateurs et pubspec.lock ont été comparés octet pour octet, identiques. Pas de modification d'artefact suivi, pas de nouveau graphe. SHA256 des deux sources :
- makolo_database.dart `43a6795b9574ade063bdb5fbcbad9d978440186108b0c351e7f281698d2b9808`
- projection_meta_dto.dart `69df756e074cc2d8c5c1eb2805731eb1980b77b3cfd9d5ba052a5e4ffcd4f39d`
- pubspec.lock `726c13218e3947d328754215ace9f26981ed23d4ff748a2233261d6229c7b912`
- artefacts ignorés `30d4773a30b7064d06045be456b96033034b0f967398ff48b39a6291c340a800` et `dcc5972313364761e18c88d4c4078b0c20381ad6cdf78d7173abfc721f1b2d8e`.

Rejeu exact final :
```sh
flutter test --no-pub --concurrency=1 test/conversation_person_context_test.dart test/conversation_point_ux_test.dart
flutter analyze --no-pub lib/features/continuity/conversation_point_presentation.dart test/conversation_person_context_test.dart
```

**9/9 PASS**, exit0 : 4 attribution (2 originaux + 2 nouveaux) et 5 UX Point (composer, long reply étroit, poll/menus, question libre inline, legacy local read-only). Analyse 2 fichiers : **No issues found**, 8,5 s, exit0. Le précédent échec de chargement du test UX n'était pas un échec métier, il est conservé comme diagnostic d'environnement.

Deux seuls blobs modifiés + ce rapport, aucune ref/main, production, Android réel ou suite globale qualifiés. Les autres échecs Mobile restent distincts. Le texte visible restitue la personne et le contexte existants, pas une nouvelle vérité métier.
