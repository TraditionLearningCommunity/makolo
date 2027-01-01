# Mark — lecture et recherche des responsabilités collectives

Base exacte `5cfa86defc96a1964d093d491c9c58f1054d200b`; ce correctif cible SP-MARK-03, SP-MARK-04, SP-MARK-05 et continuité SP-MARK-08/14 sans modifier les droits. L'observation SP-MARK-09 (densité) n'est pas déclarée résolue.

## Cause et décision

La projection Workspace transmet les responsabilités autorisées, rôle, scope et titre d'Activity. Le DTO existant conserve le titre. Pourtant Mark proposait un sélecteur global de responsabilité dont l'action `ActorContextController.selectPerspective` rétablit explicitement le contexte cumulatif : la sélection n'est pas un choix de mandat ni une action métier. Faire croire le contraire produit un bouton trompeur. Conserver le sélecteur commun Agir en tant que pour choisir Profile/Space, et présenter les responsabilités existantes comme une consultation contextualisée, recherchable. L'éventuelle clarification d'une intention Mark continue dans le flux propriétaire, et une permission ne peut être créée par un choix de présentation.

- `MakoloSpaceContextBar` : "Mes responsabilités" ouvre un aperçu en lecture, observe le Workspace exact, garde chaque mandat distinct (clé owner), montre rôle et titre Activity ou périmètre Space. Recherche locale sur le libellé et le titre, sans requête réseau ni filtre global ; aucune mutation. Un cache manquant est distingué d'une liste de responsabilités individuelles vide ; un résultat de recherche vide n'est pas une absence de droit.
- Mise à jour de projection : une responsabilité retirée de l'instantané n'apparaît plus dans la feuille ouverte. Changement de Space/Profile : le contenu précédent n'est plus présenté ; contrôle du runtime/Space et clé du stream. Les contextes et leur mécanisme de cumul sont inchangés.
- Les droits restent ceux du propriétaire et le détail de deux mandats portant des titres identiques n'est pas inventé : identités distinctes conservées, autres données d'identification non demandées. SP-MARK-03/04 restent à qualifier physiquement, y compris ambiguïtés de même titre. SP-MARK-08 : sélecteur acteur commun conservé, pas de second sélecteur global. SP-MARK-09 n'est pas traité.

## Qualification

Commit de correction `ad9bae711d7f7ed7530d2704acb09dd39f6e0be4`.

Source originale et nouveau test sur copie isolée. Après génération Drift/DTO, RED réellement reproduit : bouton de consultation/recherche absent dans l'ancienne UI. Correction, puis rejeu avec 33 responsabilités (dont deux clés distinctes avec même libellé/titre), recherche du second titre, snapshots mis à jour et changement de contexte :

- 16/16 `space_actor_shell_test.dart` réussis avec Flutter 3.47.3 / Dart 3.13.3, pubspec.lock inchangé; deux fichiers ciblés sans issue à l'analyse et format identique.
- Vérifie que l'acteur et la perspective cumulative restent intacts, qu'une recherche ne change pas le contexte et que l'élément retiré n'est plus visible. Préserve les scénarios précédents de révocation, navigation, grand texte et avatar connecté.
- Aucun changement Django, API, données/migration ou autorité. Ni navigateur, ni appareil Samsung, ni qualification visuelle du nouveau geste sur petit écran; à essayer avec nombreux mandats et plusieurs responsabilités simultanées, homonymes, passage Space→Space→Moi. Le comportement de Mark déterministe et ses clarifications ne sont pas globalement requalifiés.
