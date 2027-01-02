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

## 30 décembre 2026 — Préparation d'une disposition individuelle Topics

Arbitrage de la direction : conserver les dispositions composables selon les objets, ne pas décider à la place du titulaire lorsqu'un choix est légitime. Le présent raccordement ne met en œuvre que la proposition concernant un centre d'intérêt non public du compte source actif. Il ne tranche ni la continuité d'identité, ni le transfert, ni la collision de la cible, ni la conservation finale.

- L'écran Web existant de préparation, après contrôle de tous les consentements actuels et du périmètre des comptes mémorisés, présente au seul compte source ses intérêts non publics et les dispositions provisoires : ne pas proposer leur transfert, ou proposer un rattachement privé à vérifier. La destination, un autre compte source et un tiers n'obtiennent ni les libellés, UUID, choix ou nombres de ces propositions. L'API/Flutter sont inchangées.
- L'observation est spécifique à l'intérêt, au propriétaire, à la demande, à la composition et au consentement horodaté de chaque participant, ainsi qu'à la révision Topics et aux politiques de visibilité applicables. Le jeton HMAC versionné de soumission inclut aussi la dernière proposition. Une soumission obsolète ne remplace pas silencieusement la proposition courante. Une soumission identique à la proposition actuelle avec jeton courant est sans mutation.
- L'évaluation de visibilité utilise le résolveur canonique `ProfileVisibilityResolver`, et non le seul indicateur `is_public`. Les changements effectifs de visibilité héritée et les changements d'audience avancent la révision, y compris A→B→A. Les modifications sans effet préservent la révision. Le calcul n'est pas une certification de transfert : les règles propriétaires et la concurrence globale devront être revérifiées au plan final.
- `AccountMergeInterestChoice`, migration additive 0016, conserve les propositions successives (séquence monotone avec contrainte unique, FK PROTECT vers le participant), UUID typé de l'intérêt, empreinte HMAC et disposition. Aucun libellé privé, copie du patrimoine ou secret d'authentification n'est persisté. L'UUID n'est pas une FK vers l'intérêt : suppression/recréation d'une déclaration ne réécrit pas le choix historique et celui-ci ne confère aucun accès. Les services de préparation n'exposent pas de mise à jour ou suppression d'une proposition passée. Cette garantie applicative ne constitue pas une protection contre un administrateur DB.
- Le registre d'introspection vérifié après ajout du modèle indique 371 modèles, 316 références directes et 97 champs JSON/génériques indirects, aucune classification inconnue/obsolète. Le nouveau UUID typé de l'intérêt est explicitement recensé ici dans le patrimoine Q07 ; il n'est pas inclus par construction dans les 97 champs JSON/génériques. Pas de réécriture globale.

Restent indispensables : propriétaire Topics pour l'autorisation de rattachement et la résolution de collisions, preuves de même titulaire et consentements finaux versionnés, contrôle des autres familles propriétaires, traitement des références indirectes, verrouillage et réconciliation finale. La disposition « proposer un rattachement privé » n'accorde aucun accès, n'altère aucun Topic et n'autorise pas un transfert. Le plan interne v1 existant est encore consultatif et n'est pas complété par un exécuteur ou un plan final ; l'orchestration future devra intégrer les propositions encore actuelles. Les arbitrages concernant OpenTo, autres déclarations et patrimoine ne sont pas résolus par cette tranche.

Preuves de régression : sur le HEAD de référence exact `5ef95cfbd95fab069ed0dd5142520cc40c909f20`, deux sondes SQLite indépendantes échouent effectivement sur les révisions A→B→A (intérêt et politique d'audience). Voir [sondes](../preuves/q07-interests-2026-12-30/baseline-revision-probe.py.txt) et [sortie](../preuves/q07-interests-2026-12-30/baseline-revisions.txt). Le test candidat plus complet contrôle en outre l'obsolescence effective des propositions, les consentements, le périmètre et les absences de mutation.

La demande de proposition est un POST protégé par CSRF, identité active et contrôle du navigateur mémorisé. Elle bénéficie d'une enveloppe distincte (60/minute, avec les identités de limitation existantes), sans augmenter les 10 tentatives horaires de préparation authentifiée par mot de passe ni modifier la possibilité d'arrêt. Une tentative de mot de passe échouée ne doit pas empêcher une proposition déjà autorisée par des consentements valides. Le nouveau scénario reproduit 10 refus d'authentification suivis d'un 429, puis une proposition sans mot de passe valablement enregistrée.

### Qualification locale de cette tranche

Environnement isolé : Python 3.12, dépendances de `requirements.txt` existant (Django 5.2.20), PostgreSQL 16.2 local avec l'extension officielle `pg_trgm` 1.6 compilée depuis les sources correspondantes, SQLite local. Aucun secret ni donnée réelle, aucune API externe d'exploitation. La migration additive 0016 a été effectivement appliquée dans les bases synthétiques ; contrôle du registre et absence de dérive de migrations dans [registre-et-migrations.txt](../preuves/q07-interests-2026-12-30/registre-et-migrations.txt).

Les deux exécutions finales couvrent les mêmes onze modules :

```text
python manage.py test accounts.test_account_merge_interest_choices accounts.test_account_merge_consents accounts.test_account_merge_preparation accounts.test_account_merge_plan accounts.test_account_merge_preflight accounts.test_account_merge_inventory accounts.test_account_merge_indirect accounts.test_profile_visibility accounts.test_passport_visibility_integration topics.tests topics.test_passport_initial_disclosure
```

- [SQLite](../preuves/q07-interests-2026-12-30/sqlite-final.txt) : **88/88 exécutés réussis**, 89 tests nominaux, 1 cas de verrouillage concurrent explicitement réservé à PostgreSQL et ignoré. Exécution finale depuis le schéma SQLite synthétique effectivement migré, conservé entre passages.
- [PostgreSQL](../preuves/q07-interests-2026-12-30/pg-final.txt) : **89/89 réussis**, aucun ignoré, base synthétique fraîche intégralement migrée puis détruite. Deux soumissions concurrentes portant le même jeton : une seule proposition émise, l'autre devenue obsolète. Pas d'autorisation implicite ni de transfert de droit.
- Les essais intermédiaires positifs et négatifs sont conservés : absence initiale de pg_trgm (arrêt avant tests, remédié dans l'environnement seulement), fixture CSRF utilisant initialement le nom générique au lieu du nom Makolo (62 tests nominaux avec une erreur de fixture), réexécution PG 88/88, puis réutilisation d'une base dont le flush d'un TransactionTestCase avait retiré les rôles système amorcés par les migrations (8 erreurs de fixture, aucune règle métier affaiblie pour les effacer). Le dernier passage PostgreSQL sur base fraîche et la convention existante serialized_rollback lèvent ce problème de qualification de la tranche.
- Ce sont des preuves locales ciblées, pas le résultat des CI de GitHub ni une qualification complète de Q07. Aucun déploiement, aucune fusion réelle, aucun déclassement des portes de sécurité. L'implémentation finale multicomptes reste indisponible.

Le raccordement des responsabilités Groups et Espace est documenté dans [OWNERSHIP-CONTINUITY-REVIEW.md](OWNERSHIP-CONTINUITY-REVIEW.md#30-décembre-2026--raccordement-propriétaire-source-et-vérification-des-garde-fous). Il s'agit d'une consultation privée et d'un handoff vers les propriétaires existants, non d'une disposition de continuité acquise ou d'un transfert exécuté par Accounts.

## Examen de préparation v2 (30/12/2026)

La troisième tranche Q07 est exposée dans [IDENTITY-SECURITY-REVIEW-V2.md](IDENTITY-SECURITY-REVIEW-V2.md). Elle fait progresser la qualification des consentements et l'examen de préparation versionné, sans transformer les preuves de contrôle de comptes ou les vérifications individuelles de Trust en preuve d'identité commune. Le plan v2 conserve une empreinte opaque des consentements et observations propriétaires utiles ; l'examen par la destination est durable et idempotent, sans confirmation finale ni contenu privé transféré. Les autres blocages demeurent. Voir les résultats et limites dans le document dédié.

Le traitement borné des événements propriétaires de liaison/récupération à génération monotone est documenté dans [SECURITY-EPOCH-OWNER.md](SECURITY-EPOCH-OWNER.md). Les consentements de préparation HMAC v3 nécessitent une preuve courante de cette nouvelle portée. Le checkpoint demeure une observation versionnée non exécutable ; aucun passage automatique à une confirmation définitive.

## Conservation Credential — plan v3

Le [raccordement Trust](CREDENTIAL-PRESERVATION-V3.md) ajoute quatre références Credential immuables, une observation opaque de son cycle de vie et une qualification du verrou propriétaire PostgreSQL. Aucun rattachement du Credential à la cible ni identité commune n'est inféré. Les checkpoints v2 restent historiques; le plan v3 demeure partiel et non exécutable.

## Conservation F3 — plan v4

Le [raccordement économique F3](FINANCIAL-ORIGINALS-V4.md) ajoute uniquement la référence bénéficiaire Profile originale d'une FinancialAllocationLine immuable. Il ne crée ni obligation, ni paiement, ni règlement, ni transfert d'autorité ou de position financière. L'identité commune et toutes les dispositions économiques actives demeurent réservées. Les checkpoints précédents restent historiques; le plan v4 demeure advisory et non exécutable.
