# II-09 — Décisions, traçabilité et qualification communes

Ce lot a intégré les cinq chantiers à la documentation phase I. Il ne redéfinit aucune décision métier ni aucun test exécuté. [Matrice canonique](../10-MATRICE-DECISIONS.md) · [CSV 31 champs + surface et compatibilité métier](../10-MATRICE-DECISIONS.csv) · [besoins](../02-BESOINS-DETAIL.csv) · [scénarios](../11-SCENARIOS-QUALIFICATION.md).

| Chantier | Décisions nouvelles | Besoins complémentaires | Scénarios complémentaires |
|---|---|---|---|
| C | C01–C08 | NC01–NC08 | Q2C01–Q2C08 |
| D | P2D01–P2D09 | ND01–ND09 | Q2D01–Q2D09 |
| E | E01–E10 | NE01–NE10 | Q2E01–Q2E10 |
| B1 | B101–B108 | NB101–NB108 | Q2B101–Q2B108 |
| B2 | B201–B207 | NB201–NB207 | Q2B201–Q2B207 |

Le préfixe P2D évite une collision avec les D01–D18 de la phase I (chantier A). Les références V01–V34 et les autres codes locaux aux lots de phase I sont conservés. Les nouveaux besoins sont des refinements et situations supplémentaires, pas 42 fonctionnalités autonomes. Le CSV besoins associe chaque ligne à une décision/conclusion de conservation : pour les lignes historiques, les liens généraux désignent des principes applicables, pas l'attestation de couverture d'une route ou d'un propriétaire. Les 25 champs d'origine de D01–D18 sont conservés ou reportés sans perte sémantique ; les impacts supplémentaires sont explicitement des hypothèses à vérifier. Les statuts restent non validés.

## Contrôles d'intégration

Contrôles structurels en mémoire : 60 identifiants de décisions distincts, 177 besoins, 76 scénarios (42 nouveaux + 34 historiques), 33 colonnes décision, 15 colonnes besoins ; champs obligatoires II présents ; liens des nouvelles fiches vers les identifiants des besoins et scénarios, sans remplacer les V historiques. L'absence d'erreur de structure ne valide ni les recommandations, ni les interfaces. La publication doit vérifier l'exactitude des blobs, les références relatives, le delta limité à ce dossier et la protection de main.

## Plan de preuve commun

U : statique/unitaire, W : widget, I : intégration owner/DB et Web, A : appareil réel. Les objectifs E sont proposés ; enregistrer SHA, environnement, classe appareil, cache, réseau, résultats bruts, p50/p95, erreurs et refus ; fixer le corpus avant le pilote. Scénarios synthétiques isolés, aucune vraie transaction ou envoi. Une fuite, une perte du travail légitime, une autorisation/paiement fictif, un double effet ou une régression d'accessibilité empêche l'acceptation, quel que soit le gain de rapidité. Les deux phases ne constituent pas une validation beta.

Pour les cas combinés, utiliser les liens V et Q2 voisins plutôt que recréer l'intégralité des scénarios : e.g. Q2E01 startup + Q2D03 isolation + V02 unknown ; C formulaire/reuse + B2 conflit d'appareils + D accès ; B1 ingress et widget + E offline/background + D privacy. Conserver les tests réels indépendants et les résultats négatifs. [Feuille de route unifiée](../12-SYNTHESE-FEUILLE-DE-ROUTE.md).
