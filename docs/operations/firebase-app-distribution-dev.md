# Makolo DEV : Firebase App Distribution sur PR #522

Objectif : publier **en complément** des artefacts GitHub Actions une APK Flutter DEV installable sur Samsung, sans PC ni recherche d'artefact. La compilation cloud reste nécessaire. Ne pas modifier la production ni les ressources d'autres projets.

## État initial

- Projet Firebase existant : **Makolo DEV** (`makolo-dev`), à ouvrir dans la console.
- Flavor Android cible : `com.makolo.dev`.
- Workflow existant : `.github/workflows/mobile-apk.yml` sur `fix/discover-a-continuation-context-20261014`.
- L'APK Vercel PR #522 et l'APK PythonAnywhere gardent leurs artefacts GitHub. Firebase ne reçoit que la variante **Vercel DEV**, et seulement à la demande.

## Configuration Firebase et GitHub

Dans Firebase Console > Makolo DEV, vérifier l'application Android `com.makolo.dev`. Ouvrir App Distribution, activer le service et créer un groupe de testeurs (alias choisi par l'administrateur). Ajouter le compte Google utilisé pour tester depuis Samsung.

Dans GitHub > dépôt Makolo > Settings > Secrets and variables > Actions, renseigner sans publier leurs valeurs :

| Nature | Nom |
|---|---|
| Variable | `MAKOLO_FIREBASE_DEV_APP_ID` (ID Firebase de type `1:...:android:...`) |
| Variable | `MAKOLO_FIREBASE_TESTER_GROUP` (alias de groupe créé dans Firebase) |
| Secret | `MAKOLO_FIREBASE_DISTRIBUTION_SERVICE_ACCOUNT_JSON` |
| Secret | `MAKOLO_ANDROID_DEV_DEBUG_KEYSTORE_BASE64` |

Utiliser un compte de service dédié aux droits minimaux App Distribution. Ne pas envoyer la clé JSON dans le chat. Préférer à terme une identité fédérée sans clé longue durée.

La clé de signature Android DEV est un debug keystore stable (`androiddebugkey`, mot de passe standard `android`) fourni à tous les builds destinés aux mises à jour Firebase. Sauvegarder cette clé hors Git. Une APK ayant une autre signature ne peut pas mettre à jour l'installation existante sans une transition explicite (risque sur les brouillons et les données Drift). Les builds debug déjà installés peuvent être signés différemment.

## Lancer une distribution

Dans GitHub Actions > Mobile APK > Run workflow, sélectionner la branche **`fix/discover-a-continuation-context-20261014`**, puis :

- `backend_target` : **vercel**
- `distribute_firebase` : **true**
- `validation_mode` : **full** pour le premier essai

La version de build utilise `github.run_number` pour croître au fil de ce workflow. L'artefact GitHub est toujours publié. Un échec Firebase apparaît explicitement, sans prétendre que l'APK a été distribuée.

La variante PythonAnywhere demeure téléchargeable via les artefacts ; Firebase reçoit exclusivement Vercel lorsque l'option est activée.

## Recette Samsung

Installer la première APK via Firebase App Distribution ; publier une deuxième version et confirmer l'installation **sans désinstallation**. Vérifier que les données privées, les fichiers locaux, brouillons et intentions restent présents, que le serveur pointé est le bon et que les fonctionnalités locales continuent de fonctionner sans réseau. Ne pas déclarer le canal validé avant ce test.

Le projet Firebase ne doit pas créer de nouvelle source d'autorité métier : Django reste propriétaire des états partagés, Flutter/Drift reste local-first.
