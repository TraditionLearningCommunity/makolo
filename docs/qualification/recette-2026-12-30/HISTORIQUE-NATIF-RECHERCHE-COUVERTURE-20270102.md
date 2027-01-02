# Historique natif — récupération contextualisée et couverture honnête

Base de ce candidat : `45f1e47276f80e1281f99ca662ac45237e5d91ea`. Dans #522, lot F Moi/Nous / L6, M10, PP38–40. Contrat [Historique](../../ux/Makolo_UX_Historique_Contrat_Consolide_2026-10-08.md), notamment sections 21–31 : même concept, acteur différent, History n'est pas un owner métier, pas un audit log ni archive complète, les permissions et les owner facts restent déterminants. Relecture des deux registres et de la matrice consolidée ; ce complément ne modifie ni les identifiants historiques ni la matrice partagée pendant les corrections parallèles.

## Constat effectivement établi sur le code antérieur

`mobile/lib/features/continuity/history_screen.dart` comportait trois représentations de recherche : raccourci vers la recherche globale Makolo, champ local et loupe isolée d'interrogation owner. Le texte et le type sélectionné étaient pris en compte localement, mais l'interrogation ciblée ne démarrait qu'à la soumission ou à la loupe ; la récupération du cache de recherche était indépendante. Lorsqu'une page ciblée était vide, son état pouvait remplacer toute la surface par « Aucun historique à afficher » et supprimer l'éditeur et les filtres, alors que l'absence ne concernait que la requête. L'affichage « Vous avez tout vu » reposait sur has_more de la dernière page connue, pas sur la continuité des pages ni la portée du propriétaire. Le retry pouvait basculer vers une continuation ordinaire quand la première page de recherche avait échoué. Le propriétaire Django annonce explicitement une couverture partielle (Access/Journey), même lorsque la pagination se termine (`core/history_presentation.py`). Ce n'est pas une absence globale de passé.

Space possède déjà la recherche progressive `ProgressiveSearchCoordinator` dans `transverse_retrieval_screen.dart`, avec contrôle de contexte, responsabilité, types d'owners et résultats autorisés. Ne pas refaire cette mécanique ni rapprocher artificiellement ses types de ceux de Profile.

## Réalisation

- `HistoryScreen` réutilise le même ordonnanceur temporisé que Space, garde un seul champ de recherche contextuel et ses filtres. Recherche locale immédiate, réouverture de cache ciblé indépendant, puis interrogation propriétaire ciblée si un moteur réseau existe. Annulation logique des intentions antérieures, génération liée au repository, query et type ; une requête précédente ne peut remplacer la sélection présente. La continuation auto et manuelle attend le démarrage de la requête initiale temporisée, au lieu de poursuivre une ancienne liste ciblée avant sa vérification. Aucun téléchargement ordinaire supplémentaire initié par une frappe ; acquisition ordinaire existante reprend lorsque les critères sont effacés.
- L'éditeur et les critères restent disponibles même si aucun événement n'est reçu. Les textes distinguent événement non encore vérifié, collection locale partielle, résultat absent dans les sources consultées et fin de ces résultats. Le client ne déclare jamais la totalité de l'Historique achevée à partir d'une page Access/Journey. Plus de promesse « Vous avez tout vu ». Un offset absent entre deux pages locales empêche d'attester la fin ; les éléments plus anciens déjà connus restent lisibles.
- Continuations et nouvelles acquisitions restent dans le périmètre du contrat existant. Nouvelle voie de retry : critères et type exacts ; échec première page de recherche -> offset 0, échec continuation ciblée -> offset attendu. Pas de synthèse d'un état métier. Refus owner invalide la surface et ses résultats ciblés ; changement de repository remet la saisie et la sélection à zéro, et une opération en attente du repository précédent ne remplace pas l'écran courant. Le filtre initial Mes accès conserve son handoff. L'ouverture d'un détail reste chez son owner, les données localement autorisées demeurent consultables.
- Aucune modification du moteur réseau, de Django, des permissions, de la structure de stockage ou des routes. Le composant partagé de temporisation n'est pas dupliqué, et la logique Space existante ne change pas. Les deux implémentations de projections conservent leurs contrats propres ; la mutualisation complète du rendu et de toutes les familles d'owners n'est pas revendiquée.

## Traçabilité des identifiants

| Identifiant originel | État candidat après correction | Preuve / reliquat |
|---|---|---|
| MA-H04 | Preuve technique existante requalifiée | Test réel de navigation Mes accès -> Historique filtre Accès et retour, sans modification de chemin. Recette Samsung réelle encore requise. |
| MA-H05 | Corrigée techniquement sur Profile, attente recette physique | Champ unique local/owner, raccourci global et loupe isolée retirés. Assertion ancienne de présence du raccourci global remplacée explicitement par assertion d'absence conformément au registre (pas une suppression de preuve). |
| MA-H06 | Corrigée partiellement : recherche contextuelle, filtre, retry et couverture | Deux nouveaux tests synthétiques : écriture rapide, acquisition propriétaire avec filtre, page cible vide gardant l'éditeur, retry exact, cache lacunaire sans faux vide/fin. Couverture des owners toujours partielle par contrat ; recette froide/chaude réelle et volume important restant. |
| SP-HIST-08 | Mutualisation du mécanisme de recherche / requalification non-régression Space | Ordonnanceur commun déjà employé dans Space, désormais employé par Profile. Rejeu du moteur commun et de Space History avec scope et révocation de type. Pas de changement d'archetype/permission ni de complétude artificielle. Recette réelle à effectuer. |

Les autres anomalies historiques (dates, identité, détails, typologie, événements métier non projetés, rendu complet Samsung) ne sont pas automatiquement closes. Aucun nouveau scénario Web, PostgreSQL, CI distante ni recette physique dans ce lot ; qualification exclusivement native synthétique.

## Qualification

Flutter 3.47.3 / Dart 3.13.3, dépendances et sources générées précédemment vérifiées inchangées, pas de pub get ni modification du lock. Harnais exact du SHA candidat, uniquement fichiers du lot modifiés. Commande ciblée :

    flutter test --no-pub test/history_local_first_test.dart test/transverse_retrieval_screen_test.dart test/progressive_search_coordinator_test.dart --reporter expanded

La qualification locale porte sur des données synthétiques et un owner simulé, pas sur une installation physique. Aucun déploiement, aucune fusion dans main.

Résultat final des trois fichiers de tests : **21/21 PASS**, 0 échec, 0 ignoré. Log SHA-256 `86954e4629208c3062d3977d61ddccedc7323c71b45e29f0eaf5cbc3d9dec658`. Analyse ciblée 2 fichiers sans anomalie, sortie 0 ; formatage Dart canonique et `git diff --check` vérifiés. Les deux nouveaux tests sont ajoutés sans réduire les assertions métier anciennes ; l'assertion du raccourci global est amendée pour constater la suppression demandée.
