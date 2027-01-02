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
