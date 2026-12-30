# M10 — Me et Passport : qualification de trois résidus

Base détachée `5174bc77da8d709633477eeca5959b61847cf968` (arbre `d2d25811a0d6a33fa596db6d0510011bbbc47e7d`), candidat source `3d571d4e5fa5e098156b2566037efde42e0ac1c1`.

## Reproduction et causes

Job 163374202475, run 52782272348. Rejeu des trois fichiers sur la base exacte : 40 PASS / 3 FAIL, code 1.

- `me_mature_test.dart` : la Map littérale de l'activité est inférée Map<String,String>, puis la fixture tente d'écrire le booléen available. Le test s'interrompt avant la vérification d'absence de média privé ou hors owner. Typage Map<String,dynamic> pour la fixture seulement, toutes assertions conservées.
- `passport_editor_field_rules.dart` : le client accepte un + après une parenthèse et exige le premier chiffre avant les parenthèses locales, contrairement au validateur propriétaire Accounts dans `accounts/models.py::validate_phone_number`. Alignement local du motif autorisé (plus uniquement en préfixe, ponctuation ordinaire admise), mêmes bornes de chiffres et longueur du champ, aucune nouvelle validation d'identité ni règle serveur. Ne prétend pas vérifier un numéro réel.
- `me_passport_visibility_compact_test.dart` : le test cherche le libellé ancien « Informations à renseigner », alors que le même ExpansionTile de réglages sans valeur est nommé « Autres réglages ». Conservation du test ouverture, visibilité de LinkedIn puis repli et absence de mutation API. Cas voisin de passage explicite au privé maintenu. Aucun changement de confidentialité runtime.

Exécution isolée du corps du validateur Python propriétaire, extrait sans modification par AST, avec ValidationError synthétique : 9 valeurs synthétiques ; +243 810-000-000, (081) 000 0000, +243 (810) 000-000 et vide acceptés ; (+243) 810 000 000, 243+810000000, 6 chiffres, 16 chiffres, lettres rejetés. Les tests Flutter couvrent ces cas. Ceci ne remplace ni suite Django ni qualification du serveur complet.

## Qualification

Flutter 3.47.3 / Dart 3.13.3, lock `78781cdbbde54f08185ccd9d1fbc737596ac269d`.

```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/me_mature_test.dart test/passport_editor_field_rules_test.dart test/me_passport_visibility_compact_test.dart
dart format --output=none --set-exit-if-changed lib/features/me/passport_editor_field_rules.dart test/me_mature_test.dart test/me_passport_visibility_compact_test.dart test/passport_editor_field_rules_test.dart
git diff --check
```

**43/43 PASS** (44 s), dont 35 Me, 6 règles et 2 confidentialité. Aucun échec, skip ou timeout. Format 4 fichiers / 0 modifié, diff propre. Analyse statique séparée en cours lors de création de ce document, résultat non consigné.

Les résidus indépendants Occurrence L6 et Journey universal ne sont pas déclarés résolus. Aucun mouvement de ref, aucune donnée réelle, aucun changement de backend/SQL ni déploiement. Suite globale et qualification réelle Android non exécutées ici.
