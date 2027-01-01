# Carte : isolation des projections et continuité (SP-DEC-07 / A17-A18)

Les mécanismes de visite étaient déjà indexés par repository et empreinte de requête, mais les StreamBuilders et l'instance de la carte ne distinguaient pas deux repositories à empreinte identique. Le choix d'un détail en vol relisait parfois le repository dynamique après une attente. La clarification d'un lieu n'était pas rattachée à son contexte d'ouverture.

La correction conserve la mémoire de viewport par repository/empreinte existante, réinitialise l'instance de présentation lors d'un véritable changement de contexte, et rattache les retours de carte, sélection, détail réutilisé ou acquis, recherche géographique et sauvegarde au repository/query d'origine. Un refus owner retire la représentation sans assimiler absence réseau et absence d'opportunités. Aucun nouveau point GPS ni droit, aucun changement des sélecteurs, des filtres, du serveur ou des règles de navigation. Les questions distinctes de qualité visuelle, représentation des clusters, géocodage réel et GPS physique ne sont pas clôturées.

Test préparé: même requête, deux Profiles, rétention de viewport légitime dans A, retrait immédiat dans B, refus d'un callback tardif et d'un détail en vol, arrivée B et invalidation owner. Runtime Flutter, analyse, format et carte/GPS Samsung non exécutés côté agent.

## Qualification réelle ciblée, 1er janvier 2027

Source `590e6cbd7c9517294e02265ae276be949337faeb`, arbre `1458b9c12808a7685ab9b90caa49dce6d7a01063`. Format des deux fichiers, accolades et contrôle mounted explicite conservant la garde de contexte.

Flutter : 78/78 sur neuf suites (discovery_map_scope, mature, compact_spatial, map_place_search, map_interaction, map_clusters, map_pin_counts, search_keyboard, search_layout). Analyse des deux fichiers sans problème. Journal SHA256 `d1a8207ec76831477becbd0135f8a6d07c4fc1df025ce4a7b742353cc1c792c3`. Même empreinte A/B, donnée précédente immédiatement retirée, viewport contextuel, callback tardif et invalidation owner testés. Aucun GPS, backend ou sélecteur métier modifié.

SP-DEC-07 reste partielle : carte, géocodage/gestes, contraste et rôles réels, Samsung et Web physiques restent à vérifier. La correction de scope n'atteste pas toutes les anomalies A17/A18 ou autres ID.
