# Mes accès — couverture locale attestée et continuation

Base exacte `80a448d1cdd0316c1e06759bfa7f6f2eb093d94d`, #522. Registre 01 MA-H03 et REV-039; principe transversal TR-R06. Les corrections historiques MA-H01/02 (droit accordé et fenêtre owner, dates) sont conservées. Les autres anomalies de navigation historique ne sont pas modifiées.

## Écart établi à la lecture

`AccessCollectionScreen` déterminait `hasMore` et l'offset suivant avec le dernier cache trié, même lorsque l'intervalle entre les pages n'avait jamais été acquis. Une page initiale vide et non terminale pouvait également être présentée comme absence effective de droits. Le message « Vous avez tout vu » et le bouton permanent Actualiser multipliaient les commandes sur une collection personnelle déjà synchronisée automatiquement. Le droit reste un fait Access; la présentation ne décide ni de l'admissibilité à l'entrée, ni de la validité des credentials.

## Correction

Le même composant traite les deux relations propriétaire (bénéficiaire, achat pour autrui) et utilise toujours le Sync Kernel, son ProfileStore, ses clés de relation/offset/limite et contrôle des refus. À partir de zéro, une page owner identifiable (relation lorsqu'elle est présente, clé exacte, offset, limite de la requête et booléen has_more, items) atteste un intervalle acquis. Une page ultérieure après un trou ne peut ni attester le trou ni faire sauter sa continuation. La page terminale n'est attestée que dans la chaîne contiguë; un cache hors de sa frontière contiguë ne représente plus des accès de la collection actuelle. Les autres lignes owner acquises restent utilisables en lecture pendant le trou, dédupliquées exclusivement par identité Access. Les lignes illisibles ne peuvent établir un vrai vide.

Une continuation échouée réutilise exactement l'offset manquant plutôt que le dernier cache; la réponse doit encore correspondre à la relation et page demandée. Le mécanisme de changement repository/relation, la prudence en cas de révocation d'une page du contexte, et le contrôle Access avant usage demeurent inchangés. Le client n'invente aucune donnée, aucun droit ni aucune règle de temps.

L'état vide réel exige une chaîne owner terminale, non révoquée et sans erreur de la source; si le cache est partiel ou inaccessible, le texte de disponibilité locale, le chargement ou une reprise ciblée sont proposés au lieu d'un faux vide. Le message de fin de flux et le bouton d'actualisation permanent sont supprimés. Pull-to-refresh, rafraîchissement automatique à l'ouverture/reprise et action de reprise justifiée lors d'une erreur restent. Le lien Historique demeure distinct.

## Qualification préparée, non exécutée

Dans `mobile/test/access_collection_screen_test.dart`, deux nouveaux scénarios Flutter:
- première page vide avec `has_more=true`, aucun faux « Aucun accès », reprise sans bouton permanent; seule la page 24 terminale établit ensuite le vide;
- pages 0 et 48 acquises, échec à 24, lecture du fait autorisé connu préservée, reprise exacte de 24 (aucun saut à 72); nouvelle terminale 24 exclut l'ancien cache 48, navigation par identité Access exacte.

Les tests historiques couvrent les deux relations, l'accès futur selon observation owner, l'absence de bytes credential, le changement de relation pendant une requête et la révocation par page/absence de donnée d'un autre Profile. Une exécution groupée doit encore confirmer ces tests ainsi que `access_collection_local_first_test.dart` et `access_local_first_day_j_test.dart`, format/analyse compris. L'environnement cloud a redémarré: SDK et banc local précédent absents, sandbox read-only pour cette intervention. Aucun test Flutter, formatage par Dart ni analyseur réellement exécuté à ce SHA. Ne pas présenter ce candidat comme qualifié avant CI ou banc exact. Aucune recette physique, qualification de la totalité du cycle Access, migration, branche main ou déploiement.
