# Palier 47 — Qualification Flutter : Reader, envoi Conversation et CI

Référence `256ebf035134e61c5cb23200c50828a97c9aac0c`, PR #522. Aucun code applicatif modifié, aucun ajout de dépendance, aucun chantier UX 2027 mis en œuvre. Deux fichiers de tests existants ajustés après les échecs constatés sur le référentiel fonctionnel.

## Résultats CI bruts (révision de référence)

- [Django](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52589231171/job/162726240365) : 4498 tests, 4409 réussis, 86 ignorés, 2 échecs et 1 erreur. Les trois exceptions appartiennent à Intelligence (création concurrente fournisseur, absence configuration chiffrement, timeout fournisseur), hors phase sans IA ; aucune neutralisation.
- [Flutter](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52589231119/job/162726719862) : 677 lignes de réussite, 657 libellés distincts, 31 groupes d'échec et 8 timeouts de 10 minutes, exécution annulée après environ 45 minutes. Ce n'est pas un résultat de suite complet. Les trois tests d'invitations C1 (décision/reprojection, erreur indépendante, liste vide) réussissent désormais. [Groupes exacts](echecs-flutter-52589231119.tsv).
- Web E2E 178 pass / 2 skip ; APK DEV, MT8, cinq lanes PostgreSQL, pr-fast et spec-kit réussis.
- Services PG [job](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52589231171/job/162726240196) T31 22/22 et T34A 32/32, annulé pendant T32 ; Conversation PG [job](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52589231123/job/162726106278) annulé. Pas de verdict sur les slices interrompues, motif précis de cancellation non établi au-delà des journaux. Ne pas déclencher aveuglément une nouvelle série.
- Sécurité échouée ; CVE Pillow déjà enregistrée, aucune exception ajoutée.

## Réparation des instruments

**Reader** : deux tests enregistrent des URL ordinaires sans Profile, alors que la frontière validée refuse ce stockage (FormatException observée, ligne 91 de DiscoveryOfflineStore). Les fixtures utilisent le Profile A ; assertions renforcées avec refus anonyme et lecture interdite au Profile B. Aucun affaiblissement de la règle ni de l'isolation.

Exécution autonome Dart 3.13.3 du vrai DiscoveryOfflineStore (blob `13ae96bf67d652d9d85af67880dbcaf3a7432c5c`) et ProfilePaths (`357815136a6ac2657b6b0a2e0619fe118797f285`), en répertoire temporaire et rootOverride. **11 assertions réelles réussies**, incluant reproduction des deux refus de l'ancien jeu, rotation à 10, séparation des deux Profiles, sérialisation de la suppression, purge distincte. [Log](proof.log), [probe](probe.dart). Le stub path_provider lève si appelé : aucun service natif Android testé. Pour reproduire, copier les deux fichiers exacts du référentiel dans lib/presentation/possibilities/ et lib/data/files/ d'un répertoire isolé, le probe à sa racine et le stub dans stub/lib/path_provider.dart. Créer .dart_tool/package_config.json avec package path_provider, rootUri ../stub, packageUri lib/, languageVersion 3.0. Exécuter `dart --packages=.dart_tool/package_config.json probe.dart`.

**Conversation** : les deux tests saisissent le texte mais ne rendent pas la nouvelle frame avant le clic ; le bouton est désactivé tant que la valeur précédente est vide. Le deuxième complète une Future avant appel de compose (StateError non consommée). Le test avance la frame, contrôle un seul appel réellement lancé avant erreur et vérifie le libellé effectivement rendu « Envoi non confirmé. Réessayez. ». Il vérifie aussi le rejeu avec la même référence et la confirmation finale. Aucun changement du composant envoi. Format Dart réel 2/2 ; widgets Flutter non réexécutés localement, résultat attendu à confirmer par CI.

## Suites

Les quatre groupes traités ici restent à vérifier en Flutter. Les autres groupes (dont conséquences du timeout, fixtures Drift et vues Profile) ne sont pas déclarés corrigés. Conserver le diagnostic et les contrats d'autorité ; aucune modification du serveur, de la logique métier, de la sécurité, de la branche main ou de l'étude UX 2027. Pas de déploiement.
