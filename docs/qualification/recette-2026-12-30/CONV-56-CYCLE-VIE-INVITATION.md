# CONV-56 — cycle de vie de l'invitation mobile

Base exacte : `fcf7b2af2f3911815c5b46210073c7c258a6c0f7`, branche #522. Les registres originaux restent intacts.
Références : [registre 1](REGISTRE-ANOMALIES.md#L582), [registre 2](REGISTRE-ANOMALIES-02.md), [audit des deux recettes](CONVERSATIONS-RECETTES-01-02-REVISION.md). Alias à vérifier lors de la prochaine recette : REV-042.01–02.

## Reproduction effective avant correction

Flutter 3.47.3/Dart 3.13.3, Drift en mémoire, détail Conversation avec invitation autorisée par sa projection, dépôt synthétique dont l'envoi attend un Completer. Depuis le bouton Inviter, saisir un identifiant, envoyer et fermer la feuille avant la réponse du propriétaire. Sur le code inchangé, le test échoue pendant l'animation de fermeture : `A TextEditingController was used after being disposed`, suivi de l'assertion Flutter framework.dart ligne 6281 `_dependents.isEmpty` et d'erreurs secondaires de rendu. Le même numéro de ligne et la même assertion que la recette Samsung sont reproduits, sans prétendre reproduire le téléphone ou l'intégralité de la pile historique.

Cause démontrée pour ce cas : le Future de showModalBottomSheet se termine avant que le sous-arbre en animation n'ait fini d'utiliser son contrôleur ; le travail asynchrone d'envoi peut encore modifier le ValueNotifier détruit.

## Correction et invariants

- La feuille possède désormais son état et son contrôleur : destruction au véritable dispose du widget. Les réponses de recherche obsolètes ou d'une feuille quittée sont ignorées ; changer/sélectionner le texte invalide les anciennes suggestions.
- Le détail conserve le verrou d'un envoi déjà lancé même si la feuille se ferme ; pas de second envoi automatique, pas de nouvelle ouverture tant que la réponse de cette opération n'est pas connue. Une réponse ancienne ne ferme pas une autre route.
- L'envoi continue de passer par ConversationRepository.inviteIdentifier et le propriétaire Conversations ; aucune nouvelle autorité, admission, API, permission ou donnée métier. Le résultat confirmé distingue invitation en attente et participation active. En cas d'ACK incertain, l'utilisateur vérifie d'abord ses invitations.
- La correction est commune au détail Conversation Profile/Space ; les choix collectifs restent soumis aux capacités projetées. Pas de modification de routage ni du modèle métier.

## Qualification

Commande exécutée (SDK ci-dessus, dépendances offline, génération canonique Drift, aucune DB réelle) :
```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/conversation_details_screen_test.dart test/conversation_mature_repository_test.dart test/conversation_person_context_test.dart
flutter analyze --no-pub lib/features/continuity/conversation_details_screen.dart test/conversation_details_screen_test.dart
```
39/39 tests réussis, dont quatre nouveaux cas ciblés : fermeture avant ACK et verrou, ACK actif et fermeture normale, ACK incertain pendant fermeture sans rejeu, suggestions tardives après fermeture/réouverture. Analyse : aucune issue. Format Dart exécuté, diff whitespace vérifié.

## État restant

CONV-56 : reproduite puis corrigée techniquement sur ce candidat ; recette Samsung indispensable pour validation opérationnelle : inviter un destinataire autorisé, revenir arrière pendant la demande, attendre et consulter la liste, vérifier côté destinataire qu'une seule invitation existe, puis refaire après ACK ordinaire. Tester les contextes Profile/Space, changement de compte et clavier. Aucune recette physique effectuée. La preuve du propriétaire réelle reste celle de la qualification serveur précédente ; le dépôt des nouveaux widget tests est synthétique.

CONV-57–59 restent ouverts pour ergonomie et clavier sur téléphone ; aucun résultat de cette tranche ne les certifie. CONV-B/CONV-R01 mobile (nouvelle conversation personnelle et contact/consentement), CONV-41 Échanges et CONV-R05 destination Point restent à corriger/qualifier dans leurs tranches séparées.
