# Q08 — Web : temps réel optionnel et accessibilité du panneau de discussions

Base f28a5e70582848795b96ca80d8daa4556995f5ac. Défaut transversal confirmé sur CI E2E job 161955539326, SHA 9b77914, sans réexécuter la campagne complète.

## Qualification de la cause

Les logs du job ont été lus : 147 scénarios en échec, 24 réussis. 125 des 147 blocs d'échec comportent le diagnostic de fixture HTTP 503 sur POST /api/v1/conversations/realtime-ticket/. Sur cette population, 72 blocs ne présentent pas d'autre ligne de diagnostic Error/Timeout explicite, 53 présentent également un autre échec. Les 22 autres blocs d'échec ne contiennent pas ce diagnostic 503. Ces décomptes sont une classification des traces, non une prévision du résultat après correction ; les 147 scénarios ne sont pas déclarés corrigés.

Le contrat Conversations du 12 novembre 2026 définit un transport Channels/Redis opt-in désactivé par défaut. Django retourne correctement une réponse 503, reason=disabled, Retry-After=300, si une acquisition de ticket est demandée malgré l'absence de transport. Le shell Web appelait cette acquisition au montage de chaque page authentifiée, puis lors de la reprise de fenêtre et des ouvertures de discussions, indépendamment de la configuration serveur. Cela générait une erreur inutile même quand la partie métier REST continuait de fonctionner. La correction n'est pas un filtre sur 503.

Le même log axe identifie aria-prohibited-attr, attribut aria-label appliqué à une div générique mk-messaging-windows.

## Correction

- Le tag de template Conversations projette la configuration booléenne existante CONVERSATIONS_REALTIME_ENABLED dans le host (data-realtime-enabled). Cette information dit seulement si le transport optionnel est configuré pour le déploiement ; elle ne certifie ni disponibilité du fournisseur ni autorisation d'un acteur.
- Realtime.connect/retry ne demandent aucun ticket lorsque la configuration est désactivée. Le rattrapage REST toutes les 20 secondes, les acquisitions de liste et de détails, les signaux de reprise et les actions propriétaires continuent. Lorsque la configuration est activée, les 503 d'indisponibilité et 429 gardent leur sens et leur mécanisme de temporisation. Aucun changement de l'API, de l'authentification, des droits, du cache ou des mutations.
- Le conteneur de fenêtres reçoit role=group avec son libellé « Discussions ouvertes » ; c'est un regroupement de contrôles et fenêtres, pas un nouveau landmark de navigation. Le comportement de focus et les contrôles de chaque fenêtre restent inchangés.
- Un test E2E supplémentaire vérifie l'absence totale de demandes de ticket avec transport désactivé, REST 200 réel, panneau, reprise et swap HTMX, groupe nommé et gate axe. Aucun affaiblissement de la fixture globale de capture d'erreurs.

## Validation effective

- 8/8 tests Django ciblés exécutés sur base SQLite de test isolée (zéro utilisateur avant préparation). Contrôle de projection disabled/enabled et groupe, bouton existant unique, refus direct 503/300/no-store sans ticket, autre Profile refusé, non-authentifié refusé ; contrôles existants de ticket unavailable/Redis, hash, expiration et usage unique. Le premier lancement des deux tests de rendu échouait faute de manifeste statique local ; collectstatic (252 fichiers, 1202 post-traités) puis suite complète ciblée réussie, aucune assertion retirée.
- Chromium headless local, véritable Django sur copie de fixture synthétique (25 comptes, tous domaines d'e-mail synthétiques ou absents). Une Conversation, un Point et les participations ont été créés par les services propriétaires. Deux scénarios finaux exécutés, aucun fournisseur externe :
  - [Transport désactivé](preuves/palier-05/web-realtime-disabled.json) : ouverture réelle du panneau et du Point, lecture REST 200 d'un message synthétique confirmé, HTMX et reprise, **0 demande de ticket**, 0 pageerror, 0 violation CSP, 0 5xx inattendu ; appel direct distinct de test retourne 503 reason=disabled, Retry-After 300, Cache-Control private/no-store.
  - [Transport activé mais Redis indisponible sur port local fermé](preuves/palier-05/web-realtime-unavailable.json) : une demande de ticket réellement refusée par 503, sans répétition immédiate après ouverture et reprise, lecture REST et contenu maintenus, 0 pageerror, 0 violation CSP, 0 autre 5xx. Aucun serveur Redis réel ni livraison WebSocket validée.
- Axe-core 4.12.1, archive récupérée du registre npm et SHA512 identique à package-lock.json. Exécution réelle sur le host ouvert puis page Conversations entière : **0 violation serious/critical** dans ces deux contrôles. Ni axe global des autres pages ni certification WCAG intégrale revendiquée.
- Pendant la constitution des preuves, une première écriture via l'interface a été rendue confirmée et conservée. Une deuxième écriture synthétique confirmée par HTTP a été persistée (séquences 1 et 2, contrôle SQLite local), mais la deuxième bulle n'était pas rendue sous 5 s. Réserve distincte de rattrapage/affichage ; aucune conclusion de correction, pas de nouvelles écritures répétitives. Les deux scénarios finaux sont des lectures, pas des nouvelles mutations.
- Node --check des scripts JS et E2E ajoutés, diff check propres. Le nouveau test E2E Node est conservé pour la CI ; les témoins ci-dessus ont été exécutés par Playwright Python et axe-core exact, pas par la suite Node complète. Aucun déploiement, aucune fusion, aucune donnée réelle.

## Suite à isoler

Les autres anomalies relevées dans les blocs CI (selectors stricts, liens et libellés obsolètes, éléments absents, timeouts, gate axe d'autres surfaces, rattrapage de message) restent à requalifier sans ignorer la fixture et sans attribuer leurs causes à l'absence de Redis. Le coût du prochain passage CI doit rester proportionné. Le présent correctif supprime la cause transversale configurée disabled, pas les erreurs réelles de provider configuré/indisponible.
