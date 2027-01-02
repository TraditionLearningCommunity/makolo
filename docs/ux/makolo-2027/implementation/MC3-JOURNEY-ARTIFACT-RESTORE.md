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

## Réception effective sur le candidat exact

Le coordinateur a exécuté les deux contrôles sur `12c59c1ea1423832bcbb8772cf1847a09cac7ee1`, avec DB synthétiques et stores isolés. Le PostgreSQL natif 16.16 a été reconstruit à partir de la source officielle déjà identifiée dans [la preuve initiale](MC3-QUALIFICATION-POSTGRESQL-ASSOCIEE.md), archive SHA256 `9d5cd8633043b75740d5d59749c6b7365e6aeb53c47098b1a5e80bb18f87881a`. Aucun service hébergé ni donnée réelle.

| Contrôle | Résultat | Temps du corps | SHA256 journal |
|---|---|---:|---|
| SQLite, fixture source uniquement | **1/1 PASS**, aucun skip | 0,586 s | `8999a797925da5ce5fa54d05c91581a7c58c52241a655d259fa879c69474ab1e` |
| PostgreSQL 16.16 natif, dump puis restauration DB + fichiers | **1/1 PASS**, aucun skip, **3/3 références** | 19,690 s | `4136a7bd465f086600a2a2108cdab4be5f3730fbabc362e28008f27955e7d087` |

Les refus 403 sont attendus. Les assertions sur les liens, versions, affectations active/terminée, octets, restrictions d'export, lecture owner et confirmation ont été effectivement exercées. Archive PostgreSQL : **2 079 028 octets**, SHA256 `95a466d92440460ab462ef7d48270b3b6e6273cb50aec9a4a48dd5d986e843c0`. Âge du point quiescent à début restauration **0,320 s**, restauration→vérifications terminées **15,522 s**. Arrêt du serveur confirmé par son log à 13:36:45.

Le bilan cumulé est **13/13 références** sur quatre exercices natifs indépendants (5+3+2+3), et non une sauvegarde unique, exhaustive ou opérationnelle. Les trois références supplémentaires partagent private_media avec d'autres propriétaires déjà exercés. Les empreintes ci-dessus appartiennent aux artefacts du coordinateur ; aucune nouvelle exécution ni répétition dans cet addendum. Les limites antérieures restent applicables intégralement : qualification représentative de production, tous propriétaires/stores/providers, cohérence sous charge, stockage hors hôte, réconciliation outbox/leases, rollback et objectifs RPO/RTO. Aucun changement applicatif ni ref.
