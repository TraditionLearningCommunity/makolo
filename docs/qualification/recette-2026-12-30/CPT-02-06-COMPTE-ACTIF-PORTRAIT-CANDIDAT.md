# CPT-02 / CPT-06–07 — Portrait actif et contexte de retrait

Le sélecteur des comptes mémorisés affichait uniquement des initiales alors que ProfileAvatarImage et ProfilePortraitStore existent pour le Profil actif. Le raccordement utilise le cache privé déjà autorisé uniquement si l'identité du compte correspond au Profile authentifié actif, en lecture locale (aucun appel média ni lecture portrait pour un autre compte). Pour comptes inactifs et écran sans session, initiales; pas de copie ou migration de portrait privé vers un catalogue public. Les portraits de comptes inactifs restent un reliquat si une référence distincte admissible existe ultérieurement.

Le chemin du portrait utilise désormais le même identifiant injectif ProfilePaths que sa suppression et garde les chemins canoniques existants. Pas de migration de fichiers non canoniques ambigus. La feuille de choix garde le runtime, la lignée d'ouverture et le compte exact pendant confirmation de retrait, activation et retours; une reconstruction change le FutureBuilder et l'epoch. Aucun appel de suppression de compte serveur, changement de données réelles, privilège ou transfert de portrait. Le coffre local et la suppression du compte mémorisé conservent leur comportement propriétaire après confirmation actuelle.

Tests préparés : portrait local actif, changement vers un autre compte puis écran sans session, retrait non exécuté lors d'un changement de runtime pendant confirmation, stockage injectif et effacement exact. Fichiers temporaires de tests seulement, références synthétiques, aucune recette Samsung. Qualification Flutter exécutée ; voir preuves ci-dessous.

## Preuve de qualification à la convergence

Base 2125bacc7b6d1827df86275a9047352e50bae06a, candidat initial 25abf4096fc363026f02d88611727aba59c12235, cinq blobs exacts. Formatage trois fichiers Dart et six infos d'analyse corrigées (blocs conditionnels, garde mounted explicite, import inutilisé). Aucun changement de politique ni affaiblissement d'assertion.

```text
flutter analyze --no-pub
flutter test --no-pub test/account_chooser_presentation_test.dart test/profile_portrait_store_test.dart test/account_chooser_close_test.dart test/account_session_test.dart test/account_logout_scope_test.dart test/profile_file_cleanup_test.dart test/launch_gate_test.dart test/runtime_replacement_test.dart
```

Analyse globale : aucune anomalie. Les huit suites ciblées ont réussi 51/51 tests au premier passage et 51/51 après corrections d'analyse. Avertissement debug Drift d'instanciations multiples dans runtime_replacement_test (bases mémoire de tests), sans échec ; pas de constat de corruption de base réelle. Les trois références CPT restent partielles dans la matrice des 513 observations, car les portraits en contexte inactif exigent une décision sur leurs références admissibles et les autres effets du changement de compte restent à qualifier. Appareil Samsung : vérifier portrait de la session active, initiales pour les autres, bascule hors connexion, dialogue devenu obsolète, retrait local distinct de suppression du compte. Aucune recette physique, aucune donnée réelle ou déploiement.
