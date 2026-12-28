# Q08 — Autorisations et retrait d'appareil Push Flutter

Base intégrée locale 29f18bd918bafe2636c290446d151527fdcb4f0c ; correctif différentiel isolé. Références : AGENTS.md, mobile-a1-installed-core (§6), c6-owner-domain-integrations-push-payments (§4 et critères de sortie). Aucune intégration intelligente ni fournisseur externe.

## Trois échecs reproduits, deux régressions de sécurité identifiées

Les trois échecs Flutter batch 1 (test ciblé --name, sortie 1, 0 réussite/3 échecs) ont une cause précise :

- PermissionExplainer : le produit affiche « Autorisation refusée. Vérifiez les réglages si vous souhaitez l’activer. » au lieu de l'ancien libellé. Le test vérifie le refus et sa solution ainsi que l'absence d'appel de continuation avant le geste explicite ; pas de prompt OS ajouté.
- Retrait d'appareil : l'UI impose une confirmation explicite depuis le contrat existant. Le test devait ouvrir cette confirmation, puis choisir Retirer. Il vérifie aussi qu'Annuler n'émet aucune mutation, que le serveur reçoit réellement DELETE sans corps vers l'identifiant de l'appareil, qu'aucune donnée de token n'est affichée, que le retrait actualise l'inventaire et Z16, et que le nouvel état vide est fidèle. Le helper MockRequest expose le champ method facultatif et rétrocompatible.
- Projection ancienne : la commande de retrait est un TextButton en lecture seule, pas un OutlinedButton. Le test vérifie le bouton réellement présent et désactivé, aucun dialogue ni DELETE.

## Anomalie réelle et correction

L'ancien _confirmRevoke capturait l'identifiant de l'appareil, puis attendait la confirmation. Si le compte changeait pendant le dialogue, _revoke utilisait le nouveau widget.runtime ou le client lisait la nouvelle session dans le TokenStore partagé avant la mutation. La vieille intention pouvait ainsi produire une requête DELETE sous le nouveau contexte, malgré le contrôle serveur qui devrait refuser l'identifiant d'un autre propriétaire.

Deux tests nouvellement écrits ont été exécutés contre les deux fichiers runtime restaurés à la base : **2/2 échecs, chacun reçoit effectivement un MockRequest DELETE** après changement de compte, avec reconstruction du runtime ou simplement changement des credentials actifs avant reconstruction. Ce sont des observations de transport simulé, pas une révocation réelle.

Le correctif retient le runtime, sa génération et le profileId à l'ouverture du dialogue; après confirmation, refuse une génération/runtime différent et vérifie encore mutationsEnabled. Le paramètre facultatif expectedProfileId de MakoloApiClient.delete vérifie le profil de la session effectivement lue avant envoi; seul le retrait push utilise le paramètre, les autres appels restent inchangés. La logique de renouvellement de session existante refuse déjà le changement de profil pendant récupération de 401. Aucun changement des endpoints/des permissions owner ou autorisation basée sur une projection locale. Pas de succès si la mutation n'est pas confirmée.

Un contrôle owner HTTP 403 vérifie l'absence de succès, liste conservée, aucune notification de changement et message d'impossibilité de confirmer.

## Épreuves et portée

- Flutter 3.47.3 / Dart 3.13.3, packages du cache local, tests MockClient ; concurrency=1, aucun réseau réel nécessaire.
- 43/43 méthodes sur les suites behavior_primitives_test.dart (16), c6_push_device_controls_test.dart (5, dont les deux régressions) et api_client_test.dart (22) : sortie 0.
- Reprise de la suite push finale avec contrôle owner 403 : 6/6 méthodes, sortie 0. Total **44 méthodes distinctes** qualifiées, dont les trois échecs ciblés résolus, les deux nouvelles protections contre changement de compte et le contrôle 403. Les cinq méthodes réexécutées ne sont pas additionnées au décompte.
- Flutter analyze ciblé sur les cinq fichiers : No issues found, 20 s.
- Formatter canonique tool/dart_format.sh write puis check : 670 fichiers, zéro changement requis au check. Patch contrôlé git diff --check et git apply --check sur l'état d'intégration local.
- Limite : ni livraison FCM réelle, ni prompt système/application Android, ni iOS, ni serveur réel exécuté dans ce lot. Le chemin d'activation _enableHere/PushEndpointRegistrar.reactivateCurrent implique permission OS et fournisseur et nécessite une qualification spécifique des changements de compte; il n'est pas modifié ici. Aucun commit partagé, push, déploiement, main ou données réelles modifiés.
