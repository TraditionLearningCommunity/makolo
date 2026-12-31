# Now — complément du lot A : Dossier collectif et frontière des Conversations représentées

Référence intégrée examinée : `eae9fc3dc3ae552d86c8964def9ffceafafea9e8`. Ce complément ne remplace ni le registre de recette ni les preuves précédentes du lot A. Le périmètre Space demeure partiel.

## Dossier : situation d'attention collective démontrable

Sources propriétaires :

- `docs/architecture/ux-now.md` : conditions d'admission et confidentialité préalable à la composition.
- `docs/ux/Makolo_Contrat_Space_Now_et_Decouvrir_Gele_2026-10-06.md` : « dossier bloqué » pour le Service Provider.
- `objectives/readiness.py` : `_collective_status`, blocage d'une dépendance active non satisfaite ; `objectives/services.py` : `dependency_is_satisfied`, satisfaction par Journey requis FULFILLED, et `can_view_dossier`.
- `objectives/selectors.py` : `dossiers_for_profile`, `visible_linked_journeys` ; `objectives/api_views.py` : détail Dossier, contexte et sélecteur propriétaire ; `objectives/context.py` : suffixe du contexte d'action ; `authorization/selectors.py` : mandats courants, droits directs et héritage des droits Activity.

Le nouveau producteur `objectives/space_now_attention.py` ne réinterprète pas Readiness. Il n'admet qu'un Dossier ACTIVE détenu par l'Espace actif, pour lequel existe une dépendance ACTIVE entre deux liens actifs du Dossier, liés à des Journey d'Activities de cet Espace, et non satisfaite selon le propriétaire. `SPACE_MANAGE` et `SPACE_ACTIVITIES_VIEW` directs courants sont nécessaires pour cette voie volontairement étroite ; une perspective `mandate:<id>` doit détenir ces deux droits elle-même. Aucune extension de rôle, aucune inférence de visibilité à partir d'un simple lien collectif ou d'une permission Activity isolée. Avant composition, le producteur vérifie `can_view_dossier`, restreint aux liens de `visible_linked_journeys` et appelle `dependency_is_satisfied`. Les dépendances hors Espace, personnelles ou non visibles ne sont pas projetées par cette voie.

La requête de présélection via EXISTS est bornée par la fenêtre existante `space_dossier` de SourceAcquisition ; un seul fait qualifiant par Dossier est lu pour produire une situation. La situation n'expose ni noms ni identifiants des Journey, ni bénéficiaires, ni décomptes de dépendances, ni graphe privé. Elle n'invente pas un tour d'action, une autorisation ou une solution. Le lien propriétaire est `objectives:dossier-detail` avec `?context=space&space=<slug>` ; le type `dossier` et l'identifiant de destination existants sont conservés. Il s'agit d'une lecture uniquement, aucune mutation business.

Limite : ce sous-ensemble ne constitue pas une couverture de tous les Dossiers collectifs, des dépendances intercontextes, des perspectives de droits plus étroits ou des autres sources du Space. Les informations inconnues/conflits de visibilité ne sont pas transformés en calme ou en preuve d'exhaustivité. Pas de modification Flutter.

## Conversations : sujet représenté non déductible

Sources : `conversations/audience_models.py` (règles d'audience sur Profiles explicites, groupes, managers, participants, etc.), `conversations/point_services.py` (`point_expected_from`, `submit_point_response`), `conversations/point_interactions.py`, `conversations/attention.py` (attention et `my_response` personnels).

La capacité de contribuer au nom d'un Espace est distincte d'une attente placée sur cet Espace. L'audience d'action considère des personnes ; `point_expected_from` détermine une obligation/attente sur un Profile. La réponse peut avoir une identité représentée distincte (`represented_space`) lorsqu'elle est autorisée ; elle n'établit aucune attente collective. Le simple rattachement d'une Conversation à un Espace, l'existence d'une audience de membres/mandataires, d'un auteur représenté ou l'absence de réponse représentée ne suffisent donc pas à produire une situation Space Now. L'observation synthétique testée confirme que répondre au nom de l'Espace ne supprime pas l'attente personnelle indépendante ; la réponse personnelle la résout. Aucun nouveau signal ou comportement de Conversation introduit.

**Frontière à préciser par le propriétaire** avant une couverture représentée exhaustive : moyen d'exprimer explicitement le sujet attendu Profile ou Space, portée d'une réponse collective unique versus réponses individuelles, autorité et modalités de représentation, règles d'accusé de réception/formulaire/achèvement/clôture dans ces perspectives. Rien ne doit être déduit du droit de lire ou de publier. Cette réserve concerne les Points représentés, non les Points personnels déjà intégrés.

## Qualification exécutée

Isolée sur Python 3.12 / Django 5.2.20 et SQLite à partir du schéma courant des modèles, sans exécuter la chaîne de migrations historiques ; les migrations de données propriétaires d'Authorization ont été exécutées pour les rôles canoniques. Données synthétiques, services propriétaires et endpoints réels. Cmd de test : DiscoverRunner avec MIGRATION_MODULES désactivé pour le schéma courant, puis RunPython des migrations d'Authorization dans setup_databases ; suites `objectives.test_space_now_attention` et `conversations.test_space_now_subject_boundary`.

Résultat : **5/5 PASS**, 10,337 s, System check : 0 anomalie. Cas : blocage réel + lien propriétaire Web/API et sortie après fulfillment; exclusion de liens cachés/personnels/étrangers et du DRAFT; perspective sélectionnée, retrait d'un mandat courant et refus du détail; 14 Dossiers traversés sans doublon au-delà de la première fenêtre d'acquisition; frontière réponse représentée/personnelle observée. Les 404 de contextes refusés sont attendus. Pas de qualification PostgreSQL, historique des migrations, CI, navigateur physique, ni changement de base réelle dans ce lot. Aucun développement Profile, Flutter ou Platform, aucune nouvelle dépendance ni migration, aucune fusion/déploiement.

Les critères de validation pour une livraison intégrée restent ceux du programme existant : non-régression globale, qualification des propriétaires, couverture réellement attestée et recette sur appareils lorsque pertinente. Ce complément réduit une réserve, mais ne clôt pas la qualification fonctionnelle exhaustive de Now Space.
