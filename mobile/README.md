# Makolo Mobile

Client Flutter local-first de Makolo. Le serveur reste autoritatif pour l'état partagé, la concurrence, Access, Permission, Mandate, Capacity, Payment et les autres décisions sensibles.

## Architecture

```text
UI / Experiences
↓
application / use-cases
↓
repositories propriétaires
↓
Local Core + Remote Core
↓
Sync / Continuity
↓
Native Capabilities
```

Le socle détaillé et ses règles d'extension sont dans `docs/architecture/mobile-production-infrastructure.md`.

## Développement

Flutter 3.47.3 / Dart 3.13.3 sont pinés.

Le formatage Dart a une seule entrée canonique partagée par les développeurs, les agents et la CI :

```bash
cd mobile
bash tool/dart_format.sh write
bash tool/dart_format.sh check
```

`write` applique le formatter réel ; `check` exécute exactement le gate non-mutant utilisé par `Mobile CI`.

Si Flutter/Dart n'est pas disponible dans l'environnement de travail, ne pas reproduire le formatter à la main et ne pas créer de workflow temporaire propre à une lane. Lancer le workflow manuel GitHub `Mobile Format` sur la branche de feature ; il utilise Flutter 3.47.3, applique le même script, vérifie le résultat puis pousse uniquement le commit de formatage nécessaire. `main` est explicitement interdit comme cible.

Boucle de validation normale :

```bash
cd mobile
flutter pub get
dart run build_runner build --delete-conflicting-outputs
bash tool/dart_format.sh write
bash tool/dart_format.sh check
flutter analyze
flutter test
```

Les `*.g.dart` sont générés et ignorés par Git. Drift et json_serializable utilisent le même passage build_runner.

## Configuration

La frontière runtime est `MakoloRuntimeConfig`, alimentée par `--dart-define-from-file`. `config/dev.json` porte désormais la configuration client réelle de l'environnement de développement ; BETA et PROD restent non configurés tant que leurs valeurs canoniques n'existent pas. Aucune valeur serveur privée, clé privée, service account, token administratif ou secret de signature ne doit entrer dans ces fichiers.

```bash
flutter run --flavor dev --dart-define-from-file=config/dev.json
```

Secours PythonAnywhere explicite (pas de failover automatique) :

```bash
flutter run --flavor dev --dart-define-from-file=config/dev.json --dart-define=MAKOLO_API_BASE_URL=https://makolo.pythonanywhere.com/
```

Les profils VS Code Vercel Samsung et Émulateur sont en tête ; les profils Local USB, Émulateur Local et Tailscale conservent leurs surcharges. Préparer Android séparément avant F5 : depuis la racine Windows, exécuter `.\scripts\dev\prepare_android_emulator.bat`. Le script utilise directement Android SDK, démarre Makolo_API_35 en rendu logiciel sans snapshot si absent, attend `sys.boot_completed=1` avec des sondes ADB bornées et ne redémarre pas un appareil existant. Délai de démarrage par défaut : 600 secondes ; options `-BootTimeoutSeconds 900` ou `-Gpu auto` pour un diagnostic explicite. En cas d'échec, inspecter Android avant F5 ; aucun effacement ni redémarrage ADB automatique. **Ne pas alterner les backends sur une même installation DEV contenant des sessions ou données locales** : les variantes partagent `com.makolo.dev` et les stores ne sont pas isolés par origine. Utiliser un appareil/profil Android séparé pour chaque backend, y compris lors du passage depuis l'ancien DEV PythonAnywhere. Ne pas effacer les données, brouillons ou outbox pour effectuer ce changement. Une migration de stockage par origine est un chantier distinct.

Le runtime refuse désormais toute modification du backend ou de son montage API pour une installation liée, avant ouverture de la session, des bases et de l'outbox. La liaison persistante est créée au premier lancement et ne change plus. Une installation historique contenant des données mais sans liaison exige une qualification préalable par l'opérateur : seulement si son backend d'origine est connu et correspond exactement au backend configuré, ajouter au build `--dart-define=MAKOLO_LEGACY_STORAGE_BASE_URL=<URL d'origine attestée>` (sans publier cette surcharge dans une configuration générale). L'option ne permet pas de changer une liaison déjà enregistrée. Si l'origine est inconnue ou si elle diffère, conserver l'installation et ses données, utiliser une installation séparée. Ne jamais effacer le marqueur, les données, les brouillons, les secrets ou l'outbox pour débloquer une migration. Un DEV sans API est également une configuration distincte ; utiliser une installation dédiée. Le passage de PythonAnywhere à Vercel nécessite donc un autre profil Android/appareil ou une migration séparée, pas cette option. Les installations vierges n'ont besoin d'aucune surcharge.


Le DEV courant utilise le backend principal Vercel (`https://makolo-seve.vercel.app/`), MapLibre avec un style configuré par `MAKOLO_MAP_STYLE`, un géocodeur sélectionné par `MAKOLO_GEOCODING_PROVIDER`, Firebase/FCM pour `com.makolo.dev`, Sentry Flutter et la capability de localisation background. Le géocodage accepte actuellement `maptiler` ou `google_maps`; son endpoint HTTPS est explicitement renseigné par `MAKOLO_GEOCODING_ENDPOINT`. Les features consomment uniquement `GeoSearchGateway`. App Links reste désactivé. Les identifiants client nécessaires au runtime DEV peuvent être versionnés ; les secrets serveur restent interdits.

DEV/BETA/PROD, Firebase, Maps, Sentry, App Links et la capability de localisation background sont documentés dans `docs/architecture/mobile-par1a-runtime-configuration.md`.

Ne jamais committer de secret serveur ni supposer une URL de production.

## Stockage

- Drift : projections allowlistées, sync sources, outbox, drafts et metadata de fichiers.
- Staging privé : captures/fichiers en préparation.
- Private Profile file store : actifs locaux durables autorisés.
- Cache média/cartes : reconstructible et isolé par Profile.
- Secure storage : JWT et petits secrets.

Déconnexion ou session expirée retirent les credentials sans effacer silencieusement DB, drafts, outbox ou fichiers privés.

## Android / iOS

L'identité Android déjà approuvée reste `com.makolo`. Le host Android est sous `mobile/android/`. Les plugins actuels exigent au moins API 24 ; MapLibre exige JDK 21 pour la compilation Android. Le bytecode de l'application reste ciblé Java/Kotlin 17.

Validation native :

```bash
flutter build apk --debug --flavor dev --dart-define-from-file=config/dev.json
```

`Mobile Android Build` produit une seule APK debug automatique du flavor `dev` ciblant Vercel, pour les changements pertinents sur la PR #522. Le même fichier conserve les deux noms d'artefact SHA-qualifiés historiques ; la compilation et la sonde de disponibilité DEV restent des jobs distincts. `Mobile APK` est réservé au packaging manuel : Vercel par défaut, ou `pythonanywhere` / `both`, validation `quick` ou `full`, éventuellement une URL API personnalisée sans modification de la configuration canonique. `full` ajoute format, analyse et suite Flutter complète. Les builds DEV manuels fiables depuis main conservent la même signature stable et la vérification Google OAuth que la branche de travail. L'override reste un artefact de recette et ne constitue pas une preuve de cible canonique pour la publication. Toute distribution Firebase exige un dispatch explicite de main au SHA exact, toutes les qualifications exigées réussies, `full`, Vercel seul, URL canonique sans override ; une demande non conforme est refusée, non ignorée. La publication publique reste manuelle ; les artefacts GitHub ne sont pas une distribution publique.

Aucun host iOS n'est présent. Aucun bundle identifier, signing team, provisioning, App Group ou entitlement iOS n'est inventé.

## CI

- `Mobile CI` : sélection du scope réel du diff, validation des scripts de tooling, format canonique, analyze/codegen et tests impactés avec fallback sûr.
- `Mobile Format` : fallback manuel de formatage pour une branche de feature lorsqu'aucun SDK Flutter/Dart n'est disponible localement ; ne cible jamais `main`.
- `Mobile Android Build` : construction automatique unique DEV sur impact Flutter/native/config, artefacts compatibles et sondes DEV indépendantes.
- `Mobile Visual Golden Regression` : design/surfaces visuelles uniquement.
- `Mobile APK` : packaging DEV manuel par cible et checkpoint `full` disponible ; distribution Firebase limitée à main qualifiée et demande explicite.

Un changement backend-only ne lance pas Flutter. Un changement mobile inconnu tombe sur la suite Flutter complète.

## Frontières métier

Le client ne recalcule jamais Readiness et ne crée jamais Permission, Mandate, Access, Capacity ou Payment. Il ne crée ni `/api/v1/mobile/`, ni `/sync/` générique, ni endpoint générique d'upload. Les owners métier possèdent leurs contrats et leur idempotence.
