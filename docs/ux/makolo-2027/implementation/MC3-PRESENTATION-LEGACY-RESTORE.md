# MC-3 — preuve distincte Presentation protégée et stockage historique par défaut

Base 1077020d885b53915d48166c0cb7abbb5ed9eabb. Preuve antérieure native PostgreSQL 16.16 : cinq références de Personal Assets/Preparation restaurées ; SQLite 3/3 historique. Ce résultat reste propre à son scénario et n'est ni recompté ni attribué automatiquement au candidat courant.

Le modèle exact PresentationAsset possède deux champs physiques, private_file (PrivatePresentationStorage hors MEDIA_ROOT) et file (storage Django par défaut, voie historique). PresentationMediaUse porte publication/retrait indépendamment de la possession de l'asset. La route published-media-file vérifie usage publié, visibilité Activity et Profile/Space, admissibilité et existence réelle du fichier ; la voie legacy peut conserver une URL brute de stockage et n'est **pas** déclarée protégée. Un restore des deux stores précédents manquerait ces références.

## Exercice indépendant

Trois actifs PNG synthétiques de couleurs différentes, créés par create_presentation_asset avec owner Profile explicitement public/searchable et Activity publique publiée :
- fichier protégé + usage publié ;
- fichier protégé + usage publié puis retiré par service canonique (octets conservés, route publique et owner refusées) ;
- fichier legacy default + usage publié.

Les trois relations/identités/état/published_at/alt text, ownership, checksum et taille sont vérifiés avant et après restauration. Les deux usages publiés doivent restituer exactement les octets via vraie route owner HTTP, vue anonyme et propriétaire, headers no-store et nosniff ; usage retiré 404 pour les deux. Les fichiers protégés n'ont pas de direct storage URL et aucune copie des mêmes octets dans le root public ; un même nom relatif dans deux stores indépendants demeure possible (contrôle de contenu, pas de faux conflit de namespace). Le fichier legacy est soumis au contrat de route canonique, sans prétendre contrôler la diffusion directe MEDIA_ROOT. Chaque store de fixture contient exactement son manifeste, readiness vérifiée.

Le lanceur PostgreSQL MC3 est mutualisé en mixin de test : garde loopback/DB test_ vide/opt-in, dump natif, cible unique, copie des stores, provenance, migration check, vérification owner dans subprocess neuf, suppression seulement cible créée, métriques. Le premier test garde son nom, sa fixture, ses cinq références et son vérificateur exact ; le nouveau ne réexécute pas ce corpus. Le test SQLite d'origine n'est pas modifié. La condition de DB vide inclut maintenant PresentationAsset. Deux classes distinctes pour conserver les preuves séparées.

Commande test PostgreSQL native sur cluster jetable synthétique, mêmes variables et PATH PG que le précédent exercice :

    MAKOLO_MC3_PG_LAB=1 MAKOLO_MC3_SHA=<SHA exact> python manage.py test core.test_mc3_postgresql_restore.PresentationPostgreSQLRestoreTests

Le candidat a été vérifié statiquement (AST Python 2/2) ; pas de test PostgreSQL/SQLite exécuté par cet agent ni de résultats inventés. Root exécute le laboratoire réel et le test AssociatedPostgreSQLRestoreTests si nécessaire pour la mutualisation. Le stockage Observer configuré distinctement existe, mais aucun contenu Observer/intelligence n'est intégré ni qualifié dans cette phase. Les autres usages publics/privés, storage provider réel, cohérence sous charge, off-host, données/rollback réel, réconciliation lease/outbox et RPO/RTO restent non attestés. Aucun nouveau service de backup, migration, donnée réelle, coût ou ref.


## Qualification native réellement exécutée — 2 janvier 2027

Archive Git exacte `3b9fc1dec18adfd62bdcfa64fdcad52fdf3cf6fd`, contrôle de provenance `MAKOLO_MC3_SHA` exact, PostgreSQL/pg_dump 16.16 officiels, cluster synthétique isolé loopback, rôle test CREATEDB, Python 3.12.16/Django 5.2.20. Opt-in `MAKOLO_MC3_PG_LAB=1`. `python manage.py test core.test_mc3_postgresql_restore.AssociatedPostgreSQLRestoreTests core.test_mc3_postgresql_restore.PresentationPostgreSQLRestoreTests --keepdb --noinput -v 1` : **2/2 PASS, zéro skip/échec**, 31.020 s (hors initialisation). System check propre, arrêt du serveur.

- Régression mutualisation Personal Assets/Preparation : **5/5**, archive 2 074 684 octets SHA256 `7186bf7d661dc1eb92ba2b3f8e86b23ec4c89c5f06d8ce1ffb832f38240d0ed1`, âge du point 0,338 s, restauration→vérification 12,574 s.
- Exercice Presentation protected + legacy : **3/3**, archive distincte 2 072 639 octets SHA256 `91a4eafb162533c79b049de265c4de5075f010638fcbdad83f0f3fd603254b24`, 0,216 s et 11,208 s, assertions octets/protection, propriété et états publiés/retiré conformes. Chaque restauration possède sa propre cible unique et nettoyée ; il ne s'agit pas d'une seule sauvegarde intégrale de huit références. Deux stores supplémentaires exercés selon contrat de la fixture, aucune protection brute du legacy revendiquée.

Journal SHA256 `a124b03e4bd0cb50214c71af08e289489ef2cede2ff56fbb0808ef33baef5ba7`. Aucune donnée réelle ni restauration hors hôte ; pas de RPO/RTO ou SLA garanti, pas de déploiement. La CI complète reste distincte.
