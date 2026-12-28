# Q06 — R06 Platform et R10 connexions non intelligentes

Base exacte : `2d2fecdb525e83765f0531de0024730f186572ef` (palier 10). Tranche ciblée, sans nouveau développement. Références : matrices de recette du 28 décembre, `docs/ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md`, `docs/architecture/platform-operator-checkpoints.md`, `docs/architecture/z16-interoperability-consumable-contracts.md`. Les contrôles de push/Access local-first déjà documentés ne sont pas refaits ici.

## Scénarios effectivement exécutés

Django/SQLite, environnement synthétique isolé (273 migrations préexistantes, zéro utilisateur/organisation avant tests, integrity_check ok), aucune clé de fournisseur réel. `scenarios-methods.txt` liste les méthodes constatées. 26/26 réussissent, aucun skip, 3,180 s ; contrôle Django sans erreur, aucune migration à appliquer.

- 9 tests Platform Web/API : redirection/ refus anonyme, is_staff seul insuffisant, modules canoniques et no-store, curateur limité (aucun accès aux opérations), investigation bornée, décision Space avec motif/confirmation/état frais, décision Event et refus du stale, refus POST après révocation, fusion Opportunity autorisée et refus de révision périmée. Ce sont des actions de domaine réelles sur fixtures, pas des appels au fournisseur.
- 7 tests intégrations C6 : séparation Profile/Space/Platform, aucune autorité financière globale dérivée d'un Space, aucun accès financier par équipe ou mandat Platform à un Space, séparation des enregistrements push entre Profiles, révocation Web et refus CSRF/IDOR, absence de capacité PSP fictive. FCM explicitement désactivé dans ce harness ; paiement sandbox simulé, aucune transaction réelle.
- 4 tests registre d'action M7 : autorité préalable, connexion préalable, handler seulement après contrôles, refus après désactivation.
- 6 tests webhooks/extensions M7 : signature et replay, timestamp périmé et signature invalide, payload minimal, rejet destinations locales/privées/credentials dans URL, extension uniquement sur surfaces allowlistées, refus action non listée ou surface privée. Ces tests du kernel utilisent des handlers/transports de test, et ne démontrent pas une installation tierce réelle.

Reproduction : Django runner `manage.py test --keepdb --verbosity=2` sur les 26 labels listés dans la preuve, avec `DJANGO_ENV=test`, settings de test SQLite isolées et aucun secret réel. Aucun changement code ou test. Les avertissements HTTP 403/404 et 409 observés sont les refus attendus des assertions ; absence de collectstatic dans le harness ne certifie pas rendu graphique.

## Verdict par contrat

| Écart | Verdict |
|---|---|
| R06 administration | La capacité Web/desktop est le contrat explicite, distinct de Django Admin et du Space. Opérateur humain et Mandate/Permission, aucune autorité métier implicite. Raccordements et neuf scénarios vérifiés ; aucune nouvelle surface Flutter Platform justifiée. Ce contrôle ne qualifie pas toutes les files Trust/Subscriptions/Recognition ni tous les viewports. |
| R10 connexions non IA | API/projections C6 et primitives M7 vérifiées pour ces scénarios. Aucune connexion inventée, aucun endpoint/provider factice. Les intégrations propriétaires push, payment et les configurations conditionnelles restent distinctes. Une liste M7 vide sans installation est valide. Les contrôles de santé historiques C8 intelligence (clé synthétique/setup) ne sont pas des reliquats fonctionnels de cette phase. |
| R10 mobile/configuration | La source `mobile/config/{dev,beta,prod}.json` montre App Links désactivés et host/scheme vides ; `mobile/README.md` confirme aucun host iOS. Activation liens OS, registration FCM et livraison sur appareil, PSP externe, OAuth et installations externes demeurent des qualifications de configuration/fournisseur/appareil si autorisées, non confirmées ici. Ne pas activer de fournisseur ou de signature inventée. La requalification Flutter local-first/push précédemment intégrée est conservée. |

**Décision :** aucun nouveau défaut fonctionnel démontré dans cette tranche ; conserver le code et les tests. Qualification limitée aux résultats décrits, pas de certification complète. Pas de push, pas de déploiement, pas de donnée réelle, aucune intelligence intégrée.
