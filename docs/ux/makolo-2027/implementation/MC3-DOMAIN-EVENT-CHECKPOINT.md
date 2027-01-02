# MC3 — Reprise transactionnelle Domain Events après restauration

Base `c9d41dfb1b640d96ed20b7b19eb408512719661c`. Les 13 références propriétaires restaurées dans quatre exercices natifs distincts restent intactes. Cet exercice est DB-only ; il ne compte aucun nouveau fichier. Les contrats exploitables sont `docs/operations-runbook.md`, la logique owner `domain_events/services.py`, les événements et reçus persistés `core/models.py` et la commande `core/management/commands/process_domain_events.py`. Le test historique `core/test_domain_events.py` couvre l'idempotence/les retries dans un runtime courant, mais ne qualifie pas la conservation des reçus et claims après une vraie restauration.

## Protocole discriminant

Quatre faits synthétiques émis par emit_domain_event sans processing on_commit. Instrumentation explicite uniquement dans le banc : checkpoint d'interruption (PROCESSING expiré + budget restant, reçu PROCESSED et reçu PROCESSING), PROCESSING expiré budget épuisé, PROCESSING frais, événement achevé. Trois reçus synthétiques. La vérification avant et après restauration compare tous les faits, états, compteurs et reçus. Heure de référence fixée au checkpoint déclaré, délai de stale 15 min ; ce n'est pas une simulation de délai de rétablissement opérationnel.

Le vrai recover_stale_domain_events rend un seul événement disponible, marque l'épuisé FAILED ; process_domain_events reprend le seul reçu incomplet, conserve le reçu réussi exact (identité, horodatage, compteur), laisse les autres événements inchangés quand applicable, et ne reclaim rien au deuxième passage. Deux consommateurs synthétiques sont enregistrés avec l'API du registre, le dispatch de test limité à ces deux entrées, aucune exécution d'un fournisseur ni d'un consumer métier réel. Le handler synthétique comptabilise ses appels en mémoire ; on n'infère pas un effet durable externe. Rejeu de la clé d'idempotence identique conserve le même fait, replay divergent refusé ; quatre faits restent persistés.

Le lanceur natif existant accepte explicitement un mode DB-only, sans copie de store et sans comptabiliser de fichiers ; chemin et contrôles des quatre précédentes classes inchangés. Le test SQLite valide l'état source + la reprise du processor, et le test PG valide la même reprise dans une cible natif dump/restore isolée. Aucun ajout de service, modèle, migration, droit ou règle runtime.

## Exécution

```sh
python manage.py test core.test_mc3_postgresql_restore.DomainEventCheckpointFixtureTests
MAKOLO_MC3_PG_LAB=1 MAKOLO_MC3_SHA=<SHA_exact> python manage.py test core.test_mc3_postgresql_restore.DomainEventCheckpointPostgreSQLRestoreTests
```

À ce stade candidat préparé, pas de test exécuté par cet agent. Le résultat natif devra être attesté séparément des 13 références fichiers. La reprise d'un reçu inachevé ne prouve jamais exactly-once d'un effet externe non acquitté (ni reprise réelle des workers, lease concurrente, crash d'un worker encore en vie, outbox Flutter, providers, emails, push, automatisations métier, ou tous événements). Le mode est borné à la reprise quiescente à un checkpoint sur DB synthétique. Pas de garantie off-host, RPO/RTO, rollback opérationnel, ni impact sur données réelles. Aucun ref.

## Réception effective dans les deux laboratoires

Le coordinateur a exécuté le candidat code exact `de741daa480470c1ec7bf687feebcb32c7584a54` dans les laboratoires synthétiques isolés, avec Python 3.13.5, Django 5.2.20 et Pillow 13.1. Aucune connexion à une base réelle ni invocation de provider.

| Contrôle | Résultat | Temps du corps | SHA256 journal |
|---|---:|---:|---|
| SQLite DomainEventCheckpointFixtureTests, contrôle source et reprise | **1/1 PASS**, zéro skip/erreur | 0,026 s | `ea160c6d6f18b8bb384d997a1f9ee8e0f96a7a99a493ab92fe35e91e3b0ea72d` |
| PostgreSQL 16.16 natif DomainEventCheckpointPostgreSQLRestoreTests, restauration et reprise | **1/1 PASS**, zéro skip/erreur, **4/4 enregistrements de checkpoint DB** | 15,410 s | `d71d3766e5c8befe01e465809ff522b123ae7476a8ade8097a0dc6e67b47fa5d` |

Archive native PostgreSQL : **2 072 802 octets**, SHA256 `d66fa41f0f98d4728eb12b60c83caf79629d56a8cca66f5751b5acb7561e4ac6`. Âge du point quiescent **0,277 s** ; restauration→vérification complète **12,202 s** ; arrêt du serveur local confirmé.

Les quatre faits et trois reçus persistés sont comparés avant et après restauration par le vérificateur. Les assertions exécutées distinguent claim expiré avec budget, claim épuisé, claim frais et fait déjà achevé. Seul le handler synthétique interrompu est appelé, le reçu réussi reste exactement inchangé, et le replay divergent est refusé. Ce résultat concerne la mécanique owner et la conservation des états, pas l'unicité d'un effet externe réel non acquitté.

Les **13/13 références de fichiers** des quatre exercices natifs précédents restent distinctes de ces **4/4 enregistrements DB (3 reçus associés)**. Ce nouveau cinquième exercice natif est DB-only : aucune référence fichier supplémentaire n'est comptée. Les temps et hashes sont ceux des artefacts du coordinateur ; aucune exécution supplémentaire dans cet addendum. Les limites précédemment documentées restent applicables, en particulier reprise réelle des workers/appareils, effets externes, concurrence des leases, tous propriétaires et providers, off-host, RPO/RTO, cohérence sous charge et rollback. Aucune modification runtime ni ref.
