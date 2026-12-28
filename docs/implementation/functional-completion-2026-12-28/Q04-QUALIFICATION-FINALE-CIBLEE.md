# Q04/R11 — Dernière qualification ciblée du parcours déterministe

Base locale p10 : `2d2fecdb525e83765f0531de0024730f186572ef`. Références : matrice initiale R11/MOB-02/MOB-12, `Q04-DISCOVERY.md`, `Q04-REQUALIFICATION.md`, `Q04-CONDITION-CONTINUITY.md`, `Q04-OBTENTION-PREPARATION.md`, `Q04-FUNDING-PREPARATION.md`, `Q04-EVENT-WAITLIST.md`, `Q06-WAITLIST-DECISION.md`, `Q08-PREPARATION.md`, `Q08-DECOUVRIR-QUALIFICATION-BORNEE.md` et `Q08-EN-COURS-WEB.md`.

## Stage07

Le scénario d'enregistrement d'une Opportunity échouait avant l'action utilisateur à cause d'une donnée de fixture obligatoire absente : `OpportunityRevision.timezone`. Le modèle exige un fuseau valide et `create_opportunity_revision` donne `Africa/Lubumbashi` par défaut. La fixture renseigne cette valeur, sans modifier le modèle, les assertions de sauvegarde/rejeu/retrait, le propriétaire ni la règle de publication. Stage07 : **7/7**.

## Chaînes examinées et résultats consolidés

| Chaîne du besoin | Acquis et contrôle |
|---|---|
| Recherche/lecture de possibilités connues | Découvrir, comparaison des modalités, recherche textuelle, filtres et contexte Space, deux contrôles qui interdisent un appel fournisseur depuis une recherche normale/filtrée. Si la donnée manque, ne pas créer de fait. |
| Condition publiée → démarche personnelle → preuve | La révision et la condition exactes sont publiées, l'Assessment correspond à la démarche du bénéficiaire ; reprise exacte N2 → owner, soumission réelle et idempotente, pas de satisfaction automatique de l'exigence. Révision ancienne, autre bénéficiaire, invité et Space refusés pour cette action personnelle. |
| Ressource → réutilisation contrôlée → preuve | Politique explicite et type de document/preuve exacts ; confirmation sensible, fraîcheur, révocation, version, sujet et droits vérifiés. L'existence ou la consultation d'un document ne satisfait pas une exigence; préparation et assessment restent distincts. Les anciennes erreurs de streaming Preparation avaient déjà été résolues au palier 03. |
| Assessment → Readiness → accomplissement | État exact dérivé des exigences, absence de mutation par lecture ; le service refuse l'accomplissement si les exigences obligatoires ne sont pas satisfaites. L'opérateur habilité peut les qualifier ; la progression owner est alors autorisée. Un frais déclaré ne déclenche pas fictivement un paiement. Dossier collectif : dépendance non visible n'ouvre ni identité ni action. |
| Possibilité → propriétaire spécialisé | Service, Obtention, Funding et Event conservent leurs gestes déterministes propres, sans nouveau Journey artificiel. Les rapports antérieurs couvrent les continuations Web et Flutter, refus et paiements non réalisés. |
| Droits d'accès | Les parcours réellement qualifiés de registration/reservation/invitation peuvent émettre un Access sans commande ou paiement lorsque leur contrat le permet. Les attributions manuelles respectent autorité, capacité, occurrence et historique de révocation. Readiness, preuve, paiement et Access ne sont pas interchangeables; aucun score ni conséquence universelle n'est inventé. |
| Reprise de contexte | Discovery → Journey owner déjà engagée, maintenant/En cours, save/share public et état de liste d'attente requalifiés. Toute action doit porter une capacité publiée et des droits actuels. |

## Exécution effective p10

SQLite synthétique isolé, schéma migré réutilisé, catalogue de permissions conservé. Deux commandes exécutées, **142/142 méthodes réussies au total** (111 + 31), sans fournisseur externe :

1. 111 : `discovery.api.test_stage07_watch_save`, `test_opportunity_completion`, `test_contextual_detail`, `test_space_context_acquisition`, `test_personal_primary_actions`, deux méthodes C5 de non-appel fournisseur ; `requirements.test_q4_trusted_reuse_policy`, `preparation.test_r1_prepared_start`, `test_r2_contextual_actions`, `test_stage6_bulk_resource_gate`, `objectives.test_d4_readiness`, `access.tests.FreeJourneyAccessTests`, `access.test_manual_grants`.
2. 31 : `services.test_task32_opportunities.ServiceOpportunityRequirementTests`, `services.test_task34a_requirements.ServiceHorizontalRequirementTests`, `services.test_q4_trusted_reuse.TrustedReuseQ4Tests`.

Ces comptages sont des exécutions de tests ciblés sur la révision p10, non une certification de toutes les combinaisons ni une nouvelle recette globale. Les preuves Chromium et Flutter des rapports antérieurs restent liées à leurs versions et scénarios.

## Verdict et limites résiduelles

Aucune insuffisance substantielle supplémentaire justifiant un chantier de programmation dans **les chaînes déterministes examinées** n'a été identifiée lors de ce réexamen. Pas de nouveau propriétaire, algorithme ou route à inventer. Le besoin d'une chaîne réellement exploitable est couvert par les gestes démontrés et par les règles d'autorité; chaque action extérieure à Makolo conserve sa frontière (les instructions publiées ne valent pas accomplissement externe). Les offres d'accompagnement N2 sont bornées aux 20 premières options admises. Le catalogue Web complet conserve le contexte Opportunity ; Flutter présente un message d'autres services à rechercher dans Découvrir, et le démarrage Service permet de choisir l'Opportunity. Il n'existe pas, dans ce lot, un catalogue contextuel natif exhaustif supplémentaire. Ne pas prétendre une parité d'inventaire/ergonomie supérieure à celle réellement implémentée.

Restent à qualifier sur environnement réel : Android/iOS, carte native et capteurs, les reprises contextuelles et hors ligne sur appareil (MOB-02/MOB-12), les services/acteurs et volumes réels ; diverses intégrations externes demeurent conditionnelles. La permission de mutation et les coûts/conditions du propriétaire ne sont pas calculés depuis un score. Mayele, Molongo, Observateur, LLM, rapprochements intelligents et pertinence avancée sont intentionnellement reportés et ne constituent pas une lacune bloquante de cette phase.

Aucune modification applicative, migration, donnée réelle, paiement, dépense ou déploiement. Le seul delta code est la fixture timezone, avec rapport. Les chantiers antérieurs ne sont pas recommencés.
