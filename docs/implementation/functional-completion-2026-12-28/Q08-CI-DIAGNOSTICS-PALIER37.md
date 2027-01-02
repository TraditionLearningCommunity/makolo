# P37 — CI : diagnostics et corrections isolées des causes confirmées

Référence PR522 HEAD 06bc7bee0a47aa708e6435e803c884edb8f59307. Aucune intelligence, aucun push/main/deploy, aucun contournement du refus du bootstrap local.

## État d'exécution observé sur ce HEAD

- CI 52544433092 : pr-fast et spec-kit-integrity réussis; e2e 162570519723, Django 162570520552 et les six jobs PostgreSQL en cours à la dernière consultation, aucun verdict prématuré.
- Mobile 52544433430 : scope 162570500044 réussi, Flutter 162571536484 a réussi résolution des dépendances/lock, génération, politique codegen, format, architecture guard, flutter analyze, tests de régression Subscription. Suite impacted en cours; logs téléchargés pendant exécution indisponibles (404 BlobNotFound), pas un échec applicatif en soi.
- Security 52544432999 job 162570340495 : audit Python runtime échoue, 1 vulnérabilité connue dans 1 paquet (Pillow 13.0.0, CVE-2026-137940, champ Fix Versions vide dans la sortie pip-audit du runner). Les étapes suivantes ne courent pas, d'où absence de verdict Bandit/agent/npm. La vulnérabilité continue de bloquer le job.

## Security : correction du flux de preuve, pas du verdict de risque

Sources primaires consultées le 29 décembre : https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9 annonce version corrigée 13.1.0, https://github.com/python-pillow/Pillow/pull/10641 correctif fusionné 27 novembre; la page officielle PyPI https://pypi.org/project/Pillow/ indique toujours dernière publication 16 octobre 2026, 13.0.0, et la page 13.1.0 n'est pas accessible. Base advisory GitHub https://github.com/advisories/GHSA-rr9w-vmjp-9cg9 répertorie les versions jusqu'à 13.0.0 et aucun paquet corrigé disponible. Aucun appel direct ImageMath/_imagingmath dans code Python Makolo (recherche par nom, pas certification d'inatteignabilité transitive). Dépendance utilisée pour images, validation, médias, PDF ; ne pas la supprimer arbitrairement. Pas de downgrade ni ignore-vuln.

Workflow : ancien bloc de deux pip-audit échoue dès le premier, empêchant le second et les étapes indépendantes. Séparation en runtime et agents, conditions non-annulation + setup Python réussi sur audits et contrôles indépendants, puis npm audit dépend strictement de npm ci réussi. Échec de toute étape conserve échec du job, pas de continue-on-error ni changement seuil/commande/runner/concurrency. Les pins restent identiques; aucun job supplémentaire. Ainsi on obtient résultats indépendants même si Pillow rouge, sans déclarer gate verte. Validation statique YAML et bash -n de tous blocs, mêmes commandes et versions, vérification conditions et 4 cas d'éligibilité (normal, audit runtime échoue, setup échoue, annulé); ce n'est pas une simulation GitHub exécutée. Pas de nouvelle invocation CI.

## Mobile : mécanisme du blocage long et réparation de fixtures

Ancien run P32 52529330962 job 162518570729 : erreurs répétées de timers Drift lors de StreamBuilder.unsubscribe/dispose, puis cascades Flutter binding !inTest et tests bloqués 10 minutes, annulation de job à 45 min. Source Flutter 3.47.3 locale déjà présente, packages/flutter_test/lib/src/widget_tester.dart ligne204 transmet le timeout explicite de testWidgets ou binding.defaultTestTimeout, packages/flutter_test/lib/src/binding.dart ligne2240 fixe 10 minutes; l'option CLI --timeout 3m seule n'élimine donc pas ces dix minutes. Aucun timeout artificiellement réduit ou global config introduit; traiter fixture lifecycle d'abord, laisser les échecs visibles.

Delta limité aux tests:
- PresentationHarness réutilisé : testWithLocalStorage appelle exactement testWidgets, réalise exercise, démonte widget dans finally et pompe une fois pour exécuter le timer zéro de fermeture Drift avant contrôle des invariants et fermeture base. Aucune capture/suppression d'exception.
- Journey N3 5 scénarios : DB réelle memory ouverte en setUp hors fake-clock, fixtures mises en base dans tester.runAsync avant premier frame, démontage garanti puis tearDown. Garde tous les énoncés (couverture locale, pas de fausse préparation, ressources, Form, obligation Payment). Le test non-widget existant reste inchangé.
- Détails Conversation 4 scénarios : préparation hors fake clock et démontage/pump garanti. Garde restrictions de confidentialité, état personnel, ressources et membres.
- Point UX 4 scénarios : préparation réelle mock owner refreshDetail hors fake-clock et fixtures Drift, démontage/pump garanti. Préserve toutes assertions et quantités, aucune mutation réelle. Cette réparation est fondée sur les logs de timer et les attentes directes avant pump; elle ne prouve pas à elle seule la résolution des 10 minutes.

Dart 3.13.3 déjà installé : format --output=none --set-exit-if-changed 4 fichiers 0 réécriture, code 0. Assertions expect conservées à effectifs identiques Journey19, ConversationDetails20, Point19 (inspection des payloads et callbacks). Aucun analyze/test Flutter local : bootstrap avait été bloqué par auto-review; aucune nouvelle tentative. À requalifier ciblé en CI autorisée. Aucune modification de test de sécurité/contrat applicatif ni des fichiers P34–P36.

## Économie et suites

Les annulations dues aux pushes successifs sont explicables par concurrency.cancel-in-progress=true voulu pour les PR révisions obsolètes, différent des timeouts de tests. Éviter publications successives tant que les contrôles utiles de HEAD actif ne sont pas terminés. Ne pas certifier une révision annulée. Les jobs actuellement en cours seront réexaminés à leur clôture. Garder audit sécurité bloquant jusqu'à publication officielle vérifiée de la dépendance corrigée. Aucune certification production.
