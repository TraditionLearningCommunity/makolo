# Q05 — Vérifications complémentaires

## SQLite neuve

La seconde exécution indépendante sur base nouvellement migrée, 70 méthodes, a terminé avec 64 succès et six échecs WS4 historiques. Tous les nouveaux tests Q05 étaient réussis. Les échecs concernent les assertions de restitution Web antérieures suivantes :

- `test_activity_scoped_authority_stays_minimal_on_relations_and_pilot` : ancien libellé de la restriction.
- `test_relationship_preview_keeps_server_bound_and_known_empty_sections` : ancien libellé de borne de l'aperçu.
- `test_space_interoperability_empty_is_not_permission_denied` : ancien libellé de liste vide.
- `test_transverse_retrieval_is_secondary_and_authority_scoped` : ancien libellé « Couverture partielle ».
- `test_us_hides_restricted_team_aggregate_and_shows_lifecycle` : assertion visant tout compteur dans la page, alors que le compteur d'équipe est effectivement masqué dans sa section et qu'un compteur autorisé de ressources utilise la même classe CSS.
- `test_us_is_collective_first_and_settings_remains_secondary` : anciens intitulés dont « Équipe » a été remplacé par « Notre équipe ».

Ces constats n'autorisent pas à écarter les six tests. Il faut requalifier les assertions visées au regard des projections et du contrat, sans affaiblir les garanties. La vérification Q05 n'est pas une CI intégrale verte.

## Chromium headless

Exécution avec Chromium sur serveur Django local, copie de recette synthétique, identifiants de recette exclusivement isolés et requêtes externes bloquées.

- Desktop 1440 px : connexion, Piloter → Analyses des prestations → détail owner contextualisé → retour, En cours → formulaire Funding, parcours réussi ; aucun débordement horizontal aux deux points mesurés, aucune exception JS.
- Web mobile 390 px : même navigation Piloter et retour, accès au véritable formulaire Funding puis soumission d'un financement privé en brouillon et affichage de son écran de configuration. La création en base de cette ressource de recette a été vérifiée. Le dernier contrôle d'affichage spontané du brouillon dans En cours n'a pas réussi : le read model filtre les activités publiées. Ce contrôle n'est donc pas un critère applicable à un brouillon. Il ne constitue pas une réussite bout en bout de la publication de financement.

Pas de mesure réelle Android, de PostgreSQL ou de fournisseur de paiement. Aucun déploiement.
