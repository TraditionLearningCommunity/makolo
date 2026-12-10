# Makolo DEV — Firebase App Distribution (Android)

## But

Conserver **Mobile APK** et son artefact GitHub Actions, tout en publiant facultativement la même APK DEV sur Firebase App Distribution pour l'installation sur Samsung sans PC. Ce canal ne remplace pas Mobile CI, les contrôles PR ni la distribution de production.

Le job existant compile `com.makolo.dev`, à partir de `mobile/config/dev.json` (backend DEV canonique). Ne pas rediriger implicitement les tests sur la production.

## Préparer Firebase

1. Utiliser le projet Firebase appartenant à Makolo, ou en créer un sous le compte autorisé. Vérifier que l'application Android enregistrée est **`com.makolo.dev`** (pas `com.makolo` ni `com.makolo.beta`).
2. Dans Firebase Console > App Distribution, activer la distribution et créer un groupe de testeurs (par exemple `makolo-dev`). Ajouter les adresses des testeurs via Firebase (ne pas les committer).
3. Créer une identité de service dédiée disposant seulement des droits nécessaires à App Distribution. Le workflow actuel utilise les credentials JSON stockés dans un secret GitHub ; privilégier ensuite la fédération d'identité (OIDC) pour supprimer la clé longue durée.
4. Fournir une **clé de debug DEV stable** dédiée à ce canal. Sa représentation Base64 constitue un secret : ne pas la committer ni la publier. Le fichier doit être une clé debug Android avec alias `androiddebugkey` et mot de passe keystore `android`, attendu par la configuration Gradle du flavor DEV. Conserver une sauvegarde sécurisée de cette clé : sa perte empêche la mise à jour directe des applications déjà installées.

Configurer sur GitHub, dans `TraditionLearningCommunity/makolo` :

| Type | Nom | Valeur |
|---|---|---|
| Actions secret | `MAKOLO_ANDROID_DEV_DEBUG_KEYSTORE_BASE64` | Encodage Base64 de la clé DEV stable |
| Actions secret | `MAKOLO_FIREBASE_DISTRIBUTION_SERVICE_ACCOUNT_JSON` | Contenu JSON du compte de service Firebase |
| Actions variable | `MAKOLO_FIREBASE_DEV_APP_ID` | Identifiant d'application Firebase `1:...:android:...`, **pas** le package ID |
| Actions variable | `MAKOLO_FIREBASE_TESTER_GROUP` | Alias du groupe App Distribution, créé dans Firebase |

Ne pas transférer ces valeurs à ChatGPT, dans un commentaire PR ou dans les logs.

## Exécution

Le workflow `Mobile APK` reste déclenché par les changements mobiles pertinents après intégration dans `main`, ou manuellement. Il :

1. prépare et compile l'APK DEV ; `github.run_number` fournit un numéro de build croissant au sein de ce workflow ;
2. **publie toujours** l'artefact GitHub (rétention 14 jours) ;
3. sur `main`, avec une signature DEV stable et les quatre paramètres Firebase configurés, téléverse la même APK dans App Distribution et l'envoie au groupe ;
4. sinon conserve le comportement **artefact seulement** et signale que Firebase n'est pas configuré.

Les tests PR continuent de bloquer l'intégration si la CI est rouge. La distribution n'est pas déclenchée depuis une branche PR.

## Recette Samsung obligatoire

- Vérifier identité du package `com.makolo.dev`, URL API et version de l'APK reçue.
- Installer la première version via invitation Firebase ; vérifier les permissions et la connexion.
- Publier une seconde version, vérifier que la mise à jour s'installe **sans désinstallation** et conserve les données privées locales Drift, les brouillons, l'outbox et les fichiers.
- Vérifier connexion interrompue, reprise et notifications ; une invitation Firebase n'est pas une confirmation de validation métier.
- Si une APK DEV antérieure a une autre signature, une mise à jour en place est impossible. Prévoir **une transition explicite et sauvegardée** plutôt que désinstaller silencieusement et perdre les données locales.
- Ne jamais exposer dans Firebase des données réelles, des secrets serveur ni des QR sensibles.

## Limites

Firebase distribue des APK ; il ne compile pas Flutter et n'effectue pas de hot reload sur l'app déjà installée. Le workflow doit terminer sa compilation. Pour les évolutions de backend compatibles, l'application déjà installée peut recevoir les changements via API sans nouvel APK.

Documentation : https://firebase.google.com/docs/app-distribution/android/distribute-cli
