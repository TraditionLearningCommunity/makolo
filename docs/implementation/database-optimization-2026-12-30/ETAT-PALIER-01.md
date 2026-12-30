# Accès aux données — palier 01, 30 décembre 2026

Référence source exacte : `539aebb1eccc6d5f0703c82e152c4fe26206de65`. Le mandat vise la façon d'accéder aux données, jamais le remplacement de SQLite ou PostgreSQL, ni une réinitialisation de base. Aucune migration, installation d'infrastructure, donnée réelle ou déploiement.

## Résultats effectivement mesurés

Fixtures synthétiques, modèles courants (syncdb et fonctions de seed propriétaires lorsque nécessaires). Les mesures utilisateur au SHA 539aebb (2 738 à 2 889 SQL) ne sont pas celles de ce banc ; ne pas leur appliquer artificiellement le pourcentage mesuré ici.

| Conversations API, volume | SQL référence | Tranche1 | Tranche2 | Tranche3 |
|---|---:|---:|---:|---:|
| 10 conversations | 420 | 213 | 133 | 12 |
| 30 conversations, 90 messages/points | 880 | 403 | 193 | 12 |

Tranche 3 vérifiée **SQLite et PostgreSQL 16.2** ; réduction 98,64 % à 30, aucune croissance observée de 10 à 30, même taille 7 793 / 23 213 octets. En test combiné local SQLite, 0,168 s et 0,102 s de temps total, 0,017 s et 0,012 s de temps SQL respectivement. Ce sont des mesures de laboratoire et charge variable, pas une garantie utilisateur de 500 ms. Une exécution PG a mesuré 3,278 s et 0,356 s sous charge différente. Voir [preuves détaillées](../functional-completion-2026-12-28/LOT1-CONVERSATIONS-PERFORMANCE.md).

Now Dossier : pour 2 et 10 Dossiers, 52→34 SQL (-34,6 %), deux→une résolution owner, aucune croissance mesurée. Test de contrôle baseline rouge pour le doublon, candidat vert. SQLite 56/58 lors du premier passage sans les données de référence requises puis 2/2 avec les véritables seeds historiques 0006/0007/0016/0017. PostgreSQL 3/3 tests ciblés sur schéma courant seeded, 34 SQL aux deux volumes. La migration historique complète du banc baseline a été interrompue sans verdict après une attente excessive ; pas de validation de migration revendiquée. [Rapport Now](02-NOW-DOSSIER-BATCH.md).

## Qualification ciblée

- Conversations SQLite 19/19, PG 9/9. Tests nouveaux et budget historique préservés (droits, audience et révocation, compte désactivé en DB malgré objet stale, contexte Space, direct, Activity, groupe, absence contexte, outsider, messages, tombstones, lectures).
- Now/Attention 31/32 ; l'échec résiduel de test Web demandant `dist/makolo.js` au lieu du fichier manifest-haché est reproduit à l'identique sur la source avec collectstatic. Aucun test désactivé ni modifié pour masquer ce résultat.
- Montage code backend exact : **8/8 SQLite** (test Now, 3 Conversations, 4 Attention) ; reprise du test de requêtes 12/12 par volume, mêmes octets. PostgreSQL vérifié séparément pour les deux lots, pas une suite combinée PG exhaustive.
- Flutter 27/27 : délai simulé 6 s ne génère pas d'erreur, diverses catégories d'erreur distinguées, récupération et isolation du Profile testées. Cause du véritable incident téléphone non établie; demander logs minimaux, pas token ni données privées. Aucun timeout augmenté.
- Préservés dans le même montage : Lot7 média 27/27, Journey référence 20/20 vérifiés sur f950de9, code concerné non modifié entre bases; tests uniquement, rapports identifiant précisément le SHA de mesure.

## Suite

Qualifier le SHA groupé par CI, recevoir le résultat réel utilisateur sur sa base (sans relancer seed ni modifier le moteur). Les autres domaines des lots 2–8 restent à mesurer et corriger, notamment projections, écritures et concurrence, Drift et synchronisation, budgets aux volumes 100–1000 et collecte de métriques. Ne pas traiter les hypothèses statiques du rapport Now comme des N+1 mesurés. Pas de fusion main, déploiement, nouvelle distribution publique ni modification DB. Pillow et les autres gates de sécurité, migration et recette physique restent indépendants et bloquants selon le contrat.
