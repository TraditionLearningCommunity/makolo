# Q06/R10 — Reprise locale-first d'une lecture de notification

Base f28a5e7. Contrat : mobile-sync-continuity-kernel, §23 (notification individuelle = mutation de classe B, state-setting) ; propriétaire Notifications / endpoint existant `POST /api/v1/notifications/{id}/read/`.

## Besoin et cause

Lorsqu'un utilisateur ouvrait une notification déjà acquise sans réseau, l'application pouvait le conduire à sa démarche mais perdre silencieusement l'intention de marquer la notification comme lue. Le POST direct échouait et aucune reprise durable n'existait. Le statut lu ne doit pas être inventé sur l'appareil.

## Implémentation

- `NotificationReadDelivery` enregistre dans l'Outbox **partagé** une intention de lecture par identité UUID d'une notification connue non lue dans la collection propriétaire du Profile actif. Aucune URL, message ou donnée privée inutile n'est sérialisée dans l'opération. L'identité de l'intention est stable ; double ouverture ne duplique pas l'action. Une décision terminale ne devient pas automatiquement une nouvelle intention.
- L'entrée utilisateur de l'inbox attend seulement la persistance locale de cette intention avant la navigation, jamais le retour réseau. Si la persistance échoue, la destination reste praticable sans faux état lu. Les réponses de l'ancien contexte ne pilotent pas la navigation du nouveau.
- Handler Notifications enregistré dans le même `OutboxProcessor` que les autres propriétaires, avec `ReplayPolicy.safe` (state-setting idempotent). La reprise avant/après reconnexion est confiée au lifecycle existant ; aucune nouvelle infrastructure de fond et aucune délégation offline. Le Profile, le propriétaire, le type, la politique et l'ID sont vérifiés avant la mutation. Le transport `postForProfile` réemploie la garde existante du client HTTP pour empêcher qu'un changement de session ne fasse partir la mutation dans le compte suivant. Le serveur contrôle toujours l'appartenance de la notification au destinataire.
- Le reçu normal du propriétaire doit correspondre à l'ID et annoncer `is_read=true`, avec `read_at` valide. La projection de lecture met alors à jour la notification exacte et les collections locales concernées dans une transaction, à la date du propriétaire. Aucun résultat lu n'est présenté avant reçu valide ; aucun autre enregistrement n'est marqué. Une réponse temporairement indisponible garde l'intention sous la politique SAFE ; une erreur définitive 404/403 est traitée selon le registre de conflit existant.
- **« Tout marquer comme lu » reste une action directe en ligne**, également liée au Profile. Ne pas la mettre en file : un futur replay pourrait englober des notifications qui n'existaient pas lors du geste. Le périmètre n'introduit aucune nouvelle politique de lecture globale ni de mécanisme push.

## Qualification

Flutter 3.47.3 / Dart 3.13.3, dépendances offline, générés Drift/DTO réutilisés. Suite ciblée séquentielle **16/16 PASS** (10 s) : six tests de reprise/owner dont un widget de l'entrée réelle (intention durable avant navigation, cache non lu, autre notification intacte), reconstruction du repository et processor à partir de l'Outbox durable, requête temporairement échouée puis réexécution, changement Profile et retour à l'original, 404 terminal, faux reçu d'ID rejeté, garde Profile au transport ; cinq tests repository préexistants, quatre tests inbox et un guard architectural. Les tests owner existants de lecture utilisent désormais le format de reçu réellement renvoyé par le serializer. Aucun test de processus OS tué ou de matériel n'est revendiqué.

Django, `notifications.test_inbox_flow` **5/5 PASS** en 3,526 s avec une copie SQLite synthétique d'une base de qualification antérieure, sans données réelles ni modification du code métier. Le nouveau test établit que deux POST séquentiels du même propriétaire rendent la même date de lecture, que le compteur n'est réduit qu'une fois, et qu'une notification d'un autre destinataire reçoit 404 sans mutation. La concurrence physique multi-device n'est pas démontrée ; la mutation reste monotone vers l'état lu.

Pas de migration, nouveau fournisseur, intelligence, paiement ni déploiement. Les envois push réels, le comportement des temporisations de reconnexion sur Android physique, la suite intégrale et le coût de conservation long terme des opérations restent à qualifier ; cette réalisation n'est pas une certification du produit entier.
