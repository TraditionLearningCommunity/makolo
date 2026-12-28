# Qualification effective du produit Makolo — 28 décembre 2026

Révision applicative évaluée : `2683041703637dc749edd0ce3e0a8f563e3ad02f`, PR #522, base main `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Aucun développement, déploiement, migration distante ni fusion main. Ce rapport prolonge le registre historique R01–R14. Il n'est pas un certificat de mise en production.

## Verdict exécutif

Le patrimoine est substantiel et doit être réutilisé. Les principaux parcours Web, services métier et autorisations disposent de preuves isolées réelles. Cependant, la branche n'est pas prête pour une release : deux fichiers Dart ne sont pas parsables, le Mark multimodal ne transforme pas encore complètement les reçus en résultats, une action de confirmation Mark déclenche 500, certaines réponses checkout présentent un état périmé, la fusion de comptes reste un chantier distinct, la CI exacte est rouge et la qualification Android/Web graphique complète n'est pas acquise. Certaines défaillances des tests correspondent à des fixtures/mocks ou du vocabulaire périmés et non à des anomalies métier établies.

## Contrôles réellement exécutés

| Lot | Exécution | Résultat |
|---|---|---|
| Backend B1 | 395 méthodes Django isolées | 377 réussites, 14 échecs et 4 erreurs |
| Backend B2 | 99 méthodes P0 | 88 réussites, 4 méthodes en échec (6 sous-échecs rapportés), 7 erreurs |
| Découverte | 22 méthodes de trois suites | 18 réussites, 4 échecs d'assertions de présentation (pas de conclusion sur une absence fonctionnelle) |
| Mayele | 136 unittest | 136 réussites, bibliothèque autonome |
| Web | 20 scénarios distincts, 30 exécutions, 191 requêtes instrumentées (150 dans les résultats finaux) | 16 réussites ciblées, 3 partielles, 1 anomalie 500 |
| Flutter | Dart 3.13.3, format en lecture seule, 659 sources lib/test | 2 erreurs de syntaxe, 1 divergence de format ; pas d'exécution Flutter/Android |
| Audit fusion | `audit_account_merge --format=json --require-classified` | retour 1 ; 316 relations directes, 219 non classifiées, 97 éléments indirects à revoir ; 370 modèles |

Les 652 méthodes des quatre lots Python sont des exécutions cumulées, non des scénarios métier indépendants; elles ne doivent pas être additionnées aux requêtes Web pour calculer une couverture. Sources, tests historiques et hypothèses sont distingués dans les annexes. Les 440 documents indexés et 633 déclarations Web ne signifient pas autant de documents lus intégralement ou de routes qualifiées.

Environnement : tests Python 3.12/Django 5.2.20, SQLite isolée, jeux synthétiques, mails locaux, aucun fournisseur réel. Les tests PostgreSQL historiques ne sont pas un nouveau test PostgreSQL; le teardown PostgreSQL abonnements signalait un accès concurrent à la base. CI exacte historique : [CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52282311478) 4369 tests, 103 échecs, 62 erreurs, 76 skips ; analyse du registre `CI-FAILURES.json`. [Security](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52282311541) signale des vulnérabilités Pillow et pypdf; consulter avis officiels avant correction. Chromium absent, installation HTTP 403, script Playwright préparé mais non exécuté. Flutter incomplet, SDK/Android/KVM indisponibles, aucune expérience réelle sur appareil. Pas de qualification d'instance déployée.

## Ce que les résultats changent dans les priorités

- Ne pas réécrire Recognition, Loyalty, Partners, Space Documents, Funding, Journey, Platform, Discovery ou les outils métiers MT8 : propriétaires, permissions et surfaces existants. Le travail résiduel est pour partie de raccorder et de qualifier leurs actions native/Web, pas d'inventer des entités.
- Les suites de découverte M5 et findability testent la pertinence, les raisons et les exclusions de confidentialité. Quatre tests M8B ont défailli après certains contrôles positifs (texte vide, CTA, aria-label, copy). Inspecter les actions réellement rendues, ne pas supprimer les contrôles. Le besoin R11 est plus exigeant : transformer l'inaccessibilité en chemin d'action avec provenance et droits. Mayele a passé 136 tests de contrat mais aucune importation opérationnelle dans le pipeline Discovery n'a été établie. Molongo et la philosophie des trous noirs informationnels ne sont pas prétendus mis en service.
- Le reçu multimodal (R01) est natif, durable, réessayable et privé; il reste `staged`. Le résultat textuel est possible, mais les phases 3–5 du contrat de décembre ne sont pas réalisées. Ne pas réintroduire « Mes réceptions » ni fabriquer des résultats.
- Flutter : deux apostrophes non échappées dans `mobile/lib/features/day_of/day_of_screen.dart:195` et `mobile/lib/features/space/space_occurrence_screen.dart:221` empêchent parses/builds. Aucun défaut de performance matérielle ne se déduit du parseur.

## Travaux restants, séquence proposée

| Lot | Nature | Dépendances / propriétaire | Critère de fermeture |
|---|---|---|---|
| Q01 P0 Socle | Corriger code et requalifier CI | Dart syntaxe, sûreté dépendances, exact SHA CI | Compilation/analyse Flutter, tests Python sans affaiblissement, audit de dépendances ; traiter fixtures obsolètes avec contrat explicite, reproduire PostgreSQL |
| Q02 P0–P1 Intégrité fonctionnelle | Corriger backend + Web | `core/mature_experience_views.py:469–481`, `commerce/native_*checkout_api.py`, `sharing/inbound_bundle_services.py`, projection mandat workspace | Mark confirmation fonctionne sans 500 et refuse cible invalide, ordre gratuit renvoie confirmed/replay même ID, réception sans links assure atomicité, responsabilité principale déterministe sans perte des autorisations |
| Q03 P1 Intention multimodale | Raccorder backend/Web/mobile | R01/R02, phase2 réception qualifiée avant phase3, propriétaires Sharing/Mark/Discovery/Requirements | Texte, lien, pièces et voix traités si autorisés, clarification, vrai résultat, reprise, idempotence et refus, aucune action automatique illégitime |
| Q04 P1 Parcours de l'opportunité | Raccorder / vérifier | R11, services déjà natifs preparation/readiness/requirements/journeys, Discovery | Besoin/obstacle → démarche/ressource → preuve → reprise, confidentialité ; évaluer séparément promesse trous noirs/Mayele |
| Q05 P1 Espaces et économie | Raccorder / vérifier, sans module concurrent | R03–R08, R12, source owners | Handoffs et retour, reconnaissance + fidélité + partenaires selon mandats, actions finance, documents et huit archétypes, Web/mobile selon besoin |
| Q06 P1 Jour J et continuité | Vérifier et corriger réellement | R09/R10/R14, Flutter Q01, owner Access/Operations/Scanner, Sync | Appareil Android, offline/online, authentification/expiration, Live opt-in, validation QR sans fuite, refus correctement restitué, doublons et reprise |
| Q07 distinct R13 | Compléter seulement si décidé | Audit I0, matrice owners, consentements préexistants | Toutes relations classifiées, dry-run exact, choix explicite et rollback, droits et données non agrégés sans consentement |
| Q08 release | Configuration et recette | Q01–Q06, Q07 si requis, sécurité | PostgreSQL, build, accès et isolation, Web réel (9 largeurs et a11y), Android, preuves de réception externe contrôlées, déploiement uniquement autorisé |

## Matrice de traçabilité

Voir `MATRICE-CONSOLIDEE.md` (R01–R14, plus écarts transversaux), `backend/QUALIFICATION_BACKEND.md`, `web/QUALIFICATION-WEB.md`, `flutter/QUALIFICATION_FLUTTER.md`. Annexes indexent tous les tests exécutés et les routes/contrats inspectés, avec limites. Une correction n'est pas ordonnée ici ; le fondateur peut choisir les chantiers à engager selon le produit. Qualification complète de toutes les opérations, rôle par rôle, en Web graphique et mobile réel reste non acquise. Les configurations fournisseurs, financiers, OAuth, FCM et véritable appareil sont des frontières opérationnelles et non une preuve d'absence.
