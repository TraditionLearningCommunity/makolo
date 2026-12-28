# Q05 / R07 — Version réellement choisie et continuité documentaire Web

Base : 245e17bf47a68af5724a75067258b6fa9761bd9a (PR #522, palier 08). Contrat NR0–NR5, rapport de qualification R07a et MOB-08, règles de propriété, services Sharing/SpaceDocument et vues API réexaminés. La bibliothèque, les versions, la visibilité, le partage direct, la révocation, l'archivage et la copie vers Journey existent ; aucun besoin de recréer le domaine. Les chemins API (`versions/<id>/share/` et reuse) et Flutter document detail manipulent déjà l'identifiant de la version choisie. Mark Space possède ses propres actions propriétaires ; aucun changement dans ce lot.

## Écart reproduit

Les formulaires Web de partage et d'utilisation envoyaient seulement destinataire ou Journey et la vue récupérait la version la plus récente au moment du POST. Entre la consultation et l'action, un second gestionnaire pouvait ajouter une autre version ; l'action confirmait un partage ou une copie qui n'était pas la version sélectionnée. C'est un écart de consentement et d'intégrité, pas une politique métier manquante. Sur code originel, le nouveau scénario de partage échoue : nombre de grants version 1 = 0 malgré l'envoi de l'identifiant de la version 1. Le scénario de réutilisation a d'abord été bloqué par un contrat Services plus restrictif (fixture inadéquate, pas anomalie fonctionnelle) ; avec Journey Fulfillment réellement autorisée et affectation mandat Activity, il a échoué sur le fait que `SpaceDocumentUse.document_version_id` correspond à la version 2, pas la version 1. Les deux reproductions décisives sont dans baseline.log (partage) et baseline-reuse-exact.log (reuse).

## Correction

`space_assets/web_views.py` : un petit helper valide l'UUID reçu dans le document exact, déjà filtré par Space et non archivé ; aucun fallback sur dernière version. UUID absent, malformé ou d'un autre document, même Space, renvoie 404. Le service propriétaire partage/réutilise cette version immuable avec ses autorisations existantes. Les handlers de révocation, API, sélection métier, livraison, stockage privé et permissions ne sont pas altérés.

`templates/space_assets/detail.html` : deux formulaires rendent la version choisie visible et soumettent son UUID ; valeur initiale = la version la plus récente au moment d'affichage, choix explicite des versions antérieures déjà permises par le contrat. La liste des partages indique le numéro de version ; pas de URL de stockage. Les anciennes pages ouvertes avant cette correction qui omettent la version sont refusées plutôt que de divulguer un nouveau fichier par défaut.

## Validation réellement exécutée

- Copie privée d'un SQLite synthétique antérieur (273 migrations avant ajustement, zéro utilisateur/organisation, `PRAGMA integrity_check=ok`), base de test isolée, `DJANGO_ENV=test`. Le runner de test a appliqué les migrations nécessaires sur la copie, sans accès à aucun environnement réel.
- Toutes les 13 méthodes existantes et ajoutées de `space_assets.tests` ont réussi (6,648 secondes de tests, aucun skip, Django check zéro anomalie). Le test Web historique transmet désormais la version requise, mêmes assertions conservées. Deux nouveaux tests traversent les routes Web et téléchargement API : sélection v1 → upload concurrent v2 → partage explicite v1 → destinataire exact (octets et cache privé) → tiers non autorisé → révocation → accès refusé ; sélection v1 → v2 créée → réutilisation copie indépendante v1 → JourneyArtifact draft et restreint. UUID absent, malformé ou appartenant à un autre document refusé dans les deux parcours et aucune copie/grant additionnel.
- Tests existants couvrent les refus hors Space, retrait de mandat, archivage, expiration et signatures.
- `git diff --check` OK. Aucun modèle, migration, règle d'autorité, API, Flutter ni code d'intelligence modifié. Pas de test graphique Chromium/Android/iOS ni de PostgreSQL supplémentaire dans ce lot ; les modifications sont limitées au formulaire et au raccordement de décision déjà propriétaire. Ne pas revendiquer une certification totale de NR ou Q05.
- Aucun push, aucune modification de données réelles, aucun nouveau transfert externe.

Patch : q05-space-doc-version.patch. Preuve concise : final.log, baseline.log, baseline-reuse-exact.log. Ne pas publier les bases binaires, fichiers privés synthétiques ni logs secondaires verbeux.
