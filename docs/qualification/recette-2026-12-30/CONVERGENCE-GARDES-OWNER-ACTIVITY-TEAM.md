# Convergence — gardes owner Activity et Team

Base bd9d2ec9927bef44e3d3ff73f2c9bb01cfbc47a5. Vérification de la duplication signalée par audit Platform, sans modifier la logique owner, les règles de capacité, les locks utiles ou les modèles.

## Activity

`activities.services.create_activity` exécutait deux fois de suite `resolve_entitlement` sur le même sujet canonique (Space ou Profile propriétaire) et le même feature activities.create. Même condition négative `not allowed`, aucune mutation ou condition métier entre les deux. Le premier contrôle et son message de refus, testé en Web, demeurent ; le second et l'import en double sont retirés. Le reste (owner unique, activité d'un Space opérationnel, identité Profile, création, autorité et événements) est inchangé. Les deux lectures pouvaient différer si une souscription évoluait ou une échéance intervenait entre elles ; leur répétition ne garantissait aucune sérialisation de cette souscription jusqu'à la mutation. La décision unique demeure immédiatement avant la création. La garde de rejeu PP01 reste séparée et inchangée.

## Team

`organizations.services.add_or_update_member` verrouille l'Organization avant contrôle de droits et appelle `require_team_member_capacity`, puis relance un verrou identique et une requête de membership actif, puis le même entitlement. La garde propriétaire existante dans `organizations/team_entitlement.py` vérifie la même appartenance distincte (Team actif, TeamMembership ACTIVE, user) et utilise le même quota team.members, exemptant un Profile déjà compté et une valeur de quota non configurée ; elle est **plus stricte** car elle refuse aussi l'absence de Subscription canonique. Le premier verrou Organization et ce helper sont conservés exactement, avant toute écriture Team/Mandate/legacy. Le second bloc est redondant et retiré. Le pont legacy et les autres admissions qui appellent ce helper sont inchangés, de même que le maintien de membres déjà comptés, ajout dans un autre Team, refus des nouveaux profils au plafond, permissions et rôles cumulés. Un verrou sur le même Organization déjà détenu par la transaction ne rajoute aucune exclusion mutuelle ; la répétition du resolve_entitlement ne verrouille pas elle-même Subscription.

## Qualification préparée

Tests historiques de `subscriptions.test_lot3_enforcement` (feature suspendu/false, unconfigured quota, plafond et profils déjà comptés, legacy conversion/réactivation, rôles), `subscriptions.test_lot5_team_concurrency` (course PG dernier slot), `activities.test_personal_activity`, `activities.test_personal_activity_creation`, `organizations.test_space_activity_drafts`. Trois scénarios ajoutés au test Lot3 : wraps du vrai resolver vérifiant une évaluation par propriétaire Activity, wraps du helper/second module vérifiant une évaluation team.members pour nouveau Profile et zéro pour Profile déjà compté, plafond toujours refusé ; fixture synthétique d'un Space sans Subscription canonique, admission refusée sans membership. Aucun résultat simulé du resolver. La CI PostgreSQL doit conserver le test de concurrence.

Sources exactes consultées via connector, comparaison statique ; runtime absent de l'agent. Aucun test exécuté ni résultat RED/GREEN attribué à ce candidat. Root exécute dans copie isolée synthétique. Aucun changement production/ref/déploiement/migration.


## Rejeu indépendant 2027-01-02

Sur l'archive Git exacte `0e2f6b951d8319847584b5988ebb163b55f8b48d`, Python 3.12.16, Django 5.2.20, dépendances épinglées, `DJANGO_ENV=test`, SQLite isolé, aucune DATABASE_URL : `python manage.py test subscriptions.test_lot3_enforcement activities.test_personal_activity activities.test_personal_activity_creation organizations.test_space_activity_drafts --noinput -v 1`. 26 tests découverts et exécutés, 25 PASS, 1 PG-only ignoré, aucun échec, 7.068 s hors migrations, system check propre. Journal SHA256 `d84ea1b1f11c3e745924594e9650fa941bd4f1d1b753c8a0789628d26146c04a`. La CI existante conserve `subscriptions.test_lot3_enforcement` et `subscriptions.test_lot5_team_concurrency` (PG), aucune modification de ces obligations. Requalification PostgreSQL et centrale à faire sur SHA publié, aucune recette physique ou intervention réelle.
