# Q08 — Qualification ciblée Flutter de Découvrir

Base e773268 (palier 07). Périmètre : trois suites historiques en échec (`discovery_compact_spatial_test`, `discovery_map_place_search_test`, `discovery_mature_screen_test`) et régression N2. Aucun changement Django, aucune migration, aucune IA/pertinence avancée, aucun fournisseur réel.

## Défauts établis et corrections runtime

- Le bouton explicite « Me localiser » pouvait rester visible alors que le contrôleur cartographique n'était pas encore disponible : la fonction retournait avant de consulter le statut du GPS, sans explication. Elle réalise la lecture demandée par l'utilisateur et restitue le refus/le GPS indisponible réel ; si une position existe mais que la carte ne peut pas afficher, elle distingue ce défaut. La reprise du rendu vérifie encore la portée et la disponibilité du contrôleur. Aucun GPS inventé, aucune permission demandée implicitement à l'ouverture.
- N2 présentait les heures de variantes comme ISO presque brut. Humanisation calendaire des dates publiées et conservation de l'heure murale, des secondes significatives et de l'offset explicite ; aucune conversion en timezone du téléphone, aucune estimation des dates absentes. Le label est contrôlé dans les variantes et la comparaison existante.
- Une option transport avec « Trajet » déjà fourni mais détail départ/arrivée incomplet pouvait perdre cette information dans les quatre premiers faits. Le trajet propriétaire prend désormais sa place dans cette situation, sans réduire inutilement les autres faits quand les deux lieux sont déjà établis. Les autres informations restent accessibles.

## Fixtures et assertions réconciliées

L'examen du contrat `docs/implementation/discover-2028-execution-checkpoints.md` distingue les modifications historiques réellement prévues des défauts. Média N1 en tête, quatre premiers faits puis divulgation, pas de titre technique redondant, commandes Save/Share uniquement si autorisées, icônes propres à la famille. Les tests conservent l'ordre et les actions métier sous la composition actuelle : vérification de la divulgation de tous les lieux et faits, limitation établie et inconnue non présentée comme un fait, aucun Save sans capability, deux destinations natives distinctes (geste propriétaire et lecture N3), variation d'icône Event, mêmes gestes d'expansion, aucune ouverture N2 implicite. Les états de recherche vide, absence de réseau et indisponibilité serveur continuent d'être distingués; libellés actuels et actions de reprise sont contrôlés.

- Le test du champ spatial stockait un snapshot sans surface/acteur `discover_me` ni locale fr initialisée. Il est aligné sur le contrat de lecture actuellement exigé, avec contrôles inchangés du viewer étranger, des lieux au-delà de N1, du détail réutilisable et de l'absence de faux cache carte ou détail compact. Aucune règle de sécurité supprimée.
- Deux tests utilisaient `pageBack()` sur des feuilles modales Material : geste de dismissal via barrière et vérification de fermeture réelle. Les assertions des résultats, choix annulé et sauvegarde restent.
- Sharing Carte : fixture plateforme Clipboard locale, URL réellement copiée vérifiée, une seule création de lien au véritable endpoint Sharing, QR réutilisant ce résultat, attente de la disparition normale du Snackbar avant le deuxième geste, animation du dialogue bornée par pompage explicite (spinner pendant confirmation). Pas d'envoi externe.

## Exécutions

- Premier passage de remédiation : 58/62, quatre écarts restants diagnostiqués (locale du test spatial, présence légitime de la même date dans variante et comparaison, Snackbar de copie recouvrant le bouton jusqu'à expiration).
- Deuxième passage : **69/69** réussis, dont les trois suites initiales 62/62 (4/4 compact, 2/2 place, 56/56 mature) et 7/7 N2. Les 18 échecs de départ sont couverts. Dernière passe ciblée des gestes runtime après affinement des secondes et du trajet ; traces séparées.
- Flutter 3.47.3 / Dart 3.13.3, pub get offline et génération antérieure réutilisée, formatage canonique et analyse Dart ciblée. Les preuves sont des tests widget/Drift et transport API simulé. Aucun navigateur réel, carte native MapLibre/GPS/Android physique, presse-papiers réel, fournisseur de tuiles ou partage externe n'est certifié par ces tests.
