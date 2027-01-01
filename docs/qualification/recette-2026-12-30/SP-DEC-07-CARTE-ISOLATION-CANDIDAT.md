# Carte : isolation des projections et continuité (SP-DEC-07 / A17-A18)

Les mécanismes de visite étaient déjà indexés par repository et empreinte de requête, mais les StreamBuilders et l'instance de la carte ne distinguaient pas deux repositories à empreinte identique. Le choix d'un détail en vol relisait parfois le repository dynamique après une attente. La clarification d'un lieu n'était pas rattachée à son contexte d'ouverture.

La correction conserve la mémoire de viewport par repository/empreinte existante, réinitialise l'instance de présentation lors d'un véritable changement de contexte, et rattache les retours de carte, sélection, détail réutilisé ou acquis, recherche géographique et sauvegarde au repository/query d'origine. Un refus owner retire la représentation sans assimiler absence réseau et absence d'opportunités. Aucun nouveau point GPS ni droit, aucun changement des sélecteurs, des filtres, du serveur ou des règles de navigation. Les questions distinctes de qualité visuelle, représentation des clusters, géocodage réel et GPS physique ne sont pas clôturées.

Test préparé: même requête, deux Profiles, rétention de viewport légitime dans A, retrait immédiat dans B, refus d'un callback tardif et d'un détail en vol, arrivée B et invalidation owner. Runtime Flutter, analyse, format et carte/GPS Samsung non exécutés côté agent.
