# P50 — Qualification du Passeport personnel, validation et identité

**Base** : PR #522 [81b747d](https://github.com/TraditionLearningCommunity/makolo/commit/81b747d6535cb51a33ec955d71ac184334cd84c5), runtime identique au parent 59f420b. Lot M10, clôture ciblée des cinq résiduels de `mobile/test/me_profile_privacy_test.dart`. Pas de nouveau parcours Makolo 2027 ni changement de politique métier. Source CI : [Mobile 52620514524, job 162834512799](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620514524/job/162834512799).

## Reproduction locale et causes

Flutter 3.47.3 / Dart 3.13.3, Linux, checkout isolé et données synthétiques. Résolution des dépendances conforme au lock, codegen canonique réussi (1353 outputs), SDK et cache partagés avec P49/M21. Génération et compilation sérialisées après constat de pression mémoire. La suite complète du fichier historique reproduit **1 succès, 5 échecs** : deux scrolls vers éléments non montés, groupe Contact absent du viewport initial, exception controller de l'identifiant et cascade Focus dans le dernier test avec bouton non monté. Aucune exemption ni test désactivé.

Les quatre cas instrumentaux nécessitaient de sélectionner le vrai Scrollable de la ListView du Passeport, faire défiler jusqu'aux véritables champs/actions, et attendre la fin du geste. Les contrôles ajoutés exigent que les cibles interactives soient hit-testables. Les libellés non interactifs restent contrôlés par présence, champs et actions propriétaires par vraie interaction. Les fixtures rétablies spécifient `email_verified`, conformément à `accounts/api/serializers.py:UserDetailSerializer`, et décodent la représentation JSON `MockRequest.body` déjà utilisée ailleurs au lieu d'imposer un type String à la donnée transport. Le clavier est défocalisé avant le geste de défilement vers la sauvegarde pour permettre la normalisation sur perte de focus.

**Défaut runtime réel** : `MeProfileScreen._changeIdentifier` détenait le TextEditingController et le libérait dans son `finally` après la résolution de `showDialog`, qui précède la sortie visuelle de la route ; le champ encore monté utilisait un contrôleur déjà disposé. La modale interne `_IdentifierEditorDialog` détient désormais son contrôleur dans son State et le libère au démontage effectif. Les mêmes règles de normalisation et de validation, état réservé, annulation et endpoint propriétaire restent inchangés ; aucun délai arbitraire. Le test renforce la vérification de l'annulation (aucun PATCH, identifiant d'origine conservé, aucun problème de démontage), puis réouverture, refus de l'identifiant réservé, enfin PATCH unique avec la valeur normalisée et identifiant confirmé. Le contrôle de l'adresse e-mail en lecture seule est conservé.

Les qualifications intermédiaires négatives ont été conservées dans la preuve : 2/6 initialement, puis 18/19 incluant la régression Moi hors ligne ; le dernier échec provenait du choix du libellé Site web au lieu du vrai TextField pour le contrôle hit-testable.

## Verdict

Commande exacte effectuée depuis `mobile/` après résolution et génération :

```sh
flutter test --no-pub --reporter expanded --concurrency 1 \
  test/me_profile_privacy_test.dart test/me_secondary_offline_test.dart
bash tool/dart_format.sh check
flutter analyze --no-pub lib/features/me/me_profile_screen.dart \
  test/me_profile_privacy_test.dart
git diff --check
```

**19/19 dans une seule exécution (6 + 13), 11 s rapportées par le runner : zéro échec, zéro skip.** Les contrôles incluent le refus de saisie locale invalide et la normalisation HTTPS avant PATCH unique, conservation des éditions après erreur serveur, genre modifié sans envoi birth_date inchangé, visibilité indépendante du Passeport, contrôles de lecture seule propriétaire, projection privée offline, changement de Profile, brouillons locaux et absence d'export privé depuis un simple résumé. Format canonique de **685 fichiers, 0 modifié** ; analyse ciblée 2/2 sans anomalie. [Journaux synthétiques reproductibles](qualification-19.txt).

Périmètre de modification strict :
- `mobile/lib/features/me/me_profile_screen.dart`, blob `b7844fd4f6f199a07ad1f80902e87dd200355fe6` ;
- `mobile/test/me_profile_privacy_test.dart`, blob `cc5c811277b3002d5a86ac4efd9256fd08d15506`.

Contrats contrôlés : `docs/architecture/account-identity-consolidation.md`, `docs/architecture/profile-passport-visibility.md`, `docs/ux/Makolo_UX_Moi_Identite_Capital_Personnel_Contrat_Consolide_2026-10-08.md` : identité et mutations relèvent d'Accounts ; la projection privée n'est pas la projection publique, aucune présomption de droit, champs privés hors divulgation. Ce palier ne modifie ni politique de partage, ni modèle, ni migration, ni backend, ni API contractuelle. Aucun paiement/donnée réelle, déploiement ou modification de main. Suite générale CI et recette physique Android non attestées par ce seul lot.
