# Q07 / R13 — arbitrage final de l'exécution

Base examinée : e5149c96f953321ddd5c7fcf5bf7f0eceece2ec3. Réexamen ciblé des dispositions déjà qualifiées dans ce dossier, des contrats Accounts et des services propriétaires ; aucun nouvel inventaire des 316 références et 97 champs indirects, aucun changement de règle métier. Les mécanismes d'intelligence ne sont pas concernés.

## Verdict

**Préparation partielle vérifiée ; exécution finale non autorisée ni disponible.** Le mandat permet d'implémenter les décisions existantes ; il ne permet pas d'inventer les décisions propriétaires manquantes. Une fusion synthétique qui contournerait ces décisions ne validerait pas le produit. Même une source sans patrimoine recensé nécessite la décision d'identité, le traitement des historiques et sessions, les consentements définitifs et les garanties de concurrence.

### Services existants : pourquoi ils ne constituent pas un exécuteur de fusion

| Service réel examiné | Ce qu'il décide effectivement | Ce qui ne peut pas en être déduit |
|---|---|---|
| `groups/services.py:transfer_personal_group_ownership` | Verrouille le groupe personnel actif, exige GROUP_OWNERSHIP_MANAGE, crée un mandat propriétaire pour la destination, révoque les mandats propriétaires de l'ancien propriétaire et modifie le propriétaire logique. | Le consentement Accounts de préparation ne sélectionne ni transfert ni archivage et n'autorise pas à créer un mandat. |
| `organizations/team_responsibilities.py:transfer_space_ownership` | Exige un Owner courant et une appartenance active de la destination ; attribue un mandat propriétaire et, selon le choix explicite, retire celui de l'acteur en conservant les autres responsabilités. | Une destination de fusion n'est pas automatiquement un collaborateur autorisé ; le transfert peut attribuer un nouveau pouvoir ou rôle administratif, non décidé par Accounts. |
| `access/legacy_bridge.py:transfer_access_beneficiary` | Lors du transfert actif autorisé, change le bénéficiaire et révoque/réémet les credentials ; traitement terminal limité à des sources historiques explicites. | La fusion d'identité ne constitue ni un ticket_transfer ni legacy_backfill ; aucun droit ni contrôle de bénéficiaire ne doit être contourné. |
| `accounts/services.py:delete_account`, `delete_account_with_email_confirmation`, `_delete_locked_account` | Parcours de suppression distinct avec contrôle de sécurité, contraintes de dernier propriétaire, politique de suppression/anonymisation et fichiers. | La clôture d'une source de fusion doit retenir les anciennes références et patrimoine légitime ; une suppression générale détruirait ou modifierait potentiellement ce que le contrat ordonne de préserver. |
| `groups/models.py`, `sharing/models.py`, décisions de `merge_plan.py` | Les originaux de GroupSnapshot, GroupSnapshotMember et PassportSnapshot doivent rester intègres ; la ligne déjà présente de la cible peut rester inchangée lorsqu'une déclaration exacte et compatible est détectée. | Ni suppression de la ligne source, ni normalisation de l'identité historique, ni transfert de preuve. Ces décisions sont déjà représentées sans mutation par le plan v1 ; aucune tranche de fusion supplémentaire n'en découle. |

### Arbitrages humains irréductibles, regroupés

Sources maîtresses : `docs/architecture/account-identity-consolidation.md`, notamment Invariants, Politique et exécution, Local-first et surfaces ; `docs/implementation/account-merge-owner-matrix.md` (I1–I8 et périmètres owners). Les détails déjà inventoriés sont dans [INDIRECT-REVIEW.md](INDIRECT-REVIEW.md), [PERSONAL-COLLISION-REVIEW.md](PERSONAL-COLLISION-REVIEW.md), [OWNERSHIP-CONTINUITY-REVIEW.md](OWNERSHIP-CONTINUITY-REVIEW.md), [PARTIAL-OWNER-PLAN.md](PARTIAL-OWNER-PLAN.md).

| Décision | Question à résoudre avant exécution |
|---|---|
| Identité et continuité de sécurité (Accounts + Sharing) | Quelles preuves supplémentaires et quels parcours MFA/passwordless, invitations inter-appareils et contrôles de risque deviennent exigibles pour la confirmation finale ? Quels contacts/email/phone et identifiants sociaux restent liés, comment traiter conflits et identifiants anciens, quelle durée de protection/réutilisation d'un username, quelles références perdurent et sous quelles formes ? Les durées 7/30/72h/7/90 proposées ne sont pas ratifiées. |
| Autorité et continuité des organisations (Authorization, Organizations, Groups, autres owners de portée) | Pour chaque mandat et restriction courant/expiré/révoqué, quelle politique parmi maintien sans extension, notification, validation indépendante, non-transfert ou décision de remplacement du titulaire ? Qui valide en cas de conflit, dernier propriétaire, groupes personnels et droits de parties tierces ? Ne jamais cumuler pouvoirs ni confondre personnes, groupes et autorité. |
| Patrimoine, confidentialité et déclarations personnelles (Personal Assets, Trust, Sharing, Conversations, Social, Discovery, Topics, Goals, Presentations, Space Assets) | Pour chaque objet, quelle disposition du contrôleur, sujet, auteur initial, historique, versions et références internes ; quelles divulgations et audiences restent interdites ? Sur doublons à clé exacte, qui décide du sort des sources et des conflits public/privé, actif/inactif, sollicitation/recherche ? Les quatre déclarations exactes ne nécessitent pas de nouvelle classification, mais leur suppression/rattachement nécessite une règle explicite. |
| Engagements, opérations et accès (Activity, Journey, Dossier, Project, Requirements, Forms, Access, Capacity, Placement, Scanner, Operations) | Quels bénéficiaires peuvent être représentés par la cible et sous quelles autorisations du métier ; comment conserver preuves, utilisations, exigences et historique ; quelles décisions nécessitent une validation indépendante et quelles capacités restent non transférables ? |
| Contrats économiques (Commerce, Payments, Finance, Funding, Partners, Subscriptions, Loyalty, Recognition, Promotions) | Quelle continuité légale/métier par actif, compte, couverture, entitlement, obligation, solde, financement, transaction, paiement, litige et destination financière ? Les historiques restent intègres ; ne jamais déplacer un solde, accumuler des avantages ou créer une nouvelle couverture par déduction. |
| Fermeture des références et effets transversaux (tous owners, Accounts orchestrateur) | Pour les 97 champs indirects déjà repérés et références hors registre, quel schéma ou propriétaire garantit la sémantique : identité historique, référence actuelle, données privées, fichier, index, cache, projection, événement ? Définir reconstruction, absence de rejeu d'événements et traitement des appareils absents. Pas de substitution globale. |

Une fois ces décisions ratifiées, les travaux techniques sont distincts : plan exhaustif versionné par objet, choix et confirmations multicomptes liés aux conséquences finales, validation indépendante là où exigée, transactions et verrouillage owner-backed, idempotence/rollback/reprise, révocation des sessions et intentions, preuve PostgreSQL concurrente, Web et Flutter natif qualifiés. Le plan actuel n'est pas une confirmation cryptographique exhaustive, ni une preuve de concordance concurrente des objets.

## Éléments déjà réalisables

- Consentement indépendant password-only de chacun, retrait, éligibilité et changement de contexte ; les comptes privilégiés, MFA et comptes non éligibles ne sont pas acceptés.
- Inventaire orienté, diagnostic des collisions exactes et dernière propriété, présimulation de dispositions de conservation strictement non mutantes.
- Consultation/arrêt de la préparation dans Web/API et Flutter ; l'examen des conséquences est actuellement une surface Web limitée à la cible, sans patrimoine inter-owner divulgué.
- Les anciens originaux et lignes compatibles conservent leur valeur ; aucune écriture métier ou nouvelle autorité n'est introduite par ces opérations. Les seules écritures du parcours sont les demandes/consentements/arrêts de préparation.

## Preuve de fermeture conservatoire

`accounts/merge_preflight.py` initialise inconditionnellement cinq bloqueurs :
`owner_transfer_policies`, `indirect_reference_closure`, `identity_and_security_policy`, `final_plan_confirmation`, `transactional_execution_and_reconciliation`. Ils subsistent même quand aucun objet transférable n'est constaté. Les éventuels risques concrets sont additionnés. Le rapport porte `execution_available=False`. `accounts/merge_plan.py` maintient `mutations=[]`, confirmation finale indisponible et désactivation source interdite. `accounts/merge_preparation.py` et l'API renvoient également `execution_available=False`. Le Web accepte uniquement create, consent, withdraw et review ; le POST d'exécution n'est pas une action offerte. Les clients n'exposent ni exécuteur ni résultat fictif.

Aucune modification du code produit n'est justifiée par ce réexamen. Un nouveau pseudo-adaptateur qui ne ferait que déplacer un UUID serait une régression de sécurité, non un progrès fonctionnel.

## Tests effectivement exécutés pour ce dernier contrôle

Sur copie locale exacte e5149c9, SQLite isolé copié d'une ancienne recette synthétique avec zéro compte vérifié avant les tests, email locmem, manifest de statiques déjà préparé :

```sh
python manage.py test accounts.test_account_merge_plan accounts.test_account_merge_preparation accounts.test_account_merge_preflight.AccountMergePreflightTests.test_all_consents_required_and_non_member_denied --keepdb --verbosity=2
```

**9/9 réussis en 16,649 s**, aucune migration à appliquer, aucun problème de contrôle Django. Tests réels du serveur et des endpoints Web/API de préparation : authentification et retrait, refus d'accès d'acteur externe, refus d'exécution via API (405), non-divulgation du patrimoine et du diagnostic, intégrité des originaux et des déclarations, refus avant consentements ou après retrait, limite de traitement, comptes toujours actifs. Les réponses 400/403/405 attendues sont des contrôles négatifs, pas des échecs de la suite. Pas de nouvelle exécution PostgreSQL/Android ni de fusion réelle ; la qualification de concurrence de l'exécuteur n'est pas possible puisqu'il n'existe pas.

Conclusion : ce lot de contre-vérification est clôturé. Q07 ne doit pas être déclaré achevé fonctionnellement. Le reliquat d'exécution est bloqué par les décisions énumérées et les travaux techniques qui en dépendent.

### Complément de direction du 30/12/2026 (mise en œuvre bornée)

Une disposition peut être automatiquement conservée lorsqu'elle est déductible, faire l'objet d'une notification, d'un choix du titulaire, d'un consentement de plusieurs parties, d'une validation tierce, d'une conservation historique, d'une transformation autorisée par le propriétaire, d'une suspension ou d'un refus. Ces classes se composent ; aucune validation obligatoire n'est remplacée par une notification. La tranche personnelle Topics décrite dans [PARTIAL-OWNER-PLAN.md](PARTIAL-OWNER-PLAN.md#30-décembre-2026--préparation-dune-disposition-individuelle-topics) est une proposition du titulaire, sans mutation métier. Toutes les autres portes de qualification et règles propriétaires subsistent.

L'examen du 30/12/2026 distingue désormais explicitement la preuve de contrôle et de préparation, les vérifications individuelles Trust, et la relation probante de même titulaire qui n'est pas établie par le modèle actuel. Voir [IDENTITY-SECURITY-REVIEW-V2.md](IDENTITY-SECURITY-REVIEW-V2.md) pour le raccordement v2, les révisions des preuves et le point d'examen durable non exécutable. Aucun document d'identité civile obligatoire ni arbitrage d'autorité par Accounts.

### Complément de direction du 31/12/2026

La plateforme propose les moyens, choix et validations autorisés par les domaines sans inférer les intentions ni prétendre établir seule une identité humaine. [Déclaration relationnelle volontaire v9](IDENTITY-DECLARATION-V9.md) : chaque compte participant déclare, souhaite un examen ou s'abstient indépendamment ; la déclaration ne constitue ni preuve Trust, ni décision propriétaire, ni transfert. Les dispositions légalement/contractuellement déductibles ne nécessitent pas d'approbation superflue ; une validation indépendante requise ne peut être remplacée par une notification ou une déclaration. Les choix par objet, la fermeture des règles, l'exécution et la réconciliation demeurent à compléter.

### Complément I2–I4 — résultats individuels et autorité

[Résultat individuel proposé v10](IDENTITY-EVIDENCE-V10.md) rend accessibles une demande facultative de vérification privée auprès du propriétaire Trust existant, et la sélection/retrait privés d'un résultat individuel valide. Les propositions ne divulguent aucun document ni n'attribuent une autorité. Le contrat relationnel minimal (portée, compétence, affectation indépendante, consentements d'audience, décision versionnée et invalidation) est documenté comme proposition non activée : aucun pouvoir actuel ne l'établit implicitement.

### Complément I2–I4 — examen indépendant effectivement disponible, v11

[Examen relationnel indépendant et audience explicite](RELATION-REVIEW-V11.md) : rôle/permission dédiés sans aucun mandat attribué, nomination explicite du validateur indépendant, accord d'audience séparé de chaque participant, présentation limitée des éléments proposés, décision humaine versionnée et retrait/invalidation. Aucun pouvoir staff/Platform implicite, aucune notification ni divulgation avant consentements. La décision n'établit pas automatiquement l'identité commune ni la continuité d'un droit propriétaire ; les dispositions qui ne requièrent pas cette validation n'y sont pas contraintes. L'exécuteur demeure indisponible.

### Complément I3–I5 — premier traitement propriétaire effectif, v12

[Dispositions effectives des favoris](BOOKMARK-OWNER-DISPOSITIONS-V12.md) : proposition explicite de la source et choix de la destination, après sa propre admission Discovery, d'enregistrer/conserver/refuser une référence. L'action ordinaire cible est réellement exécutée par le propriétaire canonique sans mutation source ni droit nouveau. Ce traitement ne constitue pas une fusion ni une confirmation globale. Les services propriétaires encore nécessaires et les portes d'exécution sont explicitement délimités.

### Convergence de préparation, après v12

[CONVERGENCE-PREPARATION-READINESS.md](CONVERGENCE-PREPARATION-READINESS.md) regroupe toutes les familles owner, les opérations effectivement autorisées et réalisées, les traitements précis encore nécessaires et les portes de disponibilité. La prise de connaissance indépendante d'un checkpoint courant v12 existe maintenant pour chaque participant, sans divulgation du patrimoine des autres comptes. Même unanimement reconnue, elle ne constitue pas une confirmation finale. Aucune route d'exécution ou de fusion n'est exposée.

### Complément I4–I5 — transmission personnelle de Groupe (v13)

[GROUP-OWNER-TRANSMISSION-V13.md](GROUP-OWNER-TRANSMISSION-V13.md) : proposition par le propriétaire logique directement habilité, accord indépendant de la destination déjà autorisée à voir le Groupe, confirmation explicite source puis service propriétaire ordinaire de transmission, avec reçu vérifié. Aucune nomination automatique, réactivation ou substitution de la continuité du même titulaire. Le plan exhaustif et ses portes d'exécution demeurent fermés.
