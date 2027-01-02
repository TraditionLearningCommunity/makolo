# MC-3 — laboratoire de restauration PostgreSQL et fichiers associés

Base b5f99b18a7f94118f6f0217b8c2dd489b4d3f87d. Le registre MC-3 attestait déjà 3/3 SQLite et cinq références exactes (deux versions personnelles, archive, Resource publiée et retirée) dans deux stores propriétaires ; cette preuve historique n'est pas répétée ni transférée au moteur PostgreSQL. Le runbook §§6, 15 et 24 distingue backup_database SQLite et outils natifs PostgreSQL ; la commande de production existante reste inchangée.

## Préparation reproductible

`core/test_mc3_associated_restore.py` extrait la construction quiescente de la **même fixture** dans un contextmanager partagé, avec les mêmes services owner, mêmes cinq fichiers et mêmes assertions. Le test SQLite et le vérificateur de manifeste restent inchangés hors mutualisation, aucun affaiblissement. Le nouveau `core/test_mc3_postgresql_restore.py::AssociatedPostgreSQLRestoreTests` est un test transactionnel explicite, non un second pipeline d'exploitation.

Exécution exclusivement sur cluster jetable, isolé, sans secrets/configuration réels, sans données de production, avec rôles synthétiques autorisés à créer une DB de test et clients natifs compatibles avec le serveur. Configurer les variables DJANGO_DATABASE_* du cluster local isolé, jamais celles d'un service hébergé. Avec DJANGO_ENV=test et DJANGO_DATABASE_ENGINE=postgresql, hôte boucle locale et commande Django de **test** habituelle, activer explicitement MAKOLO_MC3_PG_LAB=1 et indiquer MAKOLO_MC3_SHA égal au SHA réellement testé (provenance déclarée, à confronter au checkout). Puis :

    python manage.py test core.test_mc3_postgresql_restore.AssociatedPostgreSQLRestoreTests

L'opt-in absent donne un skip explicite ; opt-in avec outil absent/fixture non conforme échoue, pas de simulation de succès. Garde exacte : settings.IS_TEST, autocommit hors transaction, nom test_ contrôlé, hôte configuré loopback et adresse réellement connectée loopback, rôle courant identique, fixture vide (utilisateurs, Spaces, Activity, Journey et référents fichier). Les commandes subprocess n'héritent pas DATABASE_URL ni secrets de services. Le PG password est celui du cluster synthétique configuré, transmis seulement en environnement subprocess et non enregistré. Dossiers temporaires séparés source / sauvegarde / cible ; seul database cible générée avec UUID aléatoire et créé avec succès par ce test peut être supprimé en finally. Pas de --clean, pas de substitution d'une DB existante.

1. Créer les cinq références owner avec stocks fichiers privés réels isolés ; vérifier par owner avant backup.
2. Point quiescent : pg_dump natif format custom, sans owner/ACL globaux, contrôlé pg_restore --list ; copier les deux stores dans la sauvegarde. Enregistrer temporairement archive SHA256, manifeste SHA256 (identités/versions/digests), moteur+version client, heure et taille. Aucune vérité runtime inventée.
3. Restaurer vers DB vierge distincte via pg_restore --exit-on-error ; aucun silence en cas d'échec. Constater que fichiers référencés absents dans cible DB-only, copier les stores. Nouvelle configuration Django explicitement PostgreSQL et cible unique, sans service externe. Exécuter migrate --check, check, readiness et le vérificateur owner déjà utilisé (intégrité des 5 octets, identité et version, statut, absence URL publique, téléchargements via vues métier autorisées et refus). Les FK/contraintes comprises dans l'archive sont restaurées par PG natif : pas de PRAGMA SQLite appliqué à PostgreSQL.
4. Imprimer provenance déclarée, tailles et SHA, âge réel du point quiescent au début de restore, délai jusqu'à fin des vérifications et couverture des références. Pas de mesure garantie RPO/RTO ; pas de mesure de délai jusqu'au premier service utile sous charge. Supprimer seulement la cible créée et le répertoire synthétique.

Régression SQLite mutualisée :

    python manage.py test core.test_mc3_associated_restore core.test_operational_readiness.BackupDatabaseTests

Ne pas remplacer l'ancien test SQLite par le nouveau PostgreSQL ; ne pas attribuer les mesures SQLite déjà obtenues au nouveau candidat.

## Ce que cet exercice couvre et ne couvre pas

Inventaire statique confirmé à ce SHA : `journeys/storage.py` private_media hors MEDIA_ROOT (Journey/Assets et autres owners utilisant ce storage) ; `preparation/storage.py` private_resources ; `presentations/storage.py` private_presentation_assets ; `observer/django_app/storage.py` MAKOLO_OBSERVER_ARTIFACT_ROOT ; storage Django par défaut/MEDIA_ROOT et ressources publiques distincts. Les deux premiers stores sont réellement exercés par le banc ; les autres, providers de production, off-host, réplication et cohérence des points sous écritures concurrentes restent à qualifier. Copier une archive dans un autre dossier sur le même hôte n'est pas une preuve off-host. pg_dump logique n'englobe pas les rôles globaux, politiques provider, objets de stockage ou clés de chiffrement externes : cette configuration isolée n'est pas une garantie de récupération d'un service hébergé.

RPO cible, RTO cible, SLA/support, conservation hors hôte, sauvegardes de tous stores, réconciliation outbox/leases, rollback compatible code/données et restauration sous charge demandent leurs propres essais et arbitrages. Le registre MC-3 reste non clos. Aucun changement runtime ni migration, aucun accès à données réelles ou fournisseur, aucun ref/déploiement. Cette préparation a été réalisée via lecture exacte et code candidat ; tests PostgreSQL et régression SQLite doivent être exécutés et documentés par le parent dans le laboratoire isolé. Aucun résultat de restauration revendiqué à ce stade.


## Exécution indépendante effective — 2 janvier 2027

Source PostgreSQL 16.16 officielle, archive SHA256 `9d5cd8633043b75740d5d59749c6b7365e6aeb53c47098b1a5e80bb18f87881a` vérifiée ; **serveur 16.16 et client pg_dump 16.16** construits localement, `pg_trgm` 1.6 disponible. Cluster synthétique isolé, TCP 127.0.0.1 seulement, rôle synthétique CREATEDB, aucune connexion hébergée. Archive Git exacte `8c0173e91fd9525d9d8b1f0cd750ebc92457be14`, environnement de test Django 5.2.20 / Python 3.12.16. Opt-in `MAKOLO_MC3_PG_LAB=1`, `MAKOLO_MC3_SHA=8c0173e91fd9525d9d8b1f0cd750ebc92457be14`, commande du laboratoire avec `--keepdb --noinput -v 2` sur test DB synthétique ; **1/1 PASS, aucun skip, 18.471 s**. Le cluster a été arrêté proprement.

- Sauvegarde native format custom : **2 074 732 octets**, SHA256 `f5bd7429a0e6bd61635718094999ca585fa1693b106062497a2fdf8feb386e9b`.
- Âge du point de récupération quiescent : **0,286 s** ; de restauration à fin de vérification **14,188 s**.
- **5/5 références** restaurées et contrôlées (octets, droits, invariants propriétaire, migration et vérifications techniques), zéro omission au point quiescent ; la restauration DB seule ne rend pas les fichiers disponibles. Cible locale distincte créée puis supprimée par le banc. Journal SHA256 `cb221a12ccfb45e108cd262a308a4b4e257b54b590eccfcf7b9d7b3312ee4491`.
- Rejeu régression SQLite **3/3 PASS** standard test mémoire frais, mêmes cinq références 5/5, **0,069 s** et **12,927 s**, 24.732 s hors migrations, journal SHA256 `e30f95b5cb4e87a4c0b239ba452034855d06cbdd66c08d7147c10e6b02346170`. Un premier essai sur DB SQLite persistante a correctement échoué à l'assertion de banc `file:memorydb_` (2 PASS/1 échec), pas un échec produit ; aucun affaiblissement du test.

Ne pas assimiler cette qualification locale/synthétique à une preuve de restauration production, off-host, sous charge, ni aux RPO/RTO garantis. Les autres stores et données d'exploitation restent à qualifier séparément. Pas de CI ajoutée, déploiement ni donnée réelle.
