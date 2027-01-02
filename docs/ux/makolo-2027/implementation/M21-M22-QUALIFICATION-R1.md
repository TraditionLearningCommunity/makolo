# M21–M22 — qualification R1, reprise sur ordinateur/Samsung

**Référence** : PR #522, instantané 59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0 (baseline runtime), candidat rebasé sur P48 `81b747d6535cb51a33ec955d71ac184334cd84c5` (delta P48 uniquement tests et preuves sans chevauchement). Propriétaires et critères inchangés du [plan directeur](README.md), de la [matrice commune](../10-MATRICE-DECISIONS.csv) et du [catalogue](../11-SCENARIOS-QUALIFICATION.md). Mandat du 30 décembre : exécution autorisée, mais pas de production/merge/distribution. Le protocole matériel ci-dessous reste **non exécuté**. Il est le prolongement de MOB-18, pas un nouveau programme.

## Réservations et couverture

| Décision | Fichiers propriétaires relus | Preuves/qualification ciblée (sans confusion avec matériel) |
|---|---|---|
| D05 / M21 | `mobile/lib/app/runtime/backend_storage_binding.dart`, `runtime_builder.dart`, `runtime_close_barrier.dart`, `app_runtime.dart`, `mobile/lib/auth/token_store.dart`, `mobile/lib/app/session_recovery.dart` | `backend_storage_binding_test.dart`, `runtime_close_barrier_test.dart`, `session_recovery_test.dart`. MOB-18 historique : 7+4+14+3 cas ; nouvelle recette de changement d'origine et de vraie installation obligatoire. |
| P2D02 / B204 / M21 | `accounts/api/urls.py`, `accounts/api/views.py`, `accounts/models.py`, `accounts/device_accounts.py`, `mobile/lib/features/auth/account_actions.dart`, `account_chooser_screen.dart`, `auth_repository.dart`, `mobile/lib/network/makolo_api_client.dart`, `notifications/push.py` et `notifications/api/views.py` | `account_session_test.dart` et `core/test_mobile_api_contract.py::MobileMVPAPIContractTests.test_jwt_refresh_logout_and_password_change_invalidate_old_credentials`. Distinction entre fermeture locale, blacklist refresh, changement du mot de passe, révocation PushEndpoint et révocation de session distante. |
| P2D03 / E07 / M21 | `mobile/lib/data/local/encrypted_profile_database.dart`, `makolo_database.dart`, `profile_store.dart`, manifest Android `src/main/AndroidManifest.xml` | `encrypted_profile_database_test.dart` (migration exacte, clé manquante/verrouillée, profils), `migration_test.dart` (v1-v2), `local_database_test.dart` (isolation et outbox). Keystore réel/Android OEM/upgrade N-1/N restent spécifiques au matériel. |
| D06 / B202 / M22 | `mobile/lib/repositories/draft_repository.dart`, `mobile/lib/features/continuity/objective_creation_draft.dart`, `mobile/lib/sync/outbox/`, `mobile/lib/app/launch_preferences.dart`, `session_recovery.dart` | `objective_creation_draft_test.dart`, `space_creation_draft_test.dart`, `shell_recovery_persistence_test.dart`, `lf5_outbox_reconciliation_test.dart`, `outbox_processor_test.dart` : reprise, non-rejeu, identité owner, version et atomicité. Aucune synchronisation universelle ajoutée. |

Source opérationnelle : [MOB-18 Q06–Q08](../../../implementation/functional-completion-2026-12-28/Q06-Q08-MOB18-LIAISON-ORIGINE.md), `mobile/README.md`, `.vscode/launch.json` mode DEV Local USB, `.vscode/tasks.json` ADB reverse. L'autre agent réserve Conversation/Discovery/Reader/interop ; aucune écriture de ces fichiers. Les faits métier restent aux propriétaires. Le delta qualifié est listé à la section 3 ; aucun changement de politique de récupération, rétention, vérité métier, API, migration, kernel ou dépendance.

### Limites identifiées avant recette

- `UserDevice`/ `UserSession` ne sont pas un owner effectif de révocation JWT distante : routes publiques Accounts vérifiées ; `LogoutAPIView` blackliste seulement le refresh fourni et appartenant au requérant. Le JWT access a 15 minutes de vie et le changement de mot de passe invalide les anciennes credentials via CHECK_REVOKE_TOKEN ; ce n'est pas un retrait sélectif de session. `PushEndpoint DELETE` est un owner de transport push distinct.
- Flutter logout actif et retrait compte local ne sont pas synonymes. Le retrait appelle le vault de credentials Access et retire le contexte acteur ; la déconnexion conserve DB, historique, brouillons et outbox. Une révocation distante/offline n'est jamais une promesse d'effacement.
- `BackendStorageBinding.verify` précède préférences, tokens, stores et API. Le marqueur est immutable, clé origine+montage+environnement ; legacy attesté seulement et jamais changement de liaison. Détection par présence, pas inspection de données privées. Les variantes DEV Vercel / PythonAnywhere partagent `com.makolo.dev`.
- Android manifest principal : `allowBackup=false` et `fullBackupContent=false`. Ceci n'est pas certificat d'absence de transfert OEM : la [documentation Android Auto Backup](https://developer.android.com/identity/data/autobackup), rubrique Enable and disable backup, signale les exceptions D2D de certains fabricants depuis Android 12. La base Drift est en version 2 ; chiffrement sqlite3mc, clé secure storage indépendante par Profile. Ne jamais exporter ces clés ou le contenu des bases pour la recette. Déclencher perte de clé/restore OEM uniquement dans un environnement matériel de laboratoire, pas sur le téléphone contenant les vraies données.

## 1. Préparation (ordinateur Windows, environnement de recette uniquement)

Préférer un appareil/test Samsung dédié et un émulateur séparé. **Ne jamais installer N-1/N par-dessus un package de travail ou l'installation personnelle de Gilbert**, même sous un second user Android : les actions d'installation peuvent affecter les applications des autres users ([AOSP multi-user](https://source.android.com/docs/devices/admin/multi-user), section multi-user behavior). Une autre applicationId existante (beta debug isolée, si jamais installée sur cet appareil) peut compléter les essais matériels, mais ne qualifie pas l'identité DEV historique. Pour la recette d'upgrade DEV réelle, appareil dédié ou restauration isolée validée, et signature/versionCode compatibles.

Sur le checkout de recette, noter les SHA exacts de N-1 (artefact précédent réellement identifié, y compris avant le binding pour le cas legacy) et N (candidat). Refaire `git status --short`, `git rev-parse HEAD`, vérifier SHA et empreintes APK. Construire les deux APK sur **le même ordinateur et avec la même clé debug** : ne pas importer de clé privée. Les versions du repo `0.1.0+1` ne suffisent pas pour distinguer N-1/N ; utiliser exclusivement dans cette recette `--build-number` croissant. Ne pas utiliser `-d` pour forcer un downgrade.

Dans une console PowerShell fraîche sans env production (vérifier l'absence de variables fournisseurs et secrets, ne jamais charger .env de production) :

```powershell
# Racine d'un checkout de recette dédié ; chemins à adapter à son environnement existant.
$ErrorActionPreference = 'Stop'
$work = Join-Path $env:TEMP ('makolo-r1-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
$env:DJANGO_ENV = 'test'
$env:DJANGO_DATABASE_ENGINE = 'sqlite'
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
$env:DJANGO_DB_PATH = Join-Path $work 'recette.sqlite3'
$env:DJANGO_MEDIA_ROOT = Join-Path $work 'media'
$env:DJANGO_SECRET_KEY = 'recette-locale-non-production-' + [guid]::NewGuid().ToString('N')
$env:MAKOLO_FIREBASE_PUSH_ENABLED = 'false'
$env:MAKOLO_PUBLIC_BASE_URL = 'http://127.0.0.1:9999'
$env:DJANGO_ALLOWED_HOSTS = '127.0.0.1,localhost'
python manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Migration recette échouée' }
python manage.py check
if ($LASTEXITCODE -ne 0) { throw 'Vérification recette échouée' }
python manage.py runserver 127.0.0.1:9999 --noreload
```

Le serveur est exclusivement synthétique. Créer A/B et C par inscription normale, identifiants et mots de passe de recette, sans vrai e-mail, sans paiement ni appel externe. Cette SQLite ne remplace pas la qualification serveur PostgreSQL de M10. Si une base PG locale de recette existe, choisir son identifiant jetable explicitement plutôt que de laisser un DATABASE_URL ambigu.

Dans une autre console, préparer une configuration de compilation locale (hors dépôt). Pas `config/dev.json` car celle-ci active plusieurs fournisseurs et vise le backend hébergé. Les flags non définis sont désactivés par défaut, à confirmer pour N-1 :

```powershell
$cfgPath = Join-Path $env:TEMP 'makolo-r1-local.json'
$cfg = @{ MAKOLO_ENVIRONMENT='dev'; MAKOLO_API_BASE_URL='http://127.0.0.1:9999/'; MAKOLO_FIREBASE_ENABLED='false'; MAKOLO_SENTRY_ENABLED='false'; MAKOLO_MAPS_ENABLED='false'; MAKOLO_APP_LINKS_ENABLED='false'; MAKOLO_BACKGROUND_LOCATION_ENABLED='false'; MAKOLO_GEOCODING_ENABLED='false'; MAKOLO_ROUTING_ENABLED='false' } | ConvertTo-Json
[IO.File]::WriteAllText($cfgPath,$cfg,[Text.UTF8Encoding]::new($false))
adb devices -l
# Affecter uniquement le numéro de série de l'appareil de recette vérifié.
$device = Read-Host 'Identifiant ADB appareil de recette'
adb -s $device reverse tcp:9999 tcp:9999
adb -s $device shell pm list users
# Vérifier les packages sur tous les users et ne poursuivre que sur appareil dédié.
adb -s $device shell pm list packages com.makolo
```

À chaque checkout exact, depuis `mobile/` :

```powershell
flutter --version
flutter pub get --enforce-lockfile
dart run build_runner build --delete-conflicting-outputs
flutter build apk --debug --flavor dev --dart-define-from-file=$cfgPath --build-number=10001
# N-1 : copier l'APK hors build/ immédiatement (choisir chemin recette)
# N : même commande --build-number=10002 ; même signature.
```

Si ancien N-1 requiert une autre version toolchain, documenter et respecter le verrou du commit. N destiné au cas historique connu, et seulement celui-ci : ajouter `--dart-define=MAKOLO_LEGACY_STORAGE_BASE_URL=http://127.0.0.1:9999/`. Pour tester refus legacy sans attestation, construire N standard (10002), puis build attesté (10003) sur le même patrimoine synthétique. Pour tester autre origine liée, utiliser une adresse différente de recette non connectée au backend réel (p. ex. `http://127.0.0.1:9998/`) et versionCode supérieur. Le retour à l'origine se fait via build de N au même SHA avec versionCode encore supérieur, jamais avec une ancienne application ignorant le binding.

Vérifier avec `apksigner verify --print-certs chemin.apk` (outil build-tools du SDK), certificat commun et `Get-FileHash -Algorithm SHA256 chemin.apk`. Le nom d'application/package et versions doivent correspondre à la recette. Installer N-1 seulement sur appareil vierge de ce package, puis N avec :

```powershell
adb -s $device install -r chemin-vers-candidat.apk
adb -s $device shell am force-stop com.makolo.dev
# Ouvrir Makolo manuellement ; ne pas exécuter pm clear, uninstall, rollback ou extraction secure storage.
```

L'installation `-r` n'est autorisée ici que sur le patrimoine de recette synthétique construit à cet effet. Toute erreur signature/version : arrêter, ne pas effacer. Le test de coupure du processus cible l'application de recette uniquement, jamais les vraies données. Ne pas stocker ou publier le numéro de série matériel, JWT, secrets, QR, adresse privée, données d'une vraie personne.

## 2. Scénarios matériels et critères (non exécutés)

| ID canonique | Gestes, oracles | Verdict attendu |
|---|---|---|
| Q2E07 / Q2D03, V07/08/09/31 | N-1 origine locale attestée : A crée brouillon et intent en attente, fréquence/UUID de recette notée ; B a contenu différent ; fermer, ouvrir sans réseau, remettre en ligne. Installer N standard. Si patrimoine legacy non marqué, blocage attendu avant accès runtime. Installer N attesté supérieur ; relancer, user A retrouve données exactes ; aucun effet owner avant confirmation. Tester arrêt du processus pendant migration au moyen de `am force-stop`, relancer avec même N, ne pas interrompre l'OS/package installer par effacement. | 100% drafts/outbox légitimes conservées selon droits, une seule mutation après confirmation, pas de DB vide/claire ni perte ; absence de preuve de migration interrompue si migration trop rapide (le noter au lieu de falsifier). |
| D05 / Q2D03 | En installation liée N, construire N même SHA cible locale alternative, version supérieure, ouvrir ; vérifier blocage et absence de requêtes sur la cible. Retour au backend d'origine avec N et version supérieure. Confirmer reprise A/B indépendante ; ne pas utiliser une attestation pour accepter une origine différente. | Aucune lecture session/base/outbox avant liaison ; refus utile ; données conservées. |
| P2D03 / B204 | A, écran partagé puis sortie/retour et B : brouillons et historique distincts, aucun document/access/QR étranger; déconnexion et compte retiré testés séparément. Clé manquante/backup OEM : appareil de laboratoire seulement, jamais provoquer perte de clé de comptes réels ; enregistrer si outil OEM refuse sauvegarde ou transfert. | Aucun partage inter-profile ni fausse autorité ; verrouillage avec patrimoine conservé plutôt que reset. Si Keystore réel ne peut être perturbé sans effacer, verdict partiel avec lacune. |
| Q2D02 / Q2B204 | Deux sessions A1/A2 du même compte, A1 hors réseau ; tester retrait PushEndpoint dans les capacités réellement disponibles et logout local ; reconnecter. Puis changement password synthétique depuis A2 ; A1 tente action propriétaire puis reconnexion. B distinct sur A1. | Retrait push ≠ logout distant ; aucun endpoint sélectif actuel ne doit être simulé. Password change doit invalider anciens credentials ; aucune réactivation silencieuse ou action non autorisée. Le délai réel de fermeture locale et retour après 401 doit être consigné. Aucun remote wipe promis. |
| Q2B202 / D06 | A1 compose brouillon privé hors réseau (Dossier/Projet ou Space existant), force-stop, relance, alterne Profile B, revient A1 ; A2 même Profile sur Web/Android ne doit pas voir brouillon privé tant qu'il n'est pas explicitement soumis. Supprimer la connexion avant ACK, rétablir, observer statut exact et réconciliation de la même référence. | Aucune ressaisie, aucun upload implicite, aucune confirmation fictive ; seul résultat owner autorisé se voit depuis A2 ; pas de double mutation ni écrasement. |
| Q2E07 / E07 | Pression stockage/migration sur émulateur dédié : simuler espace limité dans bac à sable contrôlé ; si offre constructeur ne fournit pas méthode réversible, report sur émulateur seulement. | Pas de purge des données légitimes pour libérer l'espace ; erreur récupérable et non trompeuse. |

Deux clients simultanés : utiliser un autre appareil ou navigateur Web de recette sur la même base de test ; ne pas créer de comptes réels pour cette procédure. Pour A hors réseau avec A2 en ligne, interrompre seulement A, par exemple couper Wi-Fi et désactiver temporairement son ADB reverse si USB ; restaurer les réglages initiaux après essai. Le mode avion seul ne garantit pas la coupure ADB reverse. L'outil de mesure doit distinguer UI locale, requête propriétaire et temps de reconnexion.

**Feuille de preuve** : SHA source N/N-1, empreinte APK, versionCode, certificat vérifié (empreinte seulement), modèle anonymisé/API Android, date, scénario, préconditions, étapes, résultats, compte d'intents owner et erreurs, durée/dispersion. Masquer données, tokens et identifiants ; pas de dump/DB/copies de secrets. R1 ne devient vert qu'après résultats effectifs et qualification de la frontière à laquelle il se rapporte.

## 3. Résultats locaux et anomalie de fermeture

**Django : 1/1 PASS effectivement exécuté**, instantané 59f420b, avec test `core.test_mobile_api_contract.MobileMVPAPIContractTests.test_jwt_refresh_logout_and_password_change_invalidate_old_credentials`. Environnement vierge des variables de production, Django settings test, SQLite mémoire, migrations complètes, system check 0 anomalie ; attendu 401 sur anciens JWT et refresh après changement du mot de passe, puis 401 au refresh après logout. Le test rapporte 0,375 s hors création de la base ; warning staticfiles absent sans incidence. Il ne qualifie ni PG ni une révocation sélective distante. Commande : `DJANGO_ENV=test DJANGO_DATABASE_ENGINE=sqlite python manage.py test core.test_mobile_api_contract.MobileMVPAPIContractTests.test_jwt_refresh_logout_and_password_change_invalidate_old_credentials --verbosity 2 --noinput` (base test et HOME/TMP sans données réelles).

**Flutter 12/12 PASS effectivement exécutés** à l'aide du SDK partagé Flutter 3.47.3/Dart 3.13.3, résolution hors ligne avec lockfile inchangé, HOME/TMP de recette séparés : `session_recovery_test.dart` (3), `shell_recovery_persistence_test.dart` (3), `resumable_interaction_store_test.dart` (2), `runtime_close_barrier_test.dart` (4), une seule exécution de 2 s rapportée par le runner après préparation native. Les quatre fichiers sont inchangés. Preuve console disponible ; aucun skip/échec. Ces deux tests existants du store n'attestent pas le chiffrement de toutes les interactions, les migrations de fichiers, ni le comportement concurrent. Les deux sources générées par codegen P50 (1 353 sorties, succès) ont été réutilisées après comparaison exacte des entrées et du lock ; aucune génération redondante. Les tests DB ci-dessous utilisent des clés simulées ; aucun Keystore Android réel. M21/M22 ne doivent pas être marqués intégralement clos tant que Q2D02 (révocation de session distante), Q2D03 (matériel OEM/Keystore), E07 (upgrade), Q2B202/Q2B204 (deux appareils) sont ouverts.

### Qualification complémentaire et corrections

- **85 PASS / 3 FAIL dans une exécution de référence de 88 cas** : `backend_storage_binding_test.dart`, `encrypted_profile_database_test.dart`, `local_database_test.dart`, `migration_test.dart`, `account_session_test.dart`, `api_client_test.dart`, `objective_creation_draft_test.dart`, `space_creation_draft_test.dart`, `lf5_outbox_reconciliation_test.dart`, `outbox_processor_test.dart`. Les trois échecs concernent exclusivement les réponses de création Objectives ; aucune anomalie des tests de base chiffrée, de migration ni de portée n'a été observée ici. Cette exécution n'est pas une suite complète verte.
- Trois sondes de régression du cycle de logout ont été exécutées sur la baseline : **0/3** ; après correction **2 PASS / 1 FAIL**. Deux écarts de séparation Profile et fin de session tardive corrigés. Le troisième, fermeture locale dépendante de la fin d'une requête push optionnelle, demeure **ouvert**, explicitement non compté dans les succès. Les traces synthétiques assainies des deux exécutions sont conservées dans [la preuve comparative](preuves/M21-M22/logout-probes.txt), sans secret, sans suppression d'un test existant. Un changement d'ordre naïf risquerait de compromettre le nettoyage propriétaire ; la révocation distante sélective et un contrat de génération/ordre de cleanup restent à qualifier avant clôture R1. Aucun nouveau endpoint ni mécanisme asynchrone de transfert de credential.
- `mobile/lib/features/auth/account_actions.dart` : contrôler Profile actif avant toute action, borner le DELETE déjà existant à ce Profile, n'invalider le runtime qu'après fermeture locale autorisée ; rétablir la commande si fermeture devenue obsolète.
- `mobile/lib/auth/auth_repository.dart` : Profile attendu optionnel et comparaison/retrait atomique des credentials via TokenStore existant ; nettoyage distant de la session capturée uniquement, sans réinstallation ni callback appliqué à une session déjà remplacée. Aucun changement de serveur, permission ou politique.
- Nouveau `mobile/test/account_logout_scope_test.dart` : dix contrôles déterministes, dont retard de réponse, changement d'acteur, comparaison atomique, nouveau login après retrait, succès normal et transport push indisponible ; assertions sur conservation des accès rapides d'un autre Profile, absence de mutation étrangère et de callback périmé.
- `mobile/test/objective_creation_draft_test.dart` : seul changement de fixture, créer le Completer de réponse dans la zone FakeAsync du POST. La référence créée en setUp hors zone avait laissé le délai pendant et les confirmations non appliquées dans trois tests. Les assertions de non-rejeu, conservation, confirmation et identité restent intactes ; aucune modification de l'implémentation Objective.

**Qualification finale ciblée : 53/53 PASS en une seule exécution (8 s rapportées par le runner après préparation), 0 échec, 0 skip.** Suite de 6 fichiers : dix nouveaux (logout), huit Objectives, sept AccountSession, vingt-deux ApiClient, trois SessionRecovery et trois ShellRecovery. Les trois tests Objectives rouges sont devenus verts sans modification runtime Objectives. Voir [trace finale](preuves/M21-M22/qualification-53.txt). Les résultats se recouvrent avec les deux exécutions précédentes : ne pas les additionner en un total artificiel.

```sh
cd mobile
flutter pub get --offline --enforce-lockfile
# Codegen canonique sur checkout identique, réutilisé et comparé dans cet essai :
dart run build_runner build --delete-conflicting-outputs
flutter test --no-pub --reporter expanded --concurrency 1 \
  test/account_logout_scope_test.dart \
  test/objective_creation_draft_test.dart \
  test/account_session_test.dart \
  test/api_client_test.dart \
  test/session_recovery_test.dart \
  test/shell_recovery_persistence_test.dart
dart format --output=none --set-exit-if-changed \
  lib/auth/auth_repository.dart lib/features/auth/account_actions.dart \
  test/account_logout_scope_test.dart test/objective_creation_draft_test.dart
flutter analyze --no-pub \
  lib/auth/auth_repository.dart lib/features/auth/account_actions.dart \
  test/account_logout_scope_test.dart test/objective_creation_draft_test.dart
```

Format canonique ciblé : **4 fichiers, 0 changement** ; analyse **aucune anomalie** (23,5 s). Linux, code de production testé avec transport synthétique ; aucune recette Android/OEM ni session réelle. La preuve du contrat de fermeture locale au cas push bloqué est encore négative. Les fichiers de reprise non-Drift exigent en outre une vérification dédiée de la confidentialité et de la rétention, sans publier de détails sensibles (revue interne). Ces points et la recette matérielle sont des conditions de sortie de R1 à part entière, pas un résultat acquis. **M21 et M22 demeurent ouverts**, même si les corrections et cas ciblés ci-dessus sont qualifiés. Aucun merge/main, déploiement, base réelle, nouveau test ignoré ou change de contrat métier.
