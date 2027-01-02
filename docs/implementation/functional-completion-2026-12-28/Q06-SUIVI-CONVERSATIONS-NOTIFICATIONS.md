# Q06 — R10/R13 : Conversations et Notifications, continuité locale

Base intégrée 29f18bd, qualificatif Flutter 3.47.3 / Dart 3.13.3. Les contrats owner, serveur et autorité hors connexion restent inchangés. Aucune donnée réelle, aucune migration, aucun fournisseur ni intelligence.

## Résultats et corrections

- Conversation : le test historique offline de la feuille d'échange vérifiait bien le message Drift et l'absence de squelette. L'échec de la campagne générale provenait exclusivement du minuteur de libération Drift (0 ms) non drainé lors de la sortie du test. Démontage et un pump de 1 ms, assertions intactes.
- Notifications : l'écran de boîte de réception ne renouvelait pas explicitement ses flux et son époque à changement de repository/Profile. Un refresh en cours pouvait aussi retarder le changement du filtre ou rendre son résultat d'erreur au nouveau contexte. Flux bornés par repository et filtre, vérification de l'époque après lecture/réseau/pagination et callbacks programmés. Une ancienne liste ne se rend plus dans la nouvelle portée. Une révocation explicite de la projection masque le contenu ; les simples interruptions n'annulent pas la lecture du cache et conservent le comportement silencieux précédent. La réponse de lecture globale n'est pas une confirmation pour un autre profil. Les notifications demeurent des observations de l'owner, non des décisions fabriquées.
- Nouveau test de régression : deux comptes, un ancien refresh bloqué pendant la bascule de filtre puis de compte. La lecture du nouveau cache reste correcte et le nouveau refresh démarre sans le précédent.
- Le test de panne HTTP 500 sans cache ne dépend plus d'un délai arbitraire de 150 ms, insuffisant sous charge ; il attend la décision affichée dans une fenêtre bornée. Il échoue encore si le squelette persiste ou si le bouton de reprise n'apparaît pas. Assertions métier inchangées. Les démontages Drain Drift des tests de présentation sont explicitement effectués.

## Exécutions

Pub get offline réussi, génération déjà qualifiée et réutilisée sans régénérer les deux fichiers ignorés Drift et DTO. Tests ciblés Flutter effectivement exécutés :

- `test/conversation_exchange_stream_test.dart` : **12/12 PASS** (4s).
- `test/notification_inbox_loading_test.dart`, `test/notification_inbox_presentation_test.dart`, `test/notification_repository_test.dart` : **9/9 PASS** (8s).
- Première suite Notifications : 8/9, erreur fixture de temps arbitraire sous charge, sans retrait d'assertion. Rejeu complet des trois fichiers réussi.

Les suites de conversation et de notifications couvrent la lecture locale, les refus, la pagination et les reprises dans les limites des scénarios effectivement joués. Le risque de notification push externe et la recette Android réel ne sont pas certifiés. Les échecs du lot général hors de ces domaines demeurent au registre Q08.
