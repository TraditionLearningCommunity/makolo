# CONV-41 — Accès direct aux Échanges sur mobile

- Référence exacte : `3b97b11903d268158543d9c1e28bee90af9ca70e`, candidat de convergence détaché.
- Sources : les deux registres de recette du 30 décembre, [PP25-27](PP25-27-CONVERSATIONS-NOTIFICATIONS-RECHERCHE.md), [contrat Conversations](../../architecture/action-conversations.md), propriétaire `conversations/history.py` (sections et continuation signée).
- État : corrigée techniquement et qualifiée en tests Flutter ciblés ; recette physique en attente. Ne clôt pas les autres observations Conversations.

## Écart constaté et reproduction

Le propriétaire dispose déjà de la section `exchanges`. Le raccordement Flutter la ramenait silencieusement à l'historique mixte : le test RED sur le candidat de référence, demandant l'annuaire directement, échouait car la requête propriétaire de cette section n'était jamais émise. L'accès normal depuis la fiche Conversation ne proposait pas cette destination directe.

## Correction

- Une action compacte ouvre la section « Échanges » de la profondeur Conversations existante depuis la fiche autorisée, et l'annuaire ouvre le Point exact dans le composant `ConversationExchangeSheet` existant. Pas de nouvelle route métier ni de moteur distinct.
- Le client transmet la section, le contexte de lecture exact et la suite signée du propriétaire ; la recherche poursuit cette section sans réutiliser un curseur d'une autre collection.
- La première page non filtrée, strictement limitée aux métadonnées d'Échanges, reste disponible localement et séparée de l'historique. Une collection non acquise n'est pas annoncée vide ; une collection connue reste lisible sans message réseau technique. Les pages suivantes requièrent l'accès propriétaire.
- En cas de révocation explicite la lecture et les caches concernés sont retirés. Un envoi n'est pas autorisé par la seule lecture : capacité et Space représenté restent ceux du propriétaire et du contexte actif. Un contexte incompatible reste en lecture seule ; aucun repli silencieux vers un envoi personnel.
- Aucun changement serveur, migration, nouvelle permission ou publication réelle.

## Qualification effective

Flutter 3.47.3 / Dart 3.13.3 avec dépendances verrouillées, codegen existant et tests synthétiques :
- Suite C5 : 25 tests, dont sept nouveaux (section exacte, cache isolé/denial, ouverture directe avec Space correspondant ou lecture seule, offline silencieux, révocation, action compacte 360×800/texte 1.6, recherche et continuation).
- Suites stream, repository mature, contact/start et détail incluses dans l'exécution combinée avec C5 : sortie réussie.
- Analyse ciblée des quatre fichiers Dart et du fichier de tests : aucune anomalie.
- Pas de test PostgreSQL supplémentaire : propriétaire serveur inchangé. Pas de test sur Samsung ni d'action sur données réelles.

## Recette restant à effectuer

Depuis un Profile puis un Space autorisé, ouvrir une Conversation comportant plusieurs Échanges et Points ; entrer directement par l'action, ouvrir le bon Échange, rechercher et poursuivre une page ancienne, revenir sans perdre la position. Vérifier la lecture locale sans réseau et la restriction lors d'un changement de contexte ou d'une révocation. Vérifier l'ergonomie avec un écran étroit et le clavier réel. Les accès depuis Now vers un Point exact (CONV-R05) et les autres observations Conversations restent des tranches distinctes.

Aucun déploiement ni fusion ; le candidat est à réconcilier avec les autres travaux avant qualification de convergence.
