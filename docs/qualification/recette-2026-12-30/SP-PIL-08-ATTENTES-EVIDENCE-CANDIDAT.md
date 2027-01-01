# SP-PIL-08 — événements réellement concernés par l'attente

Base d8da6b3765061d43cbbea1f6e1541af741e5860a. Candidat, pas encore qualifié.

Le signal owner existant agrège les demandes TicketWaitlist WAITING sur les 40 derniers événements autorisés du portefeuille. Analytics fournit déjà event_cards et leur décomposition ; Piloter ne l'exposait pas, rendant l'explication et le raccordement métier insuffisants au regard des §§75–77 du contrat Piloter. L'ajout documente exactement le même périmètre et ne requiert aucune requête supplémentaire de waitlist. Les seules informations sont l'identité événement, son titre et le nombre de demandes (pas de décompte de personnes ni de quantité de places, ni identité de demandeur, paiement, finance). Une décomposition absent/incomplète ne certifie pas un vide. La somme doit correspondre à l'agrégat pour état connu, avec couverture de corpus limitée à 40, pas portée globale.

Work offre une ouverture vers Activity seulement aux profils actuellement autorisés par ses sélecteurs et sections canoniques, en une sélection bornée des identités concernées et non N+1. La projection analytique n'est pas une autorisation ; un lecteur Finance peut avoir la preuve mais aucune ouverture Work. Les cibles existantes Web et Flutter réautorisent à la lecture, pas de mutation. Le contexte collectif restreint (perspective non globale) ne déclenche pas de handoff calculé localement. Web et Flutter présentent la même décomposition ; les snapshots d'Insight sont isolés par repository/Space/surface sur remplacement de runtime, et route garde contexte à l'ouverture. Aucun signal prédictif, aucun seuil, capacité, période de comparaison ou score ajoutés.

Tests préparés : ZS4 owner, vrai corpus 3 demandes, autre Space, décomposition partielle, Finance sans Work puis révocation, sélection Work exacte et absence données personnelles. WS4 template preuve/owner link distinct et état partiel. Flutter widget lecture/action owner seulement, remplacement de Profile même Space. Rejouer `organizations.test_zs4_space_projections`, `organizations.test_ws4_space_web`, suites Work/analytics touchées, `mobile/test/space_mature_composition_test.dart`, contextual scroll et analyzer/format. Aucun test runtime effectué côté assemblage ; aucune recette Samsung actuelle. Les autres dimensions et investigations de Piloter restent ouvertes.

## Qualification exécutée le 1er janvier 2027

Source qualifiée `9819341e00d33fbad53fd58220b9820091cf70ad`, arbre `3ff8ae5eb9511a0876046a269272d79b336d5b4f`. Correction du format et d'une règle de style Dart sans changement de comportement.

- Django / SQLite isolée, 96/96 tests, 36,224 s : ZS4, WS4, Work group 2, ZS3 et WS3. SHA256 du journal : `5d9ef5378781b16f30d1a3c117a8f9c451aeeec68bb3b92745ca68536a13399b`.
- Flutter 81/81 : space mature composition, contextual scroll, space repository, Nous et Work. Analyse des trois fichiers modifiés sans problème. SHA256 du journal : `aef51dd1ecc7bbd5e7519164c36c4a17217953539b3b541b207a6d178bda5c96`.
- Contre-revue indépendante : aucun blocage identifié en lecture ; corpus commun, sélection bornée des Activities et autorité Work séparée. Pas de budget de requêtes chiffré, ni de certification PostgreSQL ou de recette physique pour ce candidat.

Le signal d'attente et son ouverture owner sont corrigés techniquement, mais le reste des indicateurs, périodes et preuves opérationnelles de SP-PIL-08 demeure partiel. Recette Samsung et Web réelle à mener : rôle Analytics seul (sans ouverture Work), mandat Work, révocation, changement de Profile, autre Espace, fenêtre incomplète et absence de demande. Aucun déploiement.
