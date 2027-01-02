# CONV-34/35 — Recherche dans les Échanges

Base exacte `2bbd81e53c529fe7918f6185b93dd6187d224865`. Références : [registre initial](REGISTRE-ANOMALIES.md), [second registre](REGISTRE-ANOMALIES-02.md), [contrat Conversations](../../architecture/action-conversations.md), propriétaire `conversations/entry_api.py` (recherche paginée et localisation), `ConversationRepository` et store local existants.

## Constat et correction

RED vérifié : rechercher « pour » affichait le message trouvé une deuxième fois dans une liste de 180 pixels, au-dessus de la discussion originale et de messages sans rapport. Le test widget trouvait deux occurrences du résultat. La synchronisation réussie affichait également « Résultats actualisés », sans valeur métier.

La recherche en cours dispose désormais d'une véritable zone de résultats dans la même Discussion, sans le fil ni le composeur en concurrence. Les résultats portent le texte et l'auteur projeté, et l'accès ouvre le message exact via la localisation propriétaire déjà disponible. Effacer la recherche revient au fil et restaure la position connue (limitée à la hauteur actuelle) ; le composeur et ses brouillons restent conservés. Aucun nouveau moteur ni endpoint. La pagination existante reste accessible. Le succès de l'actualisation ne produit aucun message technique ; une recherche limitée aux données disponibles est annoncée comme telle, et un vrai vide n'est affiché qu'après épuisement de la recherche propriétaire.

## Qualification et limites

Test widget RED/GREEN : résultat unique, exclusion du message indépendant pendant la recherche, absence de la bannière technique, retour au fil après effacement puis sélection du résultat et requête exacte de localisation du message. Fixture synthétique et API simulée. Les tests de recherche locale, pagination, scope propriétaire et contexte précis restent dans la suite existante.

Qualification ciblée finale : **43/43 Flutter** (`conversation_exchange_stream_test.dart`, `conversation_lot7_media_cleanup_test.dart`, `conversation_c5_mature_test.dart`), Flutter 3.47.3 / Dart 3.13.3 ; analyse des deux fichiers Dart sans anomalie.

Restent à vérifier sur Samsung : recherche d'une légende réelle, pagination et contexte ancien, position après retour avec clavier, usage en connexion limitée. Pas de recette physique, pas de changement serveur ou nouvelle capacité de recherche sémantique. Le propriétaire actuel cherche dans le texte des entrées ; le chantier d'indexation des documents/médias n'est pas étendu. CONV-31/32 (mentions), CONV-33 (clavier), CONV-R05 (Now→Point) et autres observations distinctes restent ouvertes.

Aucun envoi réel, déploiement, migration ou modification de référence distante.
