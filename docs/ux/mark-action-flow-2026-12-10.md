# Mark — évolution UX validée le 10 décembre 2026

Ce complément actualise la présentation des contrats Mark des 6 et 8 octobre 2026, sans modifier les frontières métier. Mark est l'entrée universelle d'expression, de création, de contribution et d'action. RETRIEVE, EXPLORE, CONTINUE, CREATE, UPDATE, ACT et CONTRIBUTE restent supportés selon les capacités propriétaires. Me et Space partagent la même identité et les mêmes composants ; l'acteur et ses permissions restent explicites.

## Phases
1. UX : conserver le composeur et l'asset officiel. Deux pages : Mark et Brouillons. Les autres vues sont des états ou composants : composition multimédia, reprise, envoi, réception, fil, clarification, confirmation, conséquence, erreur.
2. Brouillons : icône document/crayon dans le composeur et accès Brouillons dans le header. Liste simple, reprise complète, suppression, plusieurs brouillons, isolation profil et acteur, pièces durables locales, aucune requête serveur pour enregistrer. Ne pas confondre avec les enregistrements Discovery ou les ressources Sharing. Ne pas introduire de modèle métier MarkDraft.
3. Chaîne serveur : réutiliser intake, reçus et idempotence ; raccorder préparation et orchestration déterministes. Réception ne signifie ni compréhension ni action exécutée.
4. Fil : expression à droite, réponse structurée à gauche, composition variable de composants autorisés, choix et continuité. Pas de sidebar de chats ni historique permanent générique. La durée de rétention du fil soumis reste à décider séparément.
5. Actions : destinations et mutations propriétaires réelles (Maintenant, Découvrir, En cours, Moi, Métier, Nous). Aucun succès inventé, aucune permission implicite.
6. Recette : Web desktop/mobile et Flutter Android, hors connexion, redémarrage, brouillons multiples, isolation acteur, pièces jointes, retries, réponses serveur variables, plusieurs tours, retour depuis owner.
7. Seulement après recette : interprétation avancée, pertinence Molongo, connaissance Mayele, LLM éventuel. Mark ne crée aucun ranking parallèle.

## Acceptation phase 2
B01 texte ; B02 deux images et un PDF ; B03 fermeture/réouverture ; B04 plusieurs brouillons ; B05 reprise et modification sans duplication ; B06 suppression explicite ; B07 hors connexion ; B08 isolation Profile/Space. En cas d'échec disque/quota, ne pas afficher de succès. Préserver les clés d'envoi incertain et empêcher leur réutilisation pour une expression modifiée. Une réception confirmée ne retire que la composition concernée.

## État
Phase 1 validée conceptuellement. Ce document ne constitue pas une attestation de recette du runtime. Aucun changement de main ni fusion de #522.

## Recette bloquante avant phase 3
- Voix : après arrêt, Transcrire (texte modifiable, sans intake) ou Envoyer l'audio (intake direct). Retirer la lecture du panneau de capture. En cas d'indisponibilité, garder l'audio et permettre une nouvelle tentative. La transcription personnelle exige un fournisseur serveur configuré ; Space n'utilise pas l'API personnelle pour ses données privées.
- Phase 2 : enregistrer explicitement un brouillon libère le composeur ; sélectionner un brouillon reprend ses pièces. Flutter réutilise DraftRepository et ses références de fichiers ; Web utilise IndexedDB borné au profil/acteur/contexte. Un brouillon soumis via l'ancien parcours texte n'a pas de reçu uniforme : ne pas le supprimer sur un succès supposé.
- Tests ciblés Web (stockage hors ligne, reload, reprise, modification, suppression, voix) et Flutter (archive, reprise, pièces, isolation). Exécution des tests et validation réelle Android/Web à confirmer. Aucun algorithme ni travail phase 3 engagé.

## Reprise d'un brouillon — décision du 11 décembre
La reprise déplace la composition de la liste vers le composeur actif, avec toutes ses pièces. Le brouillon n'apparaît plus dans la liste. Un nouvel enregistrement explicite le remet dans la liste ; aucun historique de versions. Si une autre composition était en cours, elle est conservée comme brouillon avant le remplacement. Le déplacement local est atomique ; la composition active reste récupérable après réouverture. Flutter possède déjà ce mouvement transactionnel ; Web utilise un emplacement actif IndexedDB exclu de la liste.
