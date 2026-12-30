# Couverture personnelle — PP04 / PP05, préparation de dates et handoff Jour J

Base consolidée `b735a2caab3e0935b17a50197abd2b4f9236f259`. Les sept fichiers préexistants modifiés ont été confrontés à leurs blobs GitHub exacts. Cette tranche prolonge [PP01–03](PP01-03-ACTIVITES-PERSONNELLES.md), sans toucher les modifications Flutter parallèles.

## Écart confirmé et périmètre de l'implémentation

L'Activity générale personnelle pouvait être créée en brouillon. `activities.services.create_occurrence/reschedule_occurrence/cancel_occurrence` existaient, mais les mutations retrouvées par les interfaces étaient celles des verticales Event, Transport et Obtention. L'URLconf générale Occurrence n'exposait que le détail. Le service général de date est réutilisé, pas réécrit. Cette tranche prépare des dates **en brouillon, pour une Activity personnelle générique elle-même DRAFT**, non une offre de spectacle, transport, prestation ou autre verticale et non un programme de publication.

- Web : reprise du brouillon personnel → « Préparer les dates » → liste paginée → enregistrement d'une date → reprise, changement de date/heure/fuseau et annulation explicite du brouillon. Aucune invention du lieu, de la date, de la disponibilité, d'un créneau généré ou d'une occurrence planifiée. Une ancienne date annulée reste visible et n'a plus de commande de préparation.
- API : GET de brouillon PP01 ajoute `links.occurrences` lorsque le propriétaire canonique peut préparer ces dates génériques. GET/POST `/api/v1/activities/personal/<activity_id>/occurrences/` ; GET/PUT `.../occurrences/<pk>/` ; POST `.../occurrences/<pk>/cancel/` (objet vide). Collection paginée, brouillon et annulations historiques sans opération de suppression. Champs structurés timing_kind, timezone, start_date, start_time, end_date, end_time; PUT remplace la préparation temporelle et utilise la validation canonique. La distinction date-only/all-day/exact reste celle du modèle existant.
- Le service vérifie ACTIVITY_MANAGE direct à chaque commande, sans élargissement plateforme/superuser, verrouille Activity puis date dans une transaction, exclut les occurrences issues d'un planning et les dates non DRAFT. Relance d'une annulation déjà effectuée retourne le résultat canonique sans nouvel événement. Aucun autre statut ni champ propriétaire autorisé. Le test ne certifie pas les courses simultanées multi-acteur ni replay automatique du POST de création.
- Détail Occurrence ordinaire : le participant conservait les liens Jour J et Live personnels, mais l'acteur personnel également opérateur n'avait pas de lien vers la composition cumulative Q06. Les liens additifs `owner_day_of`, `owner_live`, `owner_scanner` et leurs capacités sont désormais issus exclusivement du **resolver Q06 existant**, lorsque celui-ci confirme la relation organizer. On ne place aucun fait opérateur ni credential dans le détail ordinaire. Le lien Live suit son opt-in et sa fenêtre canonique. Les liens participant historiques sont inchangés. L'API propriétaire et les vues Web réévaluent chacune l'autorité. Aucune admission plus large au détail ordinaire ni gain de visibilité pour Scanner seul sur une occurrence privée.

## Vérification réalisée

Trois nouveaux scénarios réels : 
1. Préparation API, refus de statut arbitraire et zone inconnue, persistance de la date DRAFT, exact→date_only sans minuit fictif, refus tiers, annulation et refus de modification ultérieure.
2. Préparation Web via brouillon personnel, entrée collection visible, reprise et modification, révocation d'un mandat réel et refus des GET/POST suivants, annulation owner.
3. Fixture indépendante d'Occurrence personnelle planifiée avec une Journey bénéficiaire et deux mandats explicites chez le même Profile : Détail ordinaire conserve le lien participant et expose les liens Q06 owner/scanner; l'API Q06 contient participant et organizer simultanément, Web Jour J rendu et Scanner visible; Live absent par défaut, puis accessible après opt-in propriétaire et phase valide. Révocation des deux mandats conserve Jour J participant et retire les liens owner; modification Live refusée; le resolver ne rend plus les faits organizer.

Suite ciblée complète de cette tranche : 11 tests (3 nouveaux, 3 PP01, 5 Live opt-in de non-régression). SQLite **11/11 PASS** (15.414 s); PostgreSQL 16.2 **11/11 PASS** (62.013 s); server synthétique arrêté. Schéma courant ORM et seeds historiques auth/subscription réutilisés de PP01–03. Pas de revalidation de l'histoire complète des migrations. Aucun nouveau modèle, migration, dépendance, IA, production ou appareil réel. Aucun test graphique navigateur, validation Flutter ni scan réel.

```text
python manage.py test activities.test_personal_occurrence activities.test_personal_activity operations.test_occurrence_experience_live_optin
```

## Suivi et limites

| ID | Acquisition vérifiée | Reste/non qualifié |
|---|---|---|
| PP04 | Préparation date DRAFT générique personnelle, édition temporelle, annulation DRAFT, contrôle des droits et Web/API | Publication/planification de dates actives, annulation après engagement, lieu et récurrence (contrats owners propres); preuve d'exclusion exhaustive des verticales et tests de concurrence non exécutés; Flutter et appareil |
| PP05 | Handoff ordinaire Occurrence API vers Q06 cumulatif et même perspective Web Jour J; participant distinct, mandat révoqué, Live opt-in | Activity ordinaire et ses autres gestes; entrée Web depuis les activités personnelles publiées; Flutter raccordement à ces liens; toutes formes de mandat et de cumul non exhaustivement testées |
| PP06 | Révocation effective de mandats sur la date et les liens Q06 | Invitation/passation, autres responsabilités |
| PP07–08 | Aucune nouvelle fonction participants, Access ou paiement | Scénarios owner complets à qualifier selon services existants |
| PP09 | Lien Scanner uniquement lorsque Q06 le permet, retiré après révocation | Scanner réel valide/déjà utilisé/expiré/révoqué, caméra/appareil; aucun code sensible enregistré |
| PP10 | Aucune nouvelle gestion Capacity/Placement | Autorité, configuration et concurrence à tester |
| Jour J / Live | Opt-in et fenêtre, coexistence views, refus après mandat | Cas annulé déjà qualifié historiquement Q06, non rejoué ici; recette mobile et physique |

Aucune publication d'Activity/Occurrence depuis cette tranche. Le candidat ne clôture pas PP04/05 au-delà des sous-parcours testés.
