# PP27 — Recherche transversale des Dossiers et Projets personnels

Base détachée faa4231984673438b95b47765308451a1ca48198. Contrat Recherche transverse du 8 octobre 2026, ambiguïté §30, couverture PP27 et matrice PP01–40, rapport PP25–27. Le périmètre owner promis par cette tranche est strictement personnel et possédé.

## Écart et correction

La recherche personnelle existante ne retournait ni Dossier ni Projet alors que les deux destinations owner Web et API existent. Deux échecs RED le confirment. La fédération reprend les sélecteurs existants `owned_dossiers_for_profile` et `owned_projects_for_profile`, avant filtre de titre classique. Ni un Espace géré, ni un mandat de visibilité partagé, ni un lien de composition ne sont promus au rang de propriété personnelle. Les objectifs partagés restent utilisables dans leurs parcours owner habituels. Aucune extension des droits du sélecteur, aucun nouveau domaine Search, aucune nouvelle politique, aucune mutation.

La réponse owner est additive : source (dossier ou project + ID), titre, relation « Mon dossier » ou « Mon projet », type humain, destination et owner_api vers le détail canonique. Un état lifecycle terminal distingue une référence historique sans déclarer une réussite ni créer un fait historique. L'état initial DRAFT reste une référence personnelle valide. La couverture demeure partial ; comptes, offset, limite, ordre inter-familles (-created_at, kind descendant, pk ascendant) et découpage de page continuent selon le mécanisme existant. Les fenêtres restent bornées par offset+limit par owner ; aucun nouveau score. Le Web présente les résultats réellement sélectionnés et permet d'ouvrir le détail owner ; le texte de couverture et le champ de recherche mentionnent les deux familles.

## Preuves

16 blobs sources du parent exact vérifiés : projection Search, vues/récupération, template, tests, sélecteurs/modèles/services objectifs, routes et contexte/autorité d'entrée. Tous identiques à la copie avant correction. SQLite local synthétique avec schéma courant migré (285 migrations enregistrées), keepdb et TEST.NAME séparé ; aucune base réelle ni attestation d'une migration depuis zéro.

- Première tentative de fixture : 1 échec et 1 erreur, celle-ci due au rôle Project attendu comme instance canonique, corrigée sans changer aucune permission. RED exact après correction fixture : 2/2 échecs (attendus 2 vs 0 owners ; 5 vs 1 sur corpus mixte), 0,957 s.
- GREEN large : 18/18 tests, 7,834 s, dont deux nouveaux. L'ensemble existant Search personnel/Space et sélecteurs participant ne change pas.
- GREEN final : 2/2, 3,016 s, vérifie en plus identité/owner exacts dans la réponse de la vraie destination API, et accès partagé toujours autorisé dans ses propres détails tout en étant absent de cette recherche étroite. Ces tests sont un rejeu du sous-ensemble, non deux tests indépendants supplémentaires.
- Cas réels testés : Dossier et Projet possédés, même titre recherché, liens Web/API ouverts (HTTP 200 + identité owner et titre Web), tiers HTTP 404, acteur substitué HTTP 400. Deux objectifs partagés lisibles mais non ramenés, deux collectifs appartenant à un Space administré non ramenés ; aucun résultat étranger dans les données ou le HTML. Requête vide sans résultat. Corpus cinq objets (deux projets archivés, deux dossiers annulés et une démarche accomplie) à timestamp identique, pages de 2/2/1, ordre déterministe exact et aucun doublon. Contrôle Django sans erreur.
- Journaux RED exact SHA256 04b654cefdd0abc424cd7d8e4b6233f00249ffb78b4276c6b6cfa9dd6ebfc11f ; GREEN large 429705c323dd3404a6531b5ca74d660d6c95b12bdd3a28aa283dc86f921b959a ; GREEN final c86d03bb9e7caf1c842ec63537f462b7d1fe90890ec9e5db4898bcd846ad2fcf.

Commande de qualification :
    python manage.py test core.test_transverse_search_objectives core.test_transverse_search_api core.test_task26_personal_search --settings=qualification_settings --keepdb

PostgreSQL local indisponible ; même test préparé pour la lane synthétique existante, DJANGO_ENV=test, DJANGO_DATABASE_ENGINE=postgresql. Pas de navigateur graphique ni Samsung, aucune migration, déploiement, ref ou donnée réelle.

## Continuité et limites

Inspection du dispatcher Flutter exact `mobile/lib/features/continuity/transverse_retrieval_screen.dart` blob 2fad23d5f3cfb218688e5553c70713a8545917d7 : la liste personnelle autorisée et le switch ne reconnaissent pas encore dossier/project. Raccord natif nécessaire dans ce même dispatcher, via profondeurs Objectives déjà prévues, sans URL arbitraire, ni autorité Space, avec garde acteur et refus owner existants. Ce candidat backend/Web ne doit pas être déclaré raccordé Flutter avant ce travail. Les corpus partagés, Space, recherche locale hors connexion et populations changeantes demeurent hors tranche ; aucune couverture globale PP27 ni recette physique n'est revendiquée.
