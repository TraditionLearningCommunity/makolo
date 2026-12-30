# P51 — Qualification de la coalescence Discovery et du partage Resource

Référence exacte : `5ef95cfbd95fab069ed0dd5142520cc40c909f20`, PR #522. Reprise de la tranche P51 sans nouvelle capacité métier. Deux fichiers de tests modifiés, aucun code applicatif, aucun changement de contrat ou dépendance. La décision est de conserver et qualifier les mécanismes existants.

## Résultat initial reproduit

Sur la référence intacte, exécution des deux suites : **4/6 réussis**, deux échecs.
- Discovery : l'ancien scénario déclenchait deux lectures du même owner et de la même génération, attendait le refus de la seconde avant de libérer la première. Or l'implémentation coalesce délibérément ces deux lectures. Le test attendait donc son propre futur (timeout effectif 20 s).
- Resource : l'ancien scénario attendait un partage après une simple progression du fake clock, bien que son repository factice réalise des I/O sur le disque réel. Le résultat était 0 appel du ShareGateway au lieu de 1. Le test ne qualifiait pas le téléchargement réel du owner.

Le résultat initial est conservé, pas présenté comme une régression applicative démontrée.

## Qualification renforcée

Discovery : même source owner réelle, Drift en mémoire, deux Profiles distincts fictifs et transport local. Deux appels de même génération partagent un futur et déclenchent exactement **un seul GET**. Après invalidation explicite, le deuxième GET owner reçoit un 404. La réponse initiale 200 arrive ensuite avec un contenu **non vide**. L'état de retrait owner et le code `not_found` persistent, le contenu A n'est pas ressuscité et la donnée indépendante B reste intacte. Les quatre autres scénarios existants restent inchangés.

Resource : Repository/SyncEngine/Drift/transport réels dans le test, seul l'adaptateur HTTP et les sorties natives sont simulés. Le document sensible est synthétique, l'application reçoit sa représentation owner. L'affichage ne télécharge aucun octet du document. Le clic Partager déclenche exactement un GET de téléchargement authentifié vers le lien canonique owner, partage les octets attendus dans un fichier PDF temporaire du Profile, puis détruit les octets et le répertoire de staging. Aucune copie persistante n'est déposée dans Documents. Un deuxième clic après réactivation du bouton provoque un refus HTTP 403 : aucun partage d'octets d'erreur ni fichier partiel. Un 403 du détail owner retire ensuite la projection ; une demande d'export supplémentaire est rejetée **avant toute nouvelle requête de téléchargement**. Il ne s'agit pas d'une qualification du partage Android réel.

L'horloge widget et les I/O réelles sont pilotées explicitement avec une attente bornée ; le test ne déclare pas un succès avant le nettoyage. Aucun contrôle de sécurité ni assertion fonctionnelle utile n'a été supprimé.

## Résultats finaux

- Flutter 3.47.3 / Dart 3.13.3, moteur 06a2e2a110, dépôt isolé, lockfile inchangé.
- `bash tool/dart_format.sh write` puis `check` : 686 fichiers (check 0 changé).
- Analyse ciblée : 2 fichiers, aucune anomalie.
- Rejeu séquentiel final : **6/6 réussis**, 5 Discovery + 1 Resource, aucun test ignoré signalé, 5 s dans le reporter.
- `git diff --check` réussi.
- [Journal initial et final](executions.txt).

```sh
cd mobile
export CI=true BOT=true FLUTTER_SUPPRESS_ANALYTICS=true
flutter pub get
dart run build_runner build --delete-conflicting-outputs
bash tool/dart_format.sh write
bash tool/dart_format.sh check
flutter analyze --no-pub test/discovery_stage08_local_first_test.dart test/resource_sharing_checkpoint3_test.dart
flutter test --no-pub --timeout 30s --concurrency=1 --reporter expanded test/discovery_stage08_local_first_test.dart test/resource_sharing_checkpoint3_test.dart
```

Manifest des tests qualifiés :

- `mobile/test/discovery_stage08_local_first_test.dart` : `8031436cdf433d40db86687ce0b4ccd392bedb8d`
- `mobile/test/resource_sharing_checkpoint3_test.dart` : `14016aebc50c5d73a4c6af0ab18e4f1e0deb4e6a`

## Limites

Qualification locale ciblée, pas une suite globale CI, ni qualification physique Samsung ni vérification du partage hors du processus Flutter. Les autres états de sécurité, déploiements, données réelles et domaines sont inchangés. Le document fictif et tout stockage temporaire appartiennent uniquement à la fixture. Aucun changement runtime n'est justifié par les deux échecs initiaux.
