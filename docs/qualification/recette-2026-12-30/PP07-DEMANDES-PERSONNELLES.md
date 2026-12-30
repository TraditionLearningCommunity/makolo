# Couverture personnelle — PP07, décisions sur les demandes reçues

Base exacte `ba00ca5ac37ec5a156d067a9c058268060ba139a`. Six fichiers préexistants confrontés à leurs blobs GitHub exacts. Tranche complémentaire des [PP01–03](PP01-03-ACTIVITES-PERSONNELLES.md), [PP04–05](PP04-05-DATES-JOUR-J-PERSONNELS.md) et [PP06/09](PP06-09-DATES-SCANNER-PERSONNELLES.md).

## Écart et raccordement

Les services propriétaires `journeys.services.approve_request/reject_request` et leurs transitions existent, ainsi que l'orientation owner Space `organizations/api/space_request_views.py`. Le parcours personnel de décision sur des JourneyRequest existantes manquait. Aucun nouvel objet demande, invitation, participant, paiement, accès ou workflow n'est créé par cette tranche.

- Collection « Demandes reçues », distincte des démarches bénéficiaires et du Scanner. Elle exige le scope ACTIVITY_REQUESTS_VIEW direct d'une Activity personnelle, non l'ownership seul, une demande faite soi-même ni des droits plateforme généraux. La capacité de décider requiert séparément ACTIVITY_REQUESTS_DECIDE.
- Première tranche bornée aux Activity génériques personnelles et Journey existantes REGISTRATION/RESERVATION avec bénéficiaire Profile explicite (pas de bénéficiaire Space/externe). Les verticales Event/Transport/Service/Funding/Obtention, autres workflows et Journeys liées à une commande Commerce/Ticket ou obligation de paiement sont volontairement hors de cette composition; leurs owners propres ne sont pas remplacés.
- Raccourci Web depuis Mes activités seulement si demandes reçues autorisées existent, collection paginée, lecture et décision de demande. Noms utiles du demandeur et bénéficiaire dans le seul périmètre de consultation explicite, aucun email/contact, aucune donnée Access, financier ou personnelle supplémentaire. Le message reste un contenu demandeur, pas une preuve de satisfaction d'une condition.
- API : GET `/api/v1/activities/personal/` expose conditionnellement `data.links.received_requests`. GET `/api/v1/activities/personal/requests/?state=pending&offset=0&limit=20` (enveloppe projection items/page, limit 1–50, state à choisir parmi les états existants ou all). Chaque item contient id, statut/purpose, message, dates, Activity, noms utiles, Journey.state, capabilities.decide, liens detail/Web. GET du détail et POST strict `{"decision":"approve"|"reject"}` sur `links.detail`.
- Service de commande situé chez Journeys : scope de lecture explicite vérifié, verrouillage request et Journey selon le propriétaire existant, relecture du même scope et permission décideur directe sans raccourci plateforme/superuser. La demande doit être PENDING et Journey SUBMITTED/PENDING_APPROVAL, non expirée. Puis appel aux services propriétaires, sans recréer la logique de transition. Confirmation 200 seulement après mutation owner. Répétition reçoit 409, sans seconde transition ni succès inventé; défaut de droit 403/404. La mutation APPROVED ne confirme pas la Journey ni une admission, et REJECTED utilise la décision propriétaire historique.

## Exécutions effectives

SQLite **8/8 PASS** (8.334s), PostgreSQL 16.2 **8/8 PASS** (26.758s), serveur synthétique arrêté. Trois nouveaux tests et cinq non-régressions PP01/09 :

1. Owner reçoit une demande réelle créée par `create_journey`, `submit_journey`, `create_request`. Lecture, décision approuvée, persistance Request/Journey APPROVED, `confirmed_at` reste absent. Demande tierce et ORDER_APPROVAL exclues; champs non contractuels refusés; répétition 409, exactement une transition APPROVED.
2. Demandeur sans droit refusé; scénario view-only synthétique obtenu en retirant seulement la permission decide d'un vrai rôle Activity dans la DB de test: lecture permise, décision 403, état PENDING préservé.
3. Mandataire réel : accès Web depuis Mes activités, refus de la demande et Journey REJECTED, plus de bouton de décision; révocation du mandat, entrée disparue et anciennes routes GET/POST 404.

Dans les trois témoins : 0 Access, 0 AccessCredential, 0 AccessUse, 0 CommerceOrder, 0 Payment/PaymentObligation, 0 CapacityReservation. Aucun scan, QR, paiement, appel externe ou donnée réelle. Tests Django Client et DRF sur schéma ORM courant, seeds historiques auth/subscription de PP01 complétés par la fonction de seed authorization 0008. Pas de validation exhaustive de l'histoire des migrations ni tests simultanés de décisions/révocations. `git diff --check` exécuté.

```text
python manage.py test journeys.test_personal_received_requests activities.test_personal_activity scanner.test_personal_contexts
```

## Suivi

| ID | Acquisition | Reste exact |
|---|---|---|
| PP06 | Revalidation d'un mandat réel sur demandes; view/decide distincts | Invitation, délégation/retrait des responsabilités et autres scopes |
| PP07 | Consultation et décision réelles de demandes génériques REGISTRATION/RESERVATION personnelles, côté owner/mandataire, Web/API | Entrée Flutter et recette physique, autres verticales/workflows, invitations et gestion des participants après décision |
| PP08 | Aucune confusion décision ↔ droit / paiement / parcours confirmé | Délivrance/révocation Access owner selon contrats spécifiques |
| PP09 | Régression de la collection Scanner réussie | Flutter/caméra et contrôle d'usage effectif |
| PP10 | Aucune réservation de capacité inventée lors de la décision | Configuration, placement, concurrence et refus owner |

Aucune migration, IA, production, déploiement. La tranche reste partielle et n'annonce pas la clôture PP07–10.
