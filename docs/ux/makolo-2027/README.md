# Makolo 2027 — Programme d'étude unifié (phases I et II)

**Direction produit : Gilbert BEMWIZ.** Études documentaires consolidées, exécution coordonnée autorisée le 30 décembre 2026 à 00 h 30 CAT. Le GO porte sur les lots et leurs prérequis du [plan directeur](implementation/README.md) ; il ne valide pas automatiquement chaque choix métier ni les pilotes sans mesure. Les travaux fonctionnels antérieurs continuent en M10 ; M29 complète le programme. B3/F et M90 restent reportés. Le complément du 30 décembre à 00 h 49 CAT autorise Q07 selon dispositions propriétaires composables (les véritables décisions indéterminées restent à arbitrer) et autorise uniquement conditionnellement l'intégration sur main, le déploiement Vercel et l'APK finale/Firebase bêta après qualification. Les résultats historiques des deux études demeurent des observations ou propositions au SHA où ils ont été produits. [PR #522](https://github.com/TraditionLearningCommunity/makolo/pull/522), branche `fix/discover-a-continuation-context-20261014`. Phase I publiée au [commit e4c90d4](https://github.com/TraditionLearningCommunity/makolo/commit/e4c90d4cc07ead912092af28f7ef4abf7c9fa7ba) ; base étudiée en phase II [3a7132a4](https://github.com/TraditionLearningCommunity/makolo/commit/3a7132a4b6e70d20caab6dfd4bf4fa6a63f2de23). Main n'est pas une cible de cette mission.

## Décision directrice

D'abord un produit autonome. Ensuite un produit ouvert. Enfin un produit augmenté. Les fonctions essentielles doivent exister sans plateforme métier tierce ; standards, bibliothèques et capacités natives restent utiles lorsqu'ils respectent les contrats, droits, coût et repli. Aucune intégration IA dans ce mandat. La modernisation repose sur les capacités et kernels existants, pas sur un moteur universel, une refonte ou un transfert des vérités métier au client.

## Accès canonique aux résultats

| Document commun | Rôle |
|---|---|
| [Cartographie des sources](01-SOURCES-ET-CONTRATS.md) | Références phase I et annexes de preuve des dix lots II ; SHA et niveau de consultation. |
| [Besoins](02-BESOINS-UTILISATEUR.md) · [catalogue CSV](02-BESOINS-DETAIL.csv) | Identifiants historiques préservés, besoins complémentaires et renvois aux décisions de conservation, correction ou report. |
| [Composants](07-COMPOSANTS-ET-COMPOSITIONS.md) · [architecture locale](09-ARCHITECTURE-LOCALE.md) | Acquis phase I et frontières enrichies par l'étude II ; pas de nouvelles classes décidées. |
| [Décisions](10-MATRICE-DECISIONS.md) · [matrice commune CSV](10-MATRICE-DECISIONS.csv) | Source canonique des fiches, D01–D18 préservées et propositions II (31 champs mandat + surface et compatibilité métier). Aucun GO impliqué. |
| [Qualification](11-SCENARIOS-QUALIFICATION.md) | V01–V34 conservés et scénarios II reliés à la matrice ; pas de scénario nouveau exécuté. |
| [Feuille de route commune et questions ouvertes](12-SYNTHESE-FEUILLE-DE-ROUTE.md) | Arbitrages et séquence révisée à partir de l'ensemble des chantiers, gates bêta et décisions reportées. |


## Plan directeur d'implémentation — revue des 60 décisions

[Revue individuelle, quatre programmes, lots, coordination et qualification](implementation/README.md). Ce complément conserve intégralement les études et contrats fondateurs ; propositions de réalisation à valider, aucun GO applicatif implicite.

## Chantiers

| Chantier | Étude | Statut du produit |
|---|---|---|
| A — expérience adaptative | Phase I, 12 lots ci-dessous | Documentée, non implémentée dans cette étude |
| C — effort | [II-02](phase-2/02-REDUCTION-EFFORT.md) | Réutilisation/confirmation et automatismes à qualifier |
| D — confiance | [II-03](phase-2/03-CONFIANCE-PROTECTION.md) | Protection, identité et frontières à qualifier |
| E — performance et qualité | [II-04](phase-2/04-PERFORMANCE-RESSOURCES.md), [II-05](phase-2/05-QUALITE-INDUSTRIELLE.md) | Budgets proposés, CI de référence distincte ; appareil non certifié |
| B1 — natif | [II-06](phase-2/06-INTEGRATION-NATIVE.md) | Capabilities et repli, tests physiques à conduire après autorisation |
| B2 — continuité | [II-07](phase-2/07-CONTINUITE-ECOSYSTEME.md) | Mark et handoff, classification des états, pas sync universel |
| B3 — interopérabilité métier externe | Reporté | Aucun raccordement proposé |
| F — intelligence artificielle | Reporté | Aucun LLM, agent, modèle génératif ou fournisseur requis |

[Phase II : index, dix lots et synthèse](phase-2/README.md). [Autonomie et arbitrages](phase-2/08-AUTONOMIE-ARBITRAGES.md). La phase I est intégralement conservée ci-dessous comme référentiel historique de revue ; en cas de différence d'ordre proposé, la **séquence unifiée** du document 12 fait foi pour la proposition actuelle, sans valider de réalisation.

---

## Phase I — accès et synthèse historiques


**Document maître et index de revue.** Direction produit : Gilbert BEMWIZ. Mandat du 29 décembre 2026. Révision étudiée : [c150120d4f91f98c2f1fde636338512ef2d52aa5](https://github.com/TraditionLearningCommunity/makolo/commit/c150120d4f91f98c2f1fde636338512ef2d52aa5), [PR #522 ouverte](https://github.com/TraditionLearningCommunity/makolo/pull/522), branche `fix/discover-a-continuation-context-20261014` ; base main constatée à l'ouverture `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Cette étude ne redéfinit pas l'architecture métier, ne modifie aucune application, ne lance aucune expérimentation produit, ne fusionne ni ne déploie. Les travaux fonctionnels Q01–Q08 préexistants restent distincts. Toute proposition d'évolution Flutter ci-dessous reste conditionnelle à revue et validation explicite.

## Résultat essentiel

**Makolo n'a pas besoin d'un moteur d'interfaces universel.** Le client possède déjà des projections owner, des kernels de données et de continuité locale, un système de design, des adaptateurs de présentation, des composants composables, des repositories, un routeur et une grammaire N1–N3. La voie proportionnée est d'utiliser ces acquis pour rendre la même surface réellement utile dans des situations différentes, sans multiplier des pages, ajouter un produit IA, faire décider le serveur de la mise en page, ni remplacer les composants spécialisés.

La difficulté n'est pas « quelle page afficher pour la première visite ? », mais « quel est le bon résultat de cette page pour cette personne, compte tenu de ce qui est connu, utilisable, autorisé et de son intention ? ». La structure et les commandes de navigation restent stables. Une mise en avant contextuelle n'efface jamais l'emplacement habituel d'une fonction.

## Navigation dans le dossier

| Lot | Document | Résultat et limite |
|---|---|---|
| 01 | [Sources et contrats](01-SOURCES-ET-CONTRATS.md) | 87 textes récupérés au SHA précis, hiérarchie, références, historiques et lacunes ; ne pas assimiler une lecture d'index à une validation d'exécution. |
| 02 | [Besoins utilisateur](02-BESOINS-UTILISATEUR.md) · [détail CSV](02-BESOINS-DETAIL.csv) | 135 besoins à ID stable, du personnel à l'action/collectif et aux huit archétypes ; destinations conceptuelles et propriétaires, statuts documentaires et preuves bornées. |
| 03 | [Situations universelles](03-SITUATIONS-UNIVERSELLES.md) · [couverture des situations](03-COUVERTURE-SITUATIONS.md) | Ouverture, navigation, interruption, familiarité, environnement et intentions ; 25 regroupements explicites du mandat, sans variante visible obligatoire pour chacun. |
| 04 | [États et Now local-first](04-ETATS-LOCAL-FIRST-NOW.md) | Discernement calme/inconnu/partiel/ancien, observation statique de garde de calme et fallback, décisions ciblées ; aucun incident reproduit par ce lot. |
| 05 | [Stabilité ergonomique](05-STABILITE-ERGONOMIQUE.md) | 14 invariants et critères, illustrations conceptuelles, accessibilité, repères, pas de personnalisation intrusive. |
| 06 | [État de l'art](06-ETAT-ART-TECHNOLOGIQUE.md) | Sept familles, T01–T26 et sous-cas IA, 21 références primaires avec niveau de consultation. Choix proportionnés. |
| 07 | [Composants et compositions](07-COMPOSANTS-ET-COMPOSITIONS.md) | 26 identifiants de composants, dix compositions candidates ; réutilisation constatée et doublons/chevauchements à vérifier, spécialisation conservée. |
| 08 | [Audit Flutter](08-AUDIT-FLUTTER.md) · [index code](preuves/08-source-index.json) · [CI](preuves/08-ci.json) | Lecture réelle des fichiers clés au HEAD, 10 écarts/limites F08, preuve des runs connus. Audit échantillonné, pas recette exhaustive sur appareil. |
| 09 | [Architecture locale](09-ARCHITECTURE-LOCALE.md) | 11 noyaux retenus, modèle conceptuel conforme, arbitrage non compensatoire, 14 cas croisés, versionnement et replis. Pas de nouvelle classe décidée. |
| 10 | [Matrice de décisions](10-MATRICE-DECISIONS.md) · [CSV 25 champs](10-MATRICE-DECISIONS.csv) | 18 fiches complètes, arbitrages à revue et alternatives. |
| 11 | [Scénarios et qualification](11-SCENARIOS-QUALIFICATION.md) | 34 scénarios et variantes, wireframes conceptuels, 48 entrées de tests confirmées à SHA, critères de mesure et niveau de preuve. Aucun nouveau scénario exécuté par ce mandat. |
| 12 | [Synthèse, risques et feuille de route](12-SYNTHESE-FEUILLE-DE-ROUTE.md) | Ordre de validation, questions ouvertes, limites et décision humaine. |

Les IDs V01–V06 du catalogue de composants sont **locaux au lot 07** (primitives visuelles), tandis que V01–V34 du lot 11 sont des scénarios de qualification. Les ID S001–S087 renvoient aux sources du lot 01, S01–S05 aux composants spécialisés dans le lot 07; les R01–R14 historiques ne sont pas des priorités de composition. Les renvois doivent toujours mentionner leur document. La matrice D01–D18 relie besoins, constat, technologie, risque et preuve. Tout nouveau besoin doit être inscrit comme proposition, pas comme capacité supposée.

## Les trois corrections d'expérience d'abord

1. **Now ne doit pas confondre l'inconnu et le calme.** L'utilisateur a rapporté un écran réduit à « Impossible d'afficher votre situation actuelle » et Réessayer. La lecture de source retrouve une autre frontière importante : le selector peut considérer un payload vide/calm comme actuel alors que la source vient d'être invalidée (refreshRecommended n'exclut pas la garde), ainsi qu'un fallback ancien qui infère le calme sur items vides. Ce sont des chemins statiques concrets, non une reproduction de l'écran rapporté. Tester les payloads réellement owner, garder « Tout est en ordre » pour une situation effectivement établie, n'inventer aucune information. Avec un contenu local utilisable, laisser lire; sans contenu, dire seulement ce qui empêche le travail et garder les accès usuels. Voir D01–D03, N04-T01–13.
2. **Conserver la personne, son travail et ses repères.** Le socle de Scope/DB/Outbox/Runtime existe. Il ne faut pas le reconstruire; qualifier l'annulation des callbacks lors d'un changement d'acteur, restaurer la bonne recherche, la bonne profondeur ou le bon brouillon, uniquement si propriété/autorisation demeurent. Une reprise utile n'est pas une décision métier. D04–D06.
3. **Faire vivre les mêmes composants dans différents états.** Primitives, adaptateurs et layouts déjà présents permettent l'adaptation; un chevauchement de widgets d'état ne justifie pas leur fusion générale. Piloter sur un besoin précis, comparer simplicité et maintien des repères, extraire un motif commun uniquement si deux usages réellement équivalents le justifient. D10/D13/D14.

## Discipline commune

- Toujours distinguer fait autoritatif, lecture locale, état de synchronisation, état d'autorisation, intention et présentation.
- La loi de composition proposée `E = f(M,U,I,C,P)` n'est ni une équation métier ni une nouvelle API. M = état métier connu, U = contexte d'utilisation client, I = intention, C = capacités réelles autorisées, P = préférences et politiques de présentation. Les contraintes de sécurité, vérité et accessibilité ne sont jamais compensées par un score.
- La priorité « plateforme fonctionnelle avant intelligence » reste valable. Aucune activation de Mayele/Molongo/Observateur, LLM, vecteur, AI UI ni collecte de navigation.
- Les ancrages GitHub immuables précisent les preuves effectivement consultées ; source manquante ou portion non étudiée ne constitue pas anomalie. Les résultats Q historiques et CI ne sont pas additionnés, et les constructions conceptuelles ne sont pas des captures de produit.

**Pas le plaisir de rester. Le plaisir d'avancer.** La valeur doit être observée dans les tâches accomplies, les reprises réussies, les refus exacts et les efforts évités, pas le temps d'écran.
