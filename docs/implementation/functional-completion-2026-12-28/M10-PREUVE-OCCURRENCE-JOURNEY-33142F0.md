# M10 — Derniers deux résidus Flutter historiques : Occurrence / Journey

Base détachée de réconciliation `33142f0c88963bd06723816e3186d2b70cfaad30` (arbre `2ab2517eecc022f5d1f545f7665dca54e2ac2d9b`), candidat source `2f258d0e710c6aff8bd1d6f7b13c952f94dd859b`.

## Reproduction et causes

Job historique 163374202475, run 52782272348. Rejeu des deux fichiers sur base exacte : 14 PASS / 2 FAIL, code 1. Les erreurs sont identiques aux logs CI.

- Occurrence L6 : la fixture utilise un conteneur demandé 360/940 × 690 sous écran Flutter par défaut 800 × 600, et MediaQuery artificiel de taille non renseignée, puis recherche deux textes directement après le premier frame. Elle ne qualifie pas réellement le grand viewport ni la visibilité dans un ListView lazy. Le renderer owner `features/occurrence/occurrence_experience_content.dart` est inchangé : cartes participant/organisateur, action scanner disabled si remoteActionsAvailable est faux. Nouvelle fixture fixe les deux tailles réelles 360/940 × 690, DPR1, texte 1.6x, vérifie largeur mesurée, texte exact de lecture connue, défilement et hit-test des deux libellés, disponibilité du bouton, callback jamais exécuté en tapant le scanner désactivé, aucune exception. Ceci démontre l'accessibilité de chaque responsabilité par défilement, pas une obligation que tous éléments soient simultanément visibles sans défilement sur un petit appareil.
- Journey Universal : l'ancienne fixture n'indiquait pas de fuseau owner. Le contrat [Journey N3 §5](../../ux/journey-n3-specification-implementation-2027-pr522.md#5-temps--jour-n--jour-j--jour-j-n) interdit le marqueur Jour J si fuseau absent/invalide, et son ouverture sans admission propriétaire. Date civile et timezone UTC explicites dans la fixture ; absence de fuseau explicitement testée (aucun marqueur ni ouverture), date passée passive malgré callback owner, jour présent sans admission passif, jour présent avec admission callback exact une fois. Le widget est démonté pour libérer son timer. Aucune modification du calcul temporel ni des mécanismes de droit.

## Qualification

Flutter 3.47.3 / Dart 3.13.3, lock `78781cdbbde54f08185ccd9d1fbc737596ac269d`.

```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/occurrence_continuity_l6_test.dart test/journey_universal_composition_test.dart test/occurrence_experience_content_test.dart test/journey_time_presentation_test.dart
dart format --output=none --set-exit-if-changed test/occurrence_continuity_l6_test.dart test/journey_universal_composition_test.dart
git diff --check
```

**26/26 PASS**, 24 s : 5 Occurrence L6, 11 Journey Universal, 4 Occurrence Content, 6 Journey Time. Aucun échec, skip ou timeout. Format 2 fichiers / 0 modifié, diff propre. Analyse statique séparée en cours lors de création de ce document, résultat non consigné.

Les 25 résidus du run historique ont maintenant fait l'objet de corrections et qualifications ciblées distribuées entre les candidats successifs (Space 9, Journey Lot C 6, Trust 5, Me/Passport 3, Occurrence/Journey 2). Cela ne remplace pas la CI du composite final ni la qualification physique ; aucune nouvelle suite globale exécutée, aucune ref modifiée, aucun runtime ou SQL modifié dans cette tranche, aucune production.
