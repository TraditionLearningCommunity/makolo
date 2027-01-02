# MC3 — Restauration de JourneyArtifact

Parent `914938bda7b1423151703bad52f56c2792456cd4`. Les dix références déjà qualifiées dans trois restaurations PostgreSQL distinctes ne sont pas réexécutées. JourneyArtifact est un propriétaire supplémentaire dans le store déjà exercé private_media (journeys/storage.py, collaboration_models.py). Le propriétaire métier est distinct de PersonalAsset et ConversationAttachment.

## Protocole

Trois fichiers synthétiques : deux versions de CV (la première SUPERSEDED, la seconde DRAFT, lien supersedes/version explicite), et un certificat RESTRICTED. Journey, Step, bénéficiaire, Activity et relations d'affectation établis par les services existants. Deux titulaires de rôles Activity sont affectés ; l'affectation d'un acteur auparavant autorisé est terminée par le service owner. Les contrôles capturent les états réels, métadonnées, taille, SHA256, octets, espace de fichiers privé sans URL brute, inventaire exact et relations avant/après.

La capacité de consultation case (artifact_for_download) n'est pas la capacité d'export : le bénéficiaire et le gestionnaire affecté disposent du premier accès ; l'ancien affecté et le tiers ne le disposent pas. Le propriétaire de l'export reste Sharing : réelle route journeys:artifact-download, avertissement préliminaire, confirmation explicite pour la version exportable, refus des non-bénéficiaires, des versions remplacées et des documents RESTRICTED. Pas de nouveau droit ni d'exception de restauration. Le geste de vérification export peut émettre ses événements synthétiques existants ; ces événements ne sont pas une preuve de reprise de file/outbox.

## Qualification attendue

Nouveau test SQLite de fixture uniquement, puis classe PG opt-in distincte utilisant le lanceur natif MC3 existant, mêmes gardes de DB jetable, loopback, cible unique et vérification des références dans subprocess, sans mutation d'infrastructure réelle.

```sh
python manage.py test core.test_mc3_postgresql_restore.JourneyArtifactRestoreFixtureTests
MAKOLO_MC3_PG_LAB=1 MAKOLO_MC3_SHA=<SHA_exact> python manage.py test core.test_mc3_postgresql_restore.JourneyArtifactPostgreSQLRestoreTests
```

Aucune exécution effectuée par l'agent à cette étape ; ne pas compter ces trois références dans les dix preuves antérieures avant réception native PostgreSQL. Le contrôle SQLite seul ne qualifie qu'une fixture source. Ni reviews, ni toutes les variantes d'autorité/export ni tous les artefacts ne sont couverts. Aucune preuve d'exploitation off-host, snapshots DB/store concurrentes, RPO/RTO, rollback réel, reprise outbox/leases, production ou Observer. Aucun code runtime, modèle, migration ou autorisation modifié.
