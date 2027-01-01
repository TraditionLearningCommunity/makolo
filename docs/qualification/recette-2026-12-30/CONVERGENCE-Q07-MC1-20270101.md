# Convergence Q07 / M10 et MC-1 (1er janvier 2027)

Intégration source détachée dans le programme #522. Aucune modification de ref, de données réelles, de migration ou de déploiement.

## Parents et intégrité

Parent commun `66cb01c33e128ba36973a7f53906aaea440c37f9`.

- Convergence MC-1 dates, recherche Métier et mentions : `011d182c0bca0fb844753d50ff54e158b316748f`, arbre `5eeb791ca908115ad37766c0ae102101cb1da170`, +2/0 par rapport au parent commun, 22 fichiers modifiés. [Preuve précédente](CONVERGENCE-MC1-DATES-RECHERCHE-MENTIONS.md).
- Q07/M10 : `c6e96f154277fa5614165ce5724ce182d152ab96`, arbre `6d8f545440ba1899cc2c0064e9f7635327546522`, +2/0, six fichiers modifiés. [Qualification cinq portes](../../implementation/functional-completion-2026-12-28/Q07/QUALIFICATION-CINQ-PORTES-20261231.md).

Intersection exacte des ensembles de fichiers modifiés : **vide**. Les six blobs du parent Q07 ont été récupérés de GitHub par SHA exact (les SHA locaux correspondent aux six objets distants) et intégrés dans l'arbre de MC-1 sans réécriture des autres objets. Les matrices Q07 actualisées sont prises de ce parent ; elles descendent de 66cb, lequel contient les précédentes mentions/recherche et leurs preuves. Les deux parents sont conservés, aucune annulation d'un chantier.

Le changement commun au runtime consiste en un paramètre optionnel `headers` sur `MakoloApiClient.postForSession`, transmettant ces en-têtes uniquement à la requête session-scoped existante. Les appelants dates, recherche et conversations sont vérifiés conjointement, en particulier le rejeu à référence identique et la protection des contextes/session. Aucun nouveau fait métier, nouveau droit ou exécuteur de fusion de comptes n'est introduit dans cette convergence. Les cinq portes de Q07 restent celles du contrat et de sa qualification ; une préparation n'est ni une confirmation finale ni une fusion.

## Vérifications

- Flutter : 97/97 PASS, 28 s sur onze suites : api_client_test, account_merge_preparation_screen_test, account_logout_scope_test, architecture_guard_test, session_recovery_test, space_occurrence_handoff_test, space_occurrence_drafts_screen_test, space_work_mt7_test, space_work_surface_test, space_mature_composition_test, conversation_exchange_stream_test. Les 47 essais du lot MC-1 ont été rejoués dans ce candidat. Analyse ciblée de 17 fichiers sans issue ; formatage canonique 17 fichiers, zéro changement.
- Serveur : cette convergence ne modifie aucun blob Python, modèle, migration, template, script ou CSS par rapport à 011d182. Ses preuves Django SQLite avec migrations complètes (54 tests : 52 réussis et deux tests PostgreSQL ignorés), OpenAPI, contrôle frontend et JS restent attachées à ce parent. Elles ne sont pas présentées comme des essais réexécutés sur ce merge.
- Les preuves Q07 antérieures sont conservées avec leur SHA, pas transférées en preuve de fusion réelle. CI intégrée, PostgreSQL concurrent, Web navigateur, Samsung et réception restent à qualifier selon les portes et périmètres correspondants. Pas de nouvelle qualification de production et aucun déploiement.
