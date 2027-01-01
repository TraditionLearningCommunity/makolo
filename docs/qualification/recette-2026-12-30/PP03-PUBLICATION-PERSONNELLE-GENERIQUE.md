# PP03 — Publication explicite d'une Activity personnelle générique

Base 6cf9aa230cfccb6c69de0415c10d5b6950b2a778. Références : couverture PP-03 (publication, dépublication/archivage si autorisés), scénario 2 Profile porteur, matrice PP03, PP01-03-ACTIVITES-PERSONNELLES.md, MC1-SPACE-EDITION-PUBLICATION-BROUILLONS.md. Aucune action réelle ni changement d'autorisation.

## Écart et correction

La création/édition du brouillon personnel existait mais pas sa publication explicite. La tranche reprend le contrat de publication générique Space déjà qualifié : ACTIVITY_MANAGE vérifié, DRAFT enregistré, révision exacte, mutation explicite au propriétaire Activity. Le service personnel sélectionne et verrouille une Activity personnelle seulement, contrôle la permission canonique réelle (aucun droit implicite superuser/plateforme) et la verticalité générique, puis délègue à update_activity_common, qui valide la transition et émet l'événement propriétaire. Aucune nouvelle politique de publication des verticales, aucune permission supplémentaire.

GET/PATCH du détail DRAFT expose revision et, uniquement si admissible, capability publish_draft et links.publish. La collection et la réponse de création conservent leur forme antérieure. POST /api/v1/activities/personal/<uuid>/publish/ exige un payload exact {revision, confirm: true}, sans champ supplémentaire. 200 restitue le même ID et l'état PUBLISHED, no-store. Révision obsolète ou rejeu après publication : 409 avec instruction de relire l'état courant, aucun faux succès, événement unique. Relire le propriétaire (collection/détail autorisé) sans répétition automatique. Refus des champs non autorisés, tiers, mandat retiré, Scope Space et verticales.

Web : lien secondaire « Publier le brouillon enregistré », écran séparé montrant titre et visibilité réellement enregistrés, confirmation POST humaine explicite (CSRF standard). En cas de révision obsolète, 409 et réaffichage de la version courante ; nouvelle confirmation exigée si encore brouillon. Succès : retour Mes activités. Aperçu privé no-store. Une modification non enregistrée ne se trouve pas publiée silencieusement.

La visibilité existante est inchangée : public PUBLISHED devient consultable au détail existant, privé reste inaccessible au public. Aucun nouvel objet Activity, aucune création ou planification de date, activation Offer, Live, paiement ou accès. La préparation des dates personnelles reste DRAFT uniquement ; cette publication ne prétend pas résoudre le parcours de planification post-publication et ne promet pas la disponibilité. PP04, dépublication/archivage, médias et verticales sont des contrats distincts encore à qualifier.

## Exécutions

Blobs exacts des services, vues, templates, routes, selectors, projections, modèles, tests historiques et du détail Activity sur base vérifiés. Copie de travail isolée avec SQLite synthétique (285 migrations enregistrées), keepdb ordinaire, settings normal hormis TEST.NAME privé. Aucune donnée réelle, pas d'attestation migration depuis zéro.

- RED exact : 4/4 échecs attendus (lien API absent, route inexistante, action Web absente), 1,184 s.
- GREEN large initial : 16/16, 4 nouveaux tests + activités personnelles, dates personnelles et publication Space, 12,746 s ; aucun test historique changé.
- GREEN final exact (détail Activity de base, assertions supplémentaires de relecture et rejeu) : 4/4, 2,001 s. Il s'agit d'un rejeu de la cohorte, pas quatre tests indépendants supplémentaires.
- Cas vérifiés : public DRAFT 404→PUBLISHED 200 ; même owner, aucun date créé ; stale 409, confirmation manquante/fausse et champs interdits refusés ; rejeu 409 message de relecture, collection relue PUBLISHED et événement unique. Privé PUBLISHED reste 404 externe, Occurrence et Offer DRAFT, Live false. Mandat délégué réel, révocation refuse, nouvelle attribution valide, propriétaire inchangé ; vertical Service et Scope Space refusés. Web GET ne mute rien, version obsolète réaffiche le nouveau titre et la relecture, confirmation manquante refuse, succès réel puis rejeu 409.
- System check sans erreur, compilation Python, templates exécutés par tests Web. Journaux RED exact SHA256 0c98a7b0946394eb7551e7bdb9bfbeadc43ba2c6d101734dc9797ed3e536c19c ; GREEN large 3b61b2582bf50087f6fd44ebefcdc48e54a4b0c244d48a9cdcbed53653f24bad ; GREEN final 1e4c918197285dc4d695892691772a1d08a2af8fd78f0c9501c59d8930a68d0c.

Commandes :
    python manage.py test activities.test_personal_activity_publication --settings=qualification_settings --keepdb
    python manage.py test activities.test_personal_activity_publication activities.test_personal_activity activities.test_personal_occurrence organizations.test_space_activity_drafts --settings=qualification_settings --keepdb

PostgreSQL/concurrence réelle, recette graphique et Samsung non exécutés. Le select_for_update n'est pas une certification de courses multi-processus. Tests préparés pour PostgreSQL synthétique avec mêmes classes, settings normaux, DJANGO_ENV=test et DJANGO_DATABASE_ENGINE=postgresql.

## Continuation Flutter
Lire revision et lien publish de la version propriétaire du détail DRAFT, montrer confirmation de la version enregistrée et visibilité exacte après relecture, capturer acteur/sujet/révision à ouverture et revalider contexte avant POST ; ne pas envoyer en cas de changement de compte ou sujet. POST JSON contractuel exclusivement. 409 (stale ou rejeu) implique relecture owner, pas de faux succès ni auto-rejeu ; conserver une intention non confirmée et distinguer résultat relu. 200 prouve uniquement Activity PUBLISHED, jamais activation de date/tarif/Access. Aucune implémentation Flutter ni clôture intégrale PP03 revendiquée par cette tranche.

## Qualification complémentaire de concurrence

Ajout d'un TransactionTestCase PostgreSQL distinct : deux clients indépendants, même propriétaire réel, lecture du même brouillon/révision puis barrière avant deux confirmations HTTP. Attendus : exactement 200 et 409 (message de relecture), les deux réponses privées no-store, même Activity, titre/visibilité/propriétaire inchangés, aucun calendrier ajouté, état PUBLISHED et événement propriétaire unique. Le test restaure uniquement rôle Activity et catalogue universel canoniques nécessaires après flush des tests transactionnels ; chaque connexion de thread est fermée dans finally. Il n'injecte pas de droit ni de résultat.

SQLite sur schéma synthétique : 4 tests fonctionnels de publication réussis, 1 test PostgreSQL légitimement ignoré (5 recensés en 1,780 s), System check sans erreur, compilation Python. Journal SHA256 6cc34dfb297aa5e53200cccf7e3fc5ab6e35bab4739d7211611fc9bbbb76115d. Le moteur PostgreSQL local est indisponible ; la course n'a pas été exécutée. À exécuter sur la lane PostgreSQL synthétique existante avec le label activities.test_personal_activity_publication_concurrency, sans remplacer un contrôle ni conclure à une concurrence qualifiée avant résultat.
