# Nous/Ressources : lecture groupée et bornée des usages de médias

Base `2fccfbbef3dba68ad8b73604c03df0f67a66cff3`. Optimisation autonome de l'accès aux données pour la famille PresentationAsset de Nous/Ressources. Contrats owner : `organizations/api/space_us_resources_projection.py`, `presentations/media_models.py`, `space_assets/services.py`. Aucun droit, action, fichier, profil, modèle, migration, cache partagé, transaction commerciale ou politique de visibilité modifiés.

## Cause et intervention

La collection d'assets est limitée à 20 (+1 témoin de continuation), mais chaque asset rendu exécutait une requête indépendante d'usages non retirés, ordonnée `-updated_at,pk` et limitée à 20 **avant** le contrôle individuel owner `can(ACTIVITY_VIEW)`. Les contrôles restent nécessairement indépendants de la propriété de l'asset comme document d'Espace.

Regrouper seulement la lecture de ces candidats sur les parents présents dans la page effective (pas le +1 témoin). `Prefetch` Django d'une collection sliced [:20] établit un bornage par parent (fenêtre SQL, partition par FK asset). La fenêtre non-retirée et l'ordre exact sont identiques, le résultat stocké dans un attribut temporaire spécifique à la projection. Aucun changement de related manager ni de contrôles owner : la boucle `can(ACTIVITY_VIEW)` s'exécute sur chaque candidat identique, après la fenêtre comme précédemment. N'ajoute pas les candidats des autres assets, ni des usages retirés, ni des candidats après la vingtième ligne. La preview mono-asset conserve son accès initial direct (seule la fonction de préparation du queryset est partagée). Les autres familles et compteurs restent inchangés.

## Mesures sur vrais appels HTTP isolés

Fixture de 21 assets, dont 20 ont 2 usages et le dernier 25. Un usage historique retiré très récent par asset doit rester exclu. L'ordre des parents et usages est déterminé avant l'appel. Première page : 20 assets (1×20 +19×2 usages non retirés), seconde : 1 asset (2 usages). Les tests contrôlent chaque ID et ordre, titre/compteur fondés sur le premier usage, exclusion retired, no-store, pagination, et exactement les objets ORM matérialisés. Pas de fichier réel ni envoi.

| Appel | SQL relatifs à PresentationMediaUse | SQL total | Objets usages matérialisés |
|---|---:|---:|---:|
| Première page (20 assets) | 20→1 | 268→249 | 58→58 |
| Continuation (1 asset) | 1→1 | 25→25 | 2→2 |

Gain de 95 % des requêtes médias et 7,09 % des requêtes totales dans ce témoin à 20 assets ; aucun gain supplémentaire revendiqué sur la continuation. Les 20 candidats/asset et nombre d'objets matérialisés restent identiques, le contrôle owner par activité demeure majoritaire et **n'a pas été optimisé**. Pas de prétention d'amélioration latence PostgreSQL ou production sans mesure.

**Témoin d'autorité légitime** : utiliser les services existants d'octroi synthétique de l'entitlement custom_roles, de création d'un rôle et d'attribution de Space/Activity Mandate ; le gestionnaire d'asset ne possède pas tous les droits de lecture Activity. Un droit Activity réel à l'intérieur de la fenêtre et un autre après la 20e ligne, avec absence de droit sur d'autres candidats. Le résultat expose exclusivement l'usage autorisé **dans** la fenêtre, sans remplir artificiellement la page avec celui autorisé au-delà. Ce test fonctionnait déjà RED et est conservé GREEN. Les chemins de prévisualisation du fichier privé, retrait de mandat, refus de lecteur non gestionnaire, données personnelles et documents distincts sont contrôlés par la suite historique. Ne pas confondre la propriété d'un asset avec l'autorité sur ses usages.

## Qualification

Les blobs exacts de projection, vue, modèle media/asset, services space_assets et authorization et tests historiques ont été vérifiés sur la base ci-dessus. Deux copies indépendantes d'une base de test SQLite synthétique avec 285 migrations enregistrées. Settings dérivé uniquement pour TEST.NAME isolé et keepdb ordinaire ; migration depuis zéro non attestée.

- RED : 2 tests, un échec attendu du coût SQL media 20≠1 après assertions payload/ordre/volume, et témoin d'autorité PASS, 1,699 s.
- GREEN : **15/15** (2 nouveaux + `organizations.test_space_us_resources`), 8,642 s, system check sans erreur. Un log « owner unavailable » vient d'une panne volontaire du test historique, dont l'assertion de couverture et absence de faux succès réussit.
- Compilation Python des 2 fichiers. SHA256 journaux RED `75f0b9ed818c8c726e64b917c38086b9e3b3092a2c6b1a4a63f302ea09b1349f`, GREEN `67217f024092be1e5881d85b0a0f2955c32b6a29196d4b57bd4ca5e0ab6e0317`.
- PostgreSQL non exécuté localement (pas de serveur disponible). Le test de fenêtre utilise ORM Django standard (sliced prefetch nécessite support des window functions, PostgreSQL et SQLite les supportent dans les versions du projet) ; la qualification exacte sur PostgreSQL demeure requise. Pas de navigateur/appareil ni accès à données réelles.

Commandes SQLite :
```sh
python manage.py test organizations.test_space_resource_uses_cost --settings=qualification_settings --keepdb
python manage.py test organizations.test_space_resource_uses_cost organizations.test_space_us_resources --settings=qualification_settings --keepdb
```

PostgreSQL préparé, dans un environnement de test isolé avec variables locales autorisées et base synthétique unique :
```sh
DJANGO_ENV=test DJANGO_DATABASE_ENGINE=postgresql python manage.py test organizations.test_space_resource_uses_cost organizations.test_space_us_resources
```
