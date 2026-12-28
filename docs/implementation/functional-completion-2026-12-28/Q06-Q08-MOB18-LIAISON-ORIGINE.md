# MOB-18 / R13 — séparation d'origine d'une installation mobile

## Constat vérifié dans le code

Les variantes Vercel et PythonAnywhere utilisent `com.makolo.dev`. La session courante, les comptes à accès rapide et l'identifiant d'appareil ont des clés sécurisées propres à l'installation, sans origine. La base chiffrée, la clé de chiffrement, l'outbox, les médias et fichiers privés, les préférences et les QR locaux sont isolés par Profile, pas par serveur. Deux serveurs peuvent avoir les mêmes identifiants. Le bootstrap propriétaire ouvrait la session et les bases de données avant de constituer l'API avec la configuration courante. Le risque est donc réel : une session, une intention différée ou un fichier appartenant à une origine pourrait être consommé dans l'autre. Aucune fuite entre les deux serveurs réels n'a été provoquée.

## Correction

`BackendStorageBinding` relie, une seule fois, les données de l'installation à l'environnement et à l'URL API canonique, y compris le montage de l'API. Le runtime refuse avant les préférences, la lecture de session, les contacts réseau de l'API propriétaire, les bases, la construction du SyncEngine ou de l'outbox. Les appels à l'API et le chargement du runtime authentifié ne commencent pas en cas de refus. Le worker Android existant reste borné et ne réalise pas de sync hors de cette racine.

Le marqueur est conservé dans le répertoire support, écrit et vérifié avant ouverture du runtime, sous sérialisation et verrou de fichier. Il ne contient aucune donnée utilisateur ni secret. Un marqueur différent, illisible ou corrompu ne peut être remplacé automatiquement. Les erreurs de stockage sont fermées par défaut. Le refus non transitoire ne déclenche pas les nouvelles tentatives automatiques Riverpod qui masqueraient la solution sous l'écran d'attente ; les autres échecs conservent leur politique précédente. L'interface explique la conservation des données et le recours à l'installation liée ou séparée.

- Première installation vide : liaison automatique à la cible configurée.
- Installation historique non liée : présence de stockages existants détectée sans ouvrir les bases ni lire les secrets. Ne pas attribuer les données à la configuration actuelle par défaut. L'option de compilation `MAKOLO_LEGACY_STORAGE_BASE_URL` doit être utilisée uniquement pour l'URL d'origine réellement attestée par l'opérateur, égale à la cible actuelle. Aucune surcharge dans les configurations générales.
- Installation déjà liée : une attestation legacy, même égale à une nouvelle cible, ne peut jamais modifier la liaison existante.
- DEV sans API : configuration distincte ; ne pas la réutiliser pour un backend.
- Changement réel de serveur : autre appareil/profil Android, ou chantier de migration complète explicitement autorisé.

Aucune suppression de données, de session, de brouillon, de clé, d'outbox ou de média ; aucun nouveau schéma Django ou Drift, aucun fournisseur. Voir le mode opératoire dans `mobile/README.md`.

## Qualification bornée

Flutter 3.47.3/Dart 3.13.3, packages offline et fichiers générés réutilisés. Tests de fichiers locaux temporaires, clés sécurisées simulées (pas de secrets réels), construction du runtime refusée avant une seule lecture de token, deux cibles Vercel/PythonAnywhere (aucune requête), mêmes ID, retour à l'origine précédente, marqueur altéré, échec du stockage, legacy non attesté ou incohérent, plusieurs vérifications concurrentes, montage API et environnement distincts. Les assertions historiques de remplacement de runtime et fermeture DB restent inchangées.

- 7/7 tests `backend_storage_binding_test`, dont la détection réelle des fichiers et test de présence de clé de compte.
- 14/14 tests `runtime_config_test` inchangés.
- 3/3 tests d'interface `runtime_replacement_test` après correction de l'erreur non transitoire.
- 4/4 tests `runtime_close_barrier_test`.
- Analyse Dart ciblée sans anomalie ; format canonique contrôlé.

**Limites opérationnelles :** aucun essai d'installation APK sur téléphone, de stockage Keychain/Keystore réel ni de réinstallation d'une vraie version ancienne. L'origine des installations antérieures ne peut pas être déduite du patrimoine non marqué ; l'opérateur doit l'établir ou préserver l'installation séparément. Cette garde n'est pas une migration multi-origine ni une protection contre le root du système, la suppression externe du marqueur ou une rétrogradation volontaire vers une ancienne application qui ne le contrôle pas. Il faut qualifier ce mode opératoire avant distribution aux utilisateurs historiques, sans effacer leurs données.
