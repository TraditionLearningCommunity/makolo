# PP10 — Qualification concurrente personnelle, capacité et placement distincts

Base source exacte `914938bda7b1423151703bad52f56c2792456cd4`, arbre `7e3badd4ac6989e181b35570c6e30e60d713e684`. Un unique fichier test ajouté pendant l'essai, blob `21e55c47eed20351237f287fd9e744661d77bd1a`. Les quatre tests historiques PP10 ne sont pas réexécutés ni additionnés aux deux présents.

## Réconciliation contrat et propriétaire

COUVERTURE-PROFIL-PERSONNEL PP10 demande de configurer ou consulter capacité, placement et disponibilité si mandat. L'architecture `commerce-capacity.md` établit le pool (Activity et éventuellement Occurrence), la consommation par held non expirées/committed, absence d'agrégat mutable et verrou transactionnel de réservation. `operations/experience_insights.py` projette capacités réelles via les selectors, exige ACTIVITY_CAPACITY_VIEW et contrôle le contexte. ACTIVITY_CAPACITY_MANAGE existe et est annoncé comme droit, non comme preuve de disponibilité d'une commande. Aucun service générique de reconfiguration ni route propriétaire d'édition du pool n'a été identifié ; les verticales Event, Ticket, Transport possèdent leurs propres services et paramètres. Leur provenance, liaison Offer, règles de retrait, modification du quota, activation, effets sur Access et engagements doivent être ratifiés avant toute écriture générique. Aucune capacité ou règle nouvelle n'est créée ici. La qualification concerne exclusivement les commandes propriétaires existantes, sans réouverture Jour J/Makolo Live.

## Exécution réelle

PostgreSQL local natif 16.16, cluster synthétique séparé, TCP loopback, rôle dédié non-superutilisateur avec CREATEDB, base `makolo_pp10_lab`, base temporaire Django `test_makolo_pp10_lab`. Nouvelle initialisation/migrations complètes ; aucun accès à un serveur, compte ou donnée réelle. `DJANGO_ENV=test`, moteur postgresql, médias/statiques sous répertoire de recette, push désactivé, secrets synthétiques. Autorité par migrations canoniques ; après TransactionTestCase flush, restauration explicite du catalogue d'autorité dans la base vide si besoin. Commande :

```sh
python manage.py test operations.test_pp10_personal_concurrency.PersonalPP10ConcurrencyTests --noinput -v 2
```

**2/2 PASS, zéro échec, zéro erreur, zéro skip, 2,485 s** hors initialisation/migrations ; System check sans problème, sortie 0 ; test DB détruite, serveur arrêté. SHA256 journal intégral `0cc0b94bdcefca20252ec8d16f421759b51cd9db16140cf3f5e4719a6b4da2d9`.

- Capacité : deux transactions simultanées pour deux Journey de la même Activity personnelle / Occurrence, pool unique capacité 1. Une réservation held quantité 1 et un refus InsufficientCapacity. Selector total/held/committed/disponible = 1/1/0/0. Aucun PlacementAssignment créé.
- Placement : refus HTTP 403 d'un acteur tiers et 400 d'un destinataire sans Journey admissible, aucune affectation à ce stade. Deux opérateurs distincts avec mandat Operations canonique et deux bénéficiaires Journey pour une unité exclusive. Deux requêtes API authentifiées concurrentes : une HTTP 201 et une HTTP 400 ; une affectation active au bon plan/unité, auteur et bénéficiaire admissibles ; un événement PLACEMENT_ASSIGNED, aucun CapacityReservation. Authentification de la fixture par APIClient, autorisation et vrais services non simulés. Les avertissements 403/400 correspondent aux refus attendus. L'historique, les assertions owner et l'absence de confusion capacité/placement sont conservés.

Aucune mesure de débit/temps d'attente sous charge, appareil Samsung, parcours physique ou configuration de capacité nouvelle validée ; le PP10 demeure partiel. Aucun changement runtime, modèle, migration, permission, donnée réelle, paiement, déploiement ou branche. Pas de réexécution des résultats historiques.
