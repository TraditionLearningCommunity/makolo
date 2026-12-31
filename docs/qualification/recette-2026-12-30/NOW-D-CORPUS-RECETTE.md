# Lot D — Corpus Now de recette, complément non destructif

Base du code : `b821f1ae7e52d0dfd944b767f5529895d76f4c4f` (#522). Le seed historique reste inchangé : ses 125 Activities, ses 25 Opportunités, ses médias, ses comptes et ses états ne sont pas rejoués par la nouvelle commande. Elle exige les trois personas synthétiques existants du **Mobile Mature** (UUID et marqueur de seed contrôlés). Deux Espaces isolés (créateur/UUID/slug déterministes) sont les marqueurs du complément. Un premier passage crée 124 nouveaux contextes d'activité avec des services propriétaires, non des cartes ou projections. Un passage ultérieur est en lecture seule même si Gilbert a résolu une demande, annulé un dossier ou changé le jour de recette. Aucune réactivation, aucun mot de passe modifié. Une collision ou des marqueurs incomplets refusent une réparation implicite.

## Cas produits

- Profil : 24 Services et étapes courantes préparées par l'opérateur autorisé, 18 Demandes avec horizon de Journey dépassé sans décision, 12 Points structurés nécessitant une réponse ou une confirmation, 12 propositions d'action formulées par la candidate synthétique, 8 Obtentions à réception non confirmée. Quatre occurrences réellement courantes, Journeys confirmées, Makolo Live activé, checkpoint ouvert et entrée en queue par le service propriétaire : deux appels et deux attentes. Six démarches confirmées sans action attendue et un Point informatif sont des contre-exemples. Les fenêtres Live expirent normalement et ne sont jamais décalées sur rejeu.
- Espace collectif « Coordination Now (recette) » : 26 demandes ouvertes, 20 dossiers Services sans assignment examinés par un opérateur ayant un mandat Services explicite, 12 obligations financières externes fictives échues, aucune tentative de paiement, six démarches calmes. Les autorisations sont de véritables Mandates sur les seuls nouveaux objets. Pas de mandat plateforme.
- Médias : trois fichiers générés en image PNG, PDF et texte par le service propriétaire JourneyArtifact, et quatre ressources textuelles par Preparation. L'allowlist officielle des artifacts ne permet pas audio/vidéo ; ne pas la contourner. Corpus historique contient d'autres types, leur présence dans Now sur cette recette n'est pas attestée.

## Commandes Windows

Utiliser le clone #522 déjà migré et **sa vraie base SQLite locale existante, de recette**, pas un environnement de production. Le chemin résolu doit correspondre à la configuration Django. Aucune commande de suppression, reset ou mise à jour de mot de passe. La date de référence de ce nouveau corpus est l'instant réel de son premier passage ; le paramètre historique `--as-of` reste accepté.

```powershell
# Dans le clone Makolo local, dans son environnement Python habituel :
$python = (Get-Command python).Source
if ($env:DJANGO_ENV -eq 'production') { throw 'Production interdite' }
$env:DJANGO_DATABASE_ENGINE = 'sqlite'
$env:DJANGO_DB_PATH = (Resolve-Path 'db.sqlite3').Path
# Si la base habituelle porte un autre nom, utiliser ce chemin exact à la place.
$env:MAKOLO_FIREBASE_PUSH_ENABLED = 'False'
$env:DJANGO_EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
& $python manage.py seed_mobile_mature_demo --as-of (Get-Date -Format 'yyyy-MM-dd') --enrich-now --expected-database $env:DJANGO_DB_PATH
if ($LASTEXITCODE -ne 0) { throw 'Enrichissement Now échoué' }
& $python manage.py seed_mobile_mature_demo --as-of (Get-Date -Format 'yyyy-MM-dd') --report-now --expected-database $env:DJANGO_DB_PATH
if ($LASTEXITCODE -ne 0) { throw 'Rapport Now échoué' }
```

Les options nouvellement introduites vérifient environnement local, moteur SQLite, fichier existant et égalité des chemins résolus, désactivation du push et backend mail local. Aucun appel de paiement. Le rapport parcourt les **vraies** entrées API de chaque contexte avec les continuations du serveur et les permissions du même Profile. Il détecte les identités dupliquées et les reprises cycliques et restitue la couverture explicite. Il signale un objectif de 50 non démontré ; il ne le fabrique jamais. Espace à choisir dans l'application : « Coordination Now (recette) ».

## Preuves exécutées, limites

Environnement cloud isolé, SQLite ; schéma courant synchronisé et fonctions des migrations de données du catalogue d'autorisation effectivement appliquées sur une base neuve, trois personas du seed créés. Il ne s'agit pas de la base de Gilbert ni d'une qualification des migrations historiques. Premier passage réel de la commande **réussi** sans Live (ajout développé juste après) : 120 Activities, 120 Journeys, 24 steps, 13 Points dont un calme, 12 propositions, 12 obligations, 3 fichiers privés. Les données effectivement commises de ce premier passage ont été copiées via l'API SQLite backup. Résultat de la projection #522 initiale, confirmé par deux exécutions : Profile 26 situations, 3 pages, couverture partielle et fin ; Espace 58, couverture partielle, continuation non fournie. Cela met en évidence la troncature du Profil initial et n'établit aucune exhaustivité collective.

Les quatre nouvelles situations Live ont été exécutées sur une copie isolée, avec rollback : le résolveur Ops canonique retourne `queue_called` deux fois et `queue_wait` deux fois. Puis les 13 fichiers runtime des candidats A (`ed1cceefcb6d786d26a7be4fbd5def335aff901b`) et B (`0135435a5ddbf5f9766458decb29811d7f024fd0`) ont été copiés dans le seul checkout Lot D ; les 13 SHA de blobs locaux correspondent exactement à GitHub avant copie. Avec les quatre occurrences Live en transaction (rollback), le parcours API complet réel vérifie l'objectif **au moins 50** :

| Contexte | Situations distinctes | Pages | Couverture finale | Suite | Familles | Dimensions |
|---|---:|---:|---|---|---|---|
| Profile | **78** | 8 | complete | end | 50 Journey, 12 conversations, 12 propositions, 4 Occurrences | 22 actions, 12 décisions, 44 attentes |
| Space | **58** | 6 | partial | end | 26 demandes, 20 Journey, 12 obligations | 26 décisions, 32 adaptations |

Trois médias réellement présents dans le Profile acquis (document, PDF, image). Aucun doublon, garde de continuation cyclique active ; assertion `>=50` sur les deux contextes exécutée et passée. Couverture Space reste **partielle** : épuisement des producteurs parcourus n'est pas preuve d'exhaustivité sémantique des autres domaines. Les tests de non-régression `automation.test_mobile_mature_now_seed` ont été ajoutés pour la conservation des engagements et du mot de passe, l'absence de paiement, le rejeu après annulation, le refus non local, les ordres Live et la lecture API. Leur exécution complète et la migration historique réelle sont encore en cours à ce checkpoint, ne pas les attribuer à ce commit. Aucun PostgreSQL ni recette physique Samsung exécutés, aucune modification de base réelle, aucun déploiement. Les résultats de performance relèvent du lot B et ne sont pas extrapolés à partir de ce seed.

Les rapports du Lot D doivent être intégrés au rapport maître `NOW-ACQUISITION-COUVERTURE-PERFORMANCE.md`.

## Qualification complémentaire

Suite `automation.test_mobile_mature_now_seed.MobileMatureNowSeedTests` : **4/4 réussis**, 149,152 s, schéma courant SQLite neuf et catalogue d'autorisation issu des fonctions de migrations réellement appliquées, avec les 13 blobs runtime A/B identiques à GitHub. Cas : refus d'environnement non local ; faits propriétaires et absence de paiement, médias image/PDF/texte réellement autorisés, deux queues appelées et deux en attente ; lecture API et couverture explicite ; rejeu après annulation et conservation de l'engagement antérieur. L'import du module précédait le renforcement final du test (commit `f470832040cdace9871c01677f659778377bfea8`) : les assertions de seuil >=50, de fin et de médias avaient déjà été exécutées directement sur la copie de recette A/B, avec le relevé 78/58 ci-dessus. Ne pas confondre cette suite avec la campagne intégrale Django/PostgreSQL ; les migrations historiques étaient encore en cours au moment de ce contrôle. Aucun test Samsung.
