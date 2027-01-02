# Q05 — Requalification WS4 et continuité Partners (R04)

Base : `398cf5aa75a6cc1cdc4fe300b439c371a30aaac8`, branche de PR 522. Reprise ciblée du lot Q05, sans nouveau chantier de conception.

## WS4 : six assertions historiques requalifiées

Les assertions invalides repérées dans la première recette n'étaient pas des régressions de permissions. Le contrat Nous enrichi du 3 novembre, le contrat WS4 et les projections actuelles ont été confrontés au rendu :

- **Identité collective** : les intitulés « Notre équipe » et « Notre gouvernance » correspondent aux territoires actuels. La visibilité du compte de deux membres reste vérifiée pour le propriétaire. Passeport, responsabilités, relations et accès aux paramètres secondaires restent testés.
- **Confidentialité d'équipe** : l'assertion précédente interdisait tout compteur CSS dans toute la page. Le contrôle porte désormais sur la section d'équipe protégée, qui ne doit contenir ni compteur, ni handoff d'équipe, ni détails privés. La projection doit toujours être restreinte, avec `active_members=None`. Les compteurs des ressources légitimes ne sont pas interdits par ce contrat.
- **Responsabilité d'activité limitée** : les nouveaux libellés de restriction sont vérifiés ainsi que l'absence réelle des sections Relations et Analytics globales et de leurs liens vers les owners. La voie Connexions demeure refusée.
- **Aperçu Relations** : le message n'indique plus directement la valeur numérique du plafond, mais la limite serveur de 12 est contrôlée sur la projection, les douze contacts sont présents, le treizième absent de l'aperçu et retrouvable par recherche. L'état vide Groupe et l'entrée CRM sont contrôlés.
- **Connexions vides** : le texte humain « Aucun service connecté. » est accompagné d'une vérification de la réponse 200, du contexte Space, de la liste propriétaire vide, de l'onglet courant et de la politique privée de cache.
- **Historique transversal** : la portée partielle reste attestée dans le contrat de projection ; le rendu décrit concrètement les catégories historiques réellement accessibles. La présence de la séance et l'interdiction de consultation par un membre sans autorité restent testées.

Aucune assertion métier, permission, sécurité ou isolation supprimée. Aucune modification des templates pour satisfaire un ancien libellé.

## R04 : continuité du contexte Partners dans Relations

Deux liens owner-backed de la projection Relations (collection de partenaires et détail de relation) portaient encore seulement `organization=<id>`. Ce filtre historique n'établit pas un contexte collectif. Depuis la première correction Q05, Workspace et Appuis utilisent déjà `scope=space` pour exiger un Mandat collectif direct au lieu d'hériter d'une affiliation personnelle ou de Platform.

La correction ajoute cette même portée aux deux liens émis, sans nouveau service ni API, sans changer la destination Web historique propriétaire. Un test suit effectivement le lien émis : le propriétaire reçoit la collection, le partenaire lié personnellement reçoit un refus collectif 404, et son accès personnel historique continue de fonctionner. Les permissions financières et mutations owner restent couvertes par la suite Partners existante.

## Exécution

Sur une copie isolée de la base SQLite neuve de la recette antérieure, migrations existantes et données de tests transactionnelles :

- `organizations.test_ws4_space_web` : **16/16** réussites (10,764 s hors préparation).
- `organizations.test_zs4_space_projections core.test_z15_orphan_scopes partners.test_api_management` : **32/32** réussites (10,726 s hors préparation), dont suivi du lien collectif/personal, permissions financières et opérations sandbox existantes.
- `git diff --check` : réussi.

Ces tests ne sont ni une qualification PostgreSQL ni un test Android. Pas de déploiement, de migration nouvelle, de modification de données de production, de paiement réel ni de développement d'intelligence. Les suites d'appareil, les opérations natives complémentaires et la recette spécialisée des huit archétypes demeurent des contrôles de fermeture distincts.
