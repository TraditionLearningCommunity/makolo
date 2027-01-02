# M25 — Qualification ciblée de confidentialité des diagnostics (Q2D09, Q2E10)

Base 7e2f02ed43468542c035e4ca9c53640e755f0548, PR522. Décisions Q/P2D09 et E10 (matrice canonique) : consolider les protections de l'existant, aucune collecte intrusive, aucun service télémétrique obligatoire, zéro donnée interdite dans les scénarios qualifiés. Les portes R1/R2 et le programme M25 global restent ouverts. Supply-chain et Pillow restent M10; aucun changement de dépendance ni exemption.

Sources propriétaires : [Runtime PAR-1C](../../../architecture/mobile-par1c-runtime-services.md), [Read path](../../../architecture/read-path-performance-foundation.md), [Phase II qualité](../phase-2/05-QUALITE-INDUSTRIELLE.md), [Matrice](../10-MATRICE-DECISIONS.md). Code effectivement examiné : core/logging_filters.py, core/error_views.py, core/web/performance.py, core/web/request_context.py, discovery/telemetry.py et discovery/intent.py ; mobile/lib/observability/observability.dart, mobile/lib/runtime/observability_bootstrap.dart, makolo_runtime_bootstrap.dart, main.dart. SDK local verrouillé sentry_flutter/sentry 9.30.1 : captureEvent, SentryClient, Scope, Hint et sérialisation de l'enveloppe. Pas d'introduction d'une autre plateforme.

## Backend : cinq contre-exemples réels

Tests canaris synthétiques sur les frontières propriétaires réelles sans base : 5 FAIL sur l'ancien code, 1 PASS no-op. Sources observées :

| Défaut montré | Correction bornée |
|---|---|
| Le filtre secret reconnaît l'ancien chemin password-reset mais pas le chemin actuel /account/password/reset/uid/token/ ; clés JSON citées non reconnues. | Masquer les deux formes de route et la valeur des clés secrètes citées, y compris espaces. Conserver texte diagnostique non secret. |
| Formatter ajoute après filtrage le brut de l'exception et stack_info (URL, email, conversation). | Garder type et coordonnées module/fonction/ligne des 32 dernières frames, ne pas produire messages arbitraires, source lines, locals, chemin absolu ou raw stack. Le filtre fonctionnait uniquement sur getMessage. |
| error_500 journalise le path concret, y compris valeurs de route sensibles. | Conserver incident ID et nom de route URLconf, pas path/query. Route inconnue : <unresolved>. Le résultat 500 reste identique. |
| L'enveloppe performance opt-in journalise le X-Request-ID bien formé mais privé et la méthode HTTP libre. | ID éphémère généré serveur, méthode standard ou OTHER. Conserver route, statut, durée, volume, SQL count et mode ; ne lire aucun payload de réponse. Le volume reste en octets. Le mode désactivé ne collecte ni trace ni requête. |
| Discover recopie une valeur vertical arbitraire de l'intention dans metadata du LogRecord. | Allowlist du vocabulaire métier event/transport/service/other ; inconnu devient "". Conserver métriques et flags agrégés sans requête libre. |

Le filtre texte reste best-effort, pas un classificateur universel de PII. Les producteurs doivent respecter le contrat ; aucune certification des logs arbitraires d'autres domaines, des erreurs persistées de workers, d'un export futur vers un format qui inclurait tous les champs LogRecord, de logs HTTP externes, du fournisseur d'hébergement, des dump/debug ou du runtime Intelligence reporté. Les mécanismes existants de rotation des logs Django restent 5 MiB et cinq backups par fichier par défaut (configurables), pas une mesure de rétention temporelle. Aucune politique de TTL réelle inventée.

## Mobile : preuve enveloppe complète

Ancien reporter + SDK 9.30.1 réel, avec Transport fictif en mémoire, DSN exemple.invalid et aucun appel réseau : 1 FAIL de confidentialité, 1 PASS no-op. La sérialisation complète a montré les canaris profil/email, breadcrumb conversation/URL, objet exception/token, chemin de stack, note, nom de fichier et octets d'attachment. Les anciens tests tags et sélection runtime (3/3 PASS) n'exerçaient pas ce problème.

Le SDK construit d'abord event avant beforeSend, puis ajoute les attachments provenant de scope/hint et le header de trace. Un filtre de noms de tags, ou une redaction isolée de message, ne garantit donc pas l'enveloppe. Les deux vrais callers (main/workmanager et bootstrap local_notifications) gardent service et phase initialize ; le reporter conserve feature/state bornés et catégorie d'erreur (pas message ou stack brut).

Correction owner :
- Le reporter construit exclusivement l'événement minimal, sans transmettre error/StackTrace bruts, et nettoie le scope cloné (user, breadcrumbs, contexts, extra, attachments, propagation) avant capture.
- Le gate reçoit un permis objet éphémère strictement interne à ce reporter, vérifie le message/logger constants, retire le permis, efface les hint attachments/screenshot/viewHierarchy et recrée le SentryEvent allowlist. Même une capture directe qui imite ces chaînes ne passe pas. Pas une preuve contre un processus compromis.
- L'environnement est fermé à dev/beta/prod, release à format de version numérique ou SHA hexadécimal (non libre). Pas d'identité device/app utilisateur, localisation, données personnelles, transaction métier, URL ou token dans le payload. Le SDK garde son metadata version, le DSN public configuré, un event_id et trace_id éphémères, et l'environnement/release validés dans les headers.
- Init utilise le cœur Sentry déjà réexporté par le package verrouillé existant. L'ancien chemin SentryFlutter.init activait par défaut des collecteurs automatiques/natifs non qualifiés par ce test. Il est explicitement suspendu tant qu'une protection équivalente des enveloppes natives, des sessions, crash/replay, captures et traces n'est pas démontrée. Ne pas annoncer crash natif livré/consolidé. Le contrat documenté PAR-1C garantit reporter optionnel, no-op, configuration environnement et dégradation sans bloquer les actions : conservés. Les captures SDK non propriétaire, logs, metrics, feedback, transactions et breadcrumbs sont désactivés/refusés, aucune nouvelle télémétrie. Sentry absent ou init échoue : no-op.
- Rapport utile : catégorie erreur bornée, service/phase/feature/state, release/environnement, corrélation incident éphémère. Pas de nouvelle automatisation ni d'obligation externe. Les futures politiques de rétention du fournisseur/externalisation, quota et débit en configuration réelle restent à revoir; aucun compte Sentry ni stockage distant n'a été ouvert ici.

Ces tests ne certifient pas une installation Android/iOS réelle ou l'ancien SDK natif, ni l'accès fournisseur réel, ni le comportement d'un appareil compromis. Ils qualifient uniquement le reporter explicite et son enveloppe Dart transportée vers le fake, la sélection no-op et les frontières backend décrites.

## Conditions SDK

Flutter 3.47.3 / Dart 3.13.3 déjà présents, dépendances exactes déjà en cache, `flutter pub get --offline` réussit sans changement pubspec/lock ; `flutter test --no-pub --concurrency=1` sur trois petits fichiers et analyse ciblée. Pas d'installation ou contournement du précédent compiler exit d'autres tests lourds ; ce défaut n'est simplement pas reproduit sur ce périmètre. Ne pas en déduire que tout le runner Mobile/Android est qualifié. Le SDK partagé ne doit être utilisé que dans un environnement ayant les permissions d'écriture requises.


## Résultats exacts

Arbre code/test `a6c6807242b139fa182605278e375e57793dbdd8`, objet `8b204f5a404605e5169e6dfe55fc3f449962b24f`. Arbre local Git calculé identique, `diff --check` propre. Les seuls ajouts suivants sont ces documents.

| Qualification | Résultat |
|---|---|
| Backend canaris RED | 5 FAIL, 1 PASS no-op ; pas de base |
| Backend canaris + ancien filtre, GREEN | 7/7 PASS |
| Backend SQLite fraîche, canaris + ancien filtre + envelope performance et vraie page 500 | 9/9 PASS, 0 SKIP/ERROR, 0,466 s tests, destruction base, exit0 |
| Flutter historique | 3/3 anciens tests PASS, offline |
| Flutter RED full-envelope actuel | 1 FAIL confidentialité, 1 PASS no-op |
| Flutter version corrigée, replay final avec schéma événement exact, header et capture non owner | **6/6 PASS**, aucun réseau, fake transport |
| Flutter analyze ciblé sur cinq fichiers | No issues found, 34,4 s (avant ajout des seules assertions de schéma final, qui compilent et réussissent) |
| Migrations | No changes detected |

Une tentative intermédiaire Flutter a échoué à la compilation en raison d'une syntaxe de cascade Dart des callbacks ; correction en affectations séparées, replays réussis. Pas d'échec dissimulé. Le test final vérifie **l'enveloppe entière sérialisée**, exactement un item event, ensemble de champs autorisés strict, tags bornés, absence de user_id/transaction/replay_id dans trace header, absence de pièce jointe et aucune capture directe, y compris événement copiant le marqueur du reporter. L'initialisation en échec choisit NoopCrashReporter et n'expose que le type. Les canaris et données restent synthétiques. Aucune capture réseau réelle.

```sh
python manage.py test core.test_observability_privacy core.test_operational_readiness.LoggingRedactionTests core.test_performance_foundation.PerformanceEnvelopeTests core.test_web_product.RoleAwareWebProductTests.test_product_500_page_exposes_only_correlation_identifier --noinput --verbosity 2
python manage.py makemigrations --check --dry-run
cd mobile
flutter pub get --offline
flutter test --no-pub --concurrency=1 test/observability_privacy_test.dart test/observability_test.dart test/observability_runtime_test.dart
flutter analyze --no-pub lib/observability/observability.dart lib/runtime/observability_bootstrap.dart test/observability_privacy_test.dart test/observability_test.dart test/observability_runtime_test.dart
```

[Preuves et limites détaillées](M25-OBSERVABILITY-PREUVES.md). Aucun PostgreSQL nécessaire, aucune CI distantes ni recettes physiques exécutées. Aucune ref/main, publication native, déploiement ou nouveau service de télémétrie. Les modifications sont indépendantes des lots Q07 et F3. R1/R2 restent ouverts; la configuration vraie des appareils et la rétention fournisseur ne sont pas attestées.
