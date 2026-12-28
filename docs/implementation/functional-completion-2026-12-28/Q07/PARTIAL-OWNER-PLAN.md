# Q07 — Première ébauche de plan versionné, sans mutation (I3/I4)

Base applicative ba6ad577803e481878fea1d2ae5f4600af4adacd. Les 316 relations directes et 97 champs indirects candidats, le préflight v4 et les deux revues précédentes ne sont pas remplacés. Un nombre de références nul ne clôt pas une politique.

Le contrat account-identity-consolidation.md exige la conservation des originaux émis et des références historiques, le respect des autorités propriétaires et la primauté du compte conservé seulement sur des choix personnels compatibles. Ces décisions permettent les dispositions **strictement non mutantes** suivantes :

| Owner et relation précise | Preuve d'invariant | Conséquence dans l'ébauche |
|---|---|---|
| Groups / GroupSnapshot.created_by | groups/models.py : save refuse la modification d'un snapshot existant ; create_snapshot conserve l'auteur d'origine | conserver la référence originale ; ne pas remplacer par l'UUID cible |
| Groups / GroupSnapshotMember.profile | groups/models.py : save et delete direct refusent toute réécriture/suppression individuelle ; FK PROTECT | conserver identité d'origine du membre historique ; ne pas dédupliquer |
| Sharing / PassportSnapshot.profile | sharing/models.py : save interdit modification du sujet et du contenu émis ; révocation séparée via passport_documents | préserver sujet, historique et intégrité du document ; aucun nouveau partage ni réémission |
| Discovery, Opportunities, Topics / les quatre déclarations personnelles déjà examinées | préflight v3 : clé métier exacte, absence de discordance des indicateurs explicites et absence de doublon interne | maintenir la ligne **déjà existante** de la cible inchangée ; l'accès courant et le sort des lignes sources restent non décidés |

Le plan n'interprète pas toutes les catégories candidates « historical » comme des adaptateurs de transfert. Il ne déduit pas le maintien des autorisations à partir d'une ancienne preuve ni d'un favori. Il conserve la destination déjà choisie et source désactivation interdite.

## Mise en œuvre

`accounts.merge_plan.build_merge_dry_run_plan` utilise le préflight v4 et ses contrôles de consentement, ouvert, éligible et actuel. Seule la cible est autorisée à demander cette préparation. Le plan interne comporte version de schéma, empreinte de l'observation, dispositions exactes limitées et motifs de blocage ; aucune ligne de mutation, aucune confirmation finale, aucun exécuteur. Les projections historiques sont capées à 256 références par relation ; tout dépassement est un blocage, jamais un état complet. Les UUID, détails et comptages ne sont pas envoyés à un client. L'empreinte ne couvre pas tous les contenus ni les changements concurrents des propriétaires : ce n'est ni un jeton d'exécution ni une confirmation finale.

Web, Compte et sécurité > Préparer une fusion de comptes : la cible peut demander explicitement, après consentements courants et vérification du même périmètre mémorisé, un examen des conséquences. CSRF, identité active et limitation d'essais du flux existant. Le résultat visible est uniquement une confirmation de l'évaluation partielle et des invariants, sans révélation de patrimoine, références, identités inconnues ou nombre de collisions. Pas de sauvegarde d'un plan privé via formulaire. Les autres participants conservent la consultation des consentements et le droit de retrait. L'API et Flutter demeurent les projections du consentement/arrêt existantes ; aucune exécution mobile n'est introduite.

## Limites et décision

- Pour les quatre déclarations personnelles, le maintien de la ligne cible compatible est un invariant ; abandon, transfert ou conservation future des lignes sources n'est pas tranché. Les conflits de visibilité / consentement restent non résolus. L'accès à l'objet sauvegardé n'est pas inféré.
- Toutes les autres politiques de transfert, autorité, données privées, obligations et actifs économiques, identifiants/contacts, sécurité, alias, références indirectes et réconciliation restent bloquantes. Il n'y a ni décision multicomptes finale ni effacement de source. Aucun traitement d'exécution n'est autorisé sur ce plan.
- La véritable progression exige des contrats propriétaires précisant la disposition, les droits et validations indépendantes, puis plan définitif avec empreintes complètes, consentements de conséquence, concurrence/rollback, historique et réconciliation. Les seuils de sécurité proposés ne sont pas arbitrairement activés.

Reproduction : environnement local synthétique isolé. `python manage.py test accounts.test_account_merge_plan accounts.test_account_merge_preparation accounts.test_account_merge_preflight`. Les tests ciblés utilisent les vrais services owners Groups/Sharing, des conflits Topics et la route Web réelle ; aucune donnée réelle ni fusion véritable.
