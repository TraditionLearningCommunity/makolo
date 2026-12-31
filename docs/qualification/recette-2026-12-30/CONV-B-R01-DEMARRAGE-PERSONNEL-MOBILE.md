# CONV-B / CONV-R01 — démarrage personnel mobile et continuité Web

Base exacte : `fcf7b2af2f3911815c5b46210073c7c258a6c0f7` (#522). Tranche indépendante de CONV-56. Sources : [registre 1](REGISTRE-ANOMALIES.md#L542), [registre 2](REGISTRE-ANOMALIES-02.md#L117), [audit des deux recettes](CONVERSATIONS-RECETTES-01-02-REVISION.md), [contrat propriétaire Action Conversations, §10](../../architecture/action-conversations.md#10-direct-profileprofile).

## Constat, cause et correction

Le raccordement Web intégré par la tranche précédente fonctionne avec le propriétaire ContactRequest, mais la liste Flutter n’offrait que les invitations, recherches de Conversations existantes et actualisation. Aucun endpoint API de démarrage personnel après sélection et aucun accès mobile aux décisions de contact. Le refus d'un contexte direct implicite dans ensureContext est correct et reste intact.

- Extraction du parcours Web existant dans `conversations/contact_start.py` : sélection exacte du Profile découvrable, préparation sans mutation, intention et texte obligatoires pour une demande, ouverture/réutilisation par le propriétaire canonique, réponse explicite par le destinataire. Une référence réutilisée ne peut pas représenter un autre texte ou une autre intention.
- API private/no-store, actor exact (transport + propriétaire), contexte personnel explicite. L’ouverture est distincte du reçu d’une ContactRequest, aucun fil n'est créé pour une demande en attente. Une acceptation déclenche l’ouverture seulement après autorisation canonique ; refus, blocage, changement de contexte et compte non concerné n’inventent aucun droit.
- La même liste Conversations propose une action Nouvelle conversation uniquement en contexte Profile. La composition dédiée permet recherche par nom/identifiant et sélection réelle, affiche les seules intentions proposées par l’owner et ouvre le fil réel lorsque confirmé. Pas de nouveau moteur de Conversation, pas de nouvelle route globale ni de duplication Profile/Space. Le parcours Space existant reste identique.
- La même inbox affiche les demandes de contact reçues et envoyées en attente, séparées des invitations et demandes d’entrée dans une Conversation. Seul le destinataire peut décider. Un vieux snapshot sans ces sections ne certifie plus artificiellement une collection vide. La projection est bornée et signale l'incomplétude.
- Après incertitude du reçu de demande, le brouillon reste disponible dans la page et le rejeu explicite conserve la référence et le contenu. Aucun envoi automatique hors connexion. Après confirmation, l'actualisation de l'owner reste séparée de cette mutation.

## Preuves

Les tests synthétiques Django vérifient l’interface Web existante avec la même orchestration ainsi que préparation/fil direct réutilisé ; demande, rejeu, reçu, visibilité entrant/sortant, acceptation/refus et contrôle du Profile et du contexte. Aucun compte réel utilisé. Dernière exécution sur le candidat complet : 11/11 SQLite, zéro saut/échec, migrations normales, system check sans problème, makemigrations --check --dry-run : No changes detected. Commande : `python manage.py test conversations.test_contact_start_api conversations.test_start_web --noinput -v 1`.

Flutter 3.47.3 / Dart 3.13.3, Drift en mémoire et HTTP simulé :
```sh
flutter test --no-pub --concurrency=1 --timeout=3m test/conversation_contact_start_test.dart test/conversation_mature_repository_test.dart test/conversation_person_context_test.dart
flutter analyze --no-pub lib/features/continuity/conversation_start_screen.dart lib/features/continuity/conversation_screens.dart lib/features/continuity/conversation_repository.dart test/conversation_contact_start_test.dart
```
37/37 réussis sur les trois suites ; 6/6 nouveaux tests rejoués après ajout de l'assertion de consultation des demandes envoyées. Analyse finale sans issue. Les six nouveaux cas qualifient le rejet de réponse d'un autre Profile et le changement de compte avant mutation, l'entrée personnelle (pas d'accès direct en Space), le fil réellement confirmé, le rejeu avec même référence après défaut de transport et vérification des demandes envoyées, l'état de recherche indisponible (pas de faux vide), et les deux décisions dans l'inbox du destinataire.

## Limites et recette suivante

CONV-B/CONV-R01 : raccordement Web et Flutter corrigé techniquement ; parcours physique non validé. Tester deux vrais comptes de recette uniquement : rechercher une personne découvrable, ouvrir par autorisation directe, envoyer une demande avec consentement nécessaire puis vérifier la demande reçue/envoyée et accepter ou refuser. Tester deux profils, contexte Space, interruption réseau avec même demande, ancienne demande déjà traitée, clavier, navigation et retour. Aucune recette Samsung, aucun déploiement, aucun PostgreSQL ni test navigateur effectif dans cette tranche.

La référence est conservée dans la page en vie ; reprise de brouillon après arrêt forcé et historique complet des demandes non pendantes ne sont pas qualifiés. La consultation des demandes en attente reprend la collection bornée existante (indication explicite partielle, continuation exhaustive encore à traiter). CONV-41 Échanges, CONV-R05 destination Point et autres anomalies demeurent séparées.
