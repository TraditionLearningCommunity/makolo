# CONV-37/38 — Nom de partage et retour du lecteur

Référence exacte : `25d2bab058539a038ada0f9839b5068ae5ab6546`, qui préserve CONV-41. Sources : [registre initial](REGISTRE-ANOMALIES.md), [second registre](REGISTRE-ANOMALIES-02.md), [contrat Conversations](../../architecture/action-conversations.md), protection des médias et export explicite dans le lecteur existant.

## CONV-37

Le téléchargement privé utilise volontairement des noms techniques uniques pour isoler les copies de visionneuse. Le partage remettait directement ce nom technique au gateway natif, tandis que l'enregistrement Downloads utilisait déjà le nom fonctionnel normalisé. RED reproduit avec une fixture : attendu `Rapport réunion.pdf`, reçu `opaque-private-123.pdf`.

Lors d'un partage explicitement demandé, le lecteur réutilise `makoloDownloadName` pour créer une copie temporaire nommée à partir des octets autorisés, dans un répertoire privé unique. Les deux sorties (partage et téléchargement) utilisent la même règle de nommage. La copie et son dossier sont nettoyés après l'appel, sans supprimer la copie de lecture avant fermeture. Le lecteur garde les vérifications et confirmations d'export déjà prévues ; un refus ne prépare aucun fichier ni appel au gateway. Aucune URL privée, nouvelle permission ou dépendance.

Le plugin Android verrouillé existant copie les fichiers vers son cache de partage en conservant leur nom. Cela a été confirmé par lecture statique de son implémentation, pas par un essai Android réel.

## CONV-38

Le lecteur modal réutilisé proposait le retour automatique de l'AppBar et une croix explicite, pour la même destination. Une seule action Retour est désormais proposée quand le Navigator permet un retour. Le parcours normal du modal revient à son origine. Les gestes système restent inchangés ; la commande visible est désactivée pendant un export, comme la commande de fermeture antérieure. Aucun changement de convention de navigation hors Conversations.

## Qualification

Flutter 3.47.3 / Dart 3.13.3 :
- RED CONV-37 : échec sur le nom technique ; GREEN sur le nom affiché et les octets d'origine, suppression de la copie d'export et maintien de la lecture.
- Trois nouveaux tests : nom et intégrité, refus sans export, retour modal unique (et absence de commandes d'export non autorisées).
- 43/43 tests de non-régression : `conversation_lot7_media_cleanup_test.dart`, `conversation_exchange_stream_test.dart`, `conversation_c5_mature_test.dart`, `device_downloads_test.dart`.
- Analyse ciblée sans anomalie.

État : techniquement corrigées ; recette Samsung restante. Tester un PDF réel dans un Échange avec nom fonctionnel et caractères accentués, partage via le sélecteur Android puis annulation, téléchargement, fermeture et retour au Point exact ; vérifier aussi le refus d'export d'une ressource et les images/audio du lecteur. Le test widget de retour exerce un fichier synthétique dans le modal partagé, pas le rendu PDF natif.

CONV-36 aperçu photo et CONV-39 sélection/synthèse restent distincts. Aucun partage externe réel ni modification serveur, migration, déploiement ou ref distante.
