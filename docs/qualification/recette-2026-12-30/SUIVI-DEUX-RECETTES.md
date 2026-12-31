# Suivi consolidé des deux recettes Samsung

Mandat du 31 décembre 2026 à 20 h 54, PR #522. Le [registre 01](REGISTRE-ANOMALIES.md) et le [registre 02](REGISTRE-ANOMALIES-02.md) demeurent intacts. La [matrice commune (CSV)](MATRICE-SUIVI-DEUX-RECETTES.csv) prolonge la [couverture personnelle PP01–40](MATRICE-SUIVI-PP01-40.md) sans lui substituer une nouvelle nomenclature.

## Référence et dénombrement

HEAD d'ouverture de cette consolidation : `0fe006dd82633233cacc57aef54bebc942d565f8`. Main : `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Le dernier SHA qualifié applicativement est `0a205cd7bbc8f1f9b9a7d29c3c3648f183fc00dc` : 4 699 collectés Django dont 101 ignorés, 216/216 PostgreSQL Conversations, six partitions PostgreSQL vertes, 178 scénarios Web réussis (+2 ignorés), 18/19 workflows verts. Pillow reste non résolu ; aucune dérogation, aucun déploiement.

513 lignes de suivi (246 registre 01, 267 registre 02), après expansion des plages/références groupées explicites. Il s'agit de **références documentaires**, pas de 513 bugs : les alias et observations répétées entre campagnes sont conservés, ainsi que les observations positives ou non démontrées. Les références PP-01–05 du registre 01 concernent la présentation de personnes et ne sont pas les mêmes identifiants que les PP-01–40 du document autonome. CONV-01–21 et NOW-12–13 non établies dans la collecte ne sont pas inventées. Les sections non numérotées et les critères de recette des deux registres restent obligatoires ; le CSV contient des extraits courts et le chemin/ligne exact du constat complet.

État d'ouverture : 492 à examiner ; 6 références de recherche confirmées par inspection du code (une famille de cause) ; 13 partiellement corrigées d'après les preuves historiques ; 1 en attente de recette physique (A-01, cause reproduite et correctif présent) ; 1 reportée explicitement (NOW-16, pertinence avancée). Ces états ne constituent pas une revalidation des 513 références. Une cellule vide signifie non établi, pas conforme. HEAD d'audit renseigné uniquement là où un constat ou rapprochement initial existe.

## Tranches de correction

Les tranches correspondent aux lots existants, non à un nouveau programme : Now/Découvrir (M31–M34), En cours/Métier et Jour J/Live (M10), Mark (M41), conversations/relations (M10), Moi/Nous (M10), transverses (M21–M29). Audit préalable par identifiant ; les fichiers réellement modifiés, SHA, tests et observations sont ensuite inscrits dans la matrice. L'intégrateur qualifie chaque candidat sur sa base exacte, puis réconcilie les chemins, en conservant les contrats Profile/Space et les huit archétypes.

Priorités concrètes ouvertes :
- Recherche Now : le code `mobile/lib/features/now/now_screen.dart` au HEAD arrête la continuation pendant le filtrage et filtre les situations acquises ; le complément ciblé automatique même avec un résultat local n'est pas établi (TR-R04/05/07, NOW-R47/48/49).
- Jour J / Live : le registre 02 documente des représentations techniques ; confirmer les chemins propriétaires et remplacer les dumps par des faits compréhensibles, sans inventer de progression.
- Conversations : vérifier le parcours de création Web et le doublon panneau/page, même si les tests de domaine sont verts.
- Mark : qualifier la destination/action déterministe et les clarifications utiles selon le contexte, sans IA.
- Gouvernance, acteurs, sécurité et stabilité : préserver autorités, données et preuves anciennes ; aucun changement réel de données de recette, aucune fusion de compte réel.
- Design : corriger les causes communes, reproduire en petits écrans, thèmes clair/sombre et grands caractères. L'appareil Samsung reste une recette distincte.

Pour toute nouvelle correction, la matrice doit distinguer constat utilisateur, cause vérifiée, qualification statique, tests effectivement exécutés, résultat physique et limites. Les preuves historiques [convergence 01](CONVERGENCE-2026-12-31.md), [convergence 02](CONVERGENCE-2026-12-31-02.md), [revue Flutter A/B](REVUE-FLUTTER-A-B-PP36-PP39.md) et [acquisition Now](NOW-ACQUISITION-COUVERTURE-PERFORMANCE.md) sont réutilisées avec leur SHA propre.

Cette ouverture est documentaire, sans nouvelle certification ; les corrections applicatives sont engagées dans les tranches indépendantes. Aucun changement main, déploiement ou Platform #539.
