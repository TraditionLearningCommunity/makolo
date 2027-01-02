# Q07 / R13 — Continuité de la propriété lors d'une consolidation multicomptes

Base f28a5e70582848795b96ca80d8daa4556995f5ac (palier 04). Qualification ciblée de l'un des invariants déjà tranchés. Aucune fusion, désactivation de compte ou nouvelle permission n'est exécutée.

## Décision contractuelle utilisée

- [Consolidation des identités](../../../architecture/account-identity-consolidation.md) : préserver le dernier propriétaire ; ne pas réactiver un mandat révoqué/expiré ni transférer automatiquement une autorité.
- [Frontières d'autorisation](../../../architecture/authorization-boundaries.md), section « Propriété, équipe et Groupe » : un Espace doit conserver un propriétaire actif ; un Groupe personnel actif doit être transmis ou archivé avant suppression/anonymisation du compte. L'appartenance d'équipe ne donne pas cette autorité.
- Authorization, services.py : _current_owner_mandates, _assert_owner_can_be_removed, revoke_mandate ; Accounts, services.py : get_account_deletion_blockers. Groups, services.py : create_group et archive_group. Ces chemins existants restent les responsables de leurs mutations.

Un contrôle isolé de chaque compte source n'est pas suffisant pour une consolidation multicomptes. Soit O l'ensemble des Profiles liés à des mandats système Propriétaire d'Espace courants pour un Espace, et S l'ensemble des sources qui pourraient être désactivées. Pour un Espace touché (O ∩ S non vide), retirer toutes les sources sans transfert laisserait zéro propriétaire de mandat courant exactement lorsque O \ S est vide. Un test compte par compte peut ne pas voir ce cas : A et C co-propriétaires, tous deux sources d'une consolidation vers B ; chacun dispose d'un autre propriétaire avant départ, mais B n'est pas propriétaire et le retrait conjoint laisserait l'Espace sans propriétaire.

La continuité ne doit pas être obtenue en attribuant automatiquement un mandat à B. Le service propriétaire devrait traiter de manière indépendante et autorisée les conséquences, puis le futur plan doit les présenter et être confirmé dans son intégralité.

## Diagnostic propriétaire non mutateur

Le préflight interne v4 ne lance le contrôle qu'après vérification des consentements distincts, actuels et éligibles de tous les participants. Il importe du service Authorization la sélection canonique des mandats Propriétaire d'Espace courants (rôle système actif, statut actif, non-révocation, début et fin de validité). La même sélection est réutilisée par le garde de révocation existant ; sa sémantique ne change pas.

Pour chaque Espace touché par au moins une source propriétaire courante, le diagnostic retourne les effectifs de Profiles propriétaires des sources, des Profiles propriétaires restants et des Profiles restants dont le compte est actif. Il indique également si le compte conservé a déjà le mandat courant. Seules les références internes des Espaces touchés et des groupes personnels des participants sont retournées, avec des effectifs ; aucun nom de Space, aucune identité de tiers, aucun contenu privé ni autorité nouvelle.

- **Dernier propriétaire** : zéro propriétaire courant restant après le retrait hypothétique de toutes les sources constitue un blocage d'ownership. Un compte cible non propriétaire ne devient pas propriétaire.
- **Propriétaire restant inactif** : le prédicat de mandat courant du garde historique ne teste pas l'activité du compte propriétaire. Une divergence « mandat encore courant / aucun compte restant actif » est donc signalée séparément pour décision du propriétaire ; elle n'est jamais assimilée à un nouveau mandat transférable. Le présent lot ne modifie pas la règle de révocation.
- **Groupe personnel actif** : tout Groupe dont le propriétaire logique est une source et dont le statut est actif doit avoir une décision propriétaire de transfert ou d'archivage préalable. Même une anomalie de mandat n'efface pas cette propriété logique. Les groupes archivés et ceux appartenant au compte conservé ou à un tiers ne sont pas inclus.
- **Limite du contrôle** : au-delà de 256 Espaces touchés ou 256 groupes personnels actifs des sources, la liste correspondante est explicitement incomplète et ne renvoie pas une liste tronquée comme si elle était complète. C'est une borne de coût de cet outil interne, pas une limite métier sur les patrimoines.

Le diagnostic concerne le seul scénario hypothétique du retrait des sources **sans transfert**. Il n'est pas une certification de continuité après fusion, n'expose aucun endpoint et ne propose ni n'effectue de mutation. L'absence d'un risque dans son périmètre ne lève aucun des blocages d'exécution. Un changement de statut ou de cohortes affectera l'inventaire ; l'empreinte est seulement consultative. Une transaction finale devra verrouiller et revérifier les faits réellement concernés, y compris les révocations et dates, avant une confirmation finale et toute action irréversible.

## Délimitation des décisions restantes

Le propriétaire, selon le contrat, doit définir le mode de continuité des mandats (automatique sous politique explicite, notification, validation indépendante ou non-transfert) et déterminer le sort des restrictions, droits et obligations. Aucune politique par rôle/portée de fusion inter-Profile n'est fournie par le contrat général. Les services existants de transfert d'un Space ou d'un Groupe sont des actions métier distinctes et ne constituent pas un accord implicite pour une fusion de comptes. Aucun d'eux n'est appelé par le diagnostic.

La question des identifiants historiques, la protection/réutilisation du username, l'authentification renforcée, la confidentialité, les obligations/transactions, les données privées, la fermeture des références indirectes et le plan exhaustif restent délimités dans [INDIRECT-REVIEW.md](INDIRECT-REVIEW.md) et [PERSONAL-COLLISION-REVIEW.md](PERSONAL-COLLISION-REVIEW.md). Les choix de sécurité temporels restent des propositions, pas des décisions. Aucune des 97 références indirectes n'est déclarée fermée par ce diagnostic. Les mécanismes d'intelligence existants sont préservés sans intégration.

## Reproduction

    python manage.py test accounts.test_account_merge_preflight accounts.test_account_merge_preparation.AccountMergePreparationTests.test_real_web_preparation_then_native_withdrawal organizations.tests.OrganizationPermissionTests.test_last_owner_cannot_be_revoked_or_removed organizations.tests.OrganizationPermissionTests.test_owner_can_leave_after_second_owner_exists groups.test_account_continuity

Exécuter avec une base locale synthétique isolée, jamais en production. Les tests des actions d'archivage/suppression existantes ne concernent que des comptes synthétiques, sans fusion réelle.

## 30 décembre 2026 — Raccordement propriétaire source et vérification des garde-fous

Base Q07 Topics qualifiée `661498c2263598bc562e1cfd774542a3261d2c30`. Le complément de direction précise que le maintien d'une responsabilité de la même personne n'est pas nécessairement une nomination, mais seulement lorsque l'identité commune, le mandat valide et la politique propriétaire permettent cette continuité. Une notification n'est jamais une autorisation exigée. Aucune preuve de même personne n'est constituée par les consentements actuels de la préparation.

### Dispositions et handoff réellement fournis

`accounts.merge_ownership_handoff.own_ownership_handoff` réutilise le contrôle commun source/consentements actuels de `merge_consents.locked_source_preparation_scope`, également consommé par la tranche Topics. Il n'écrit aucun objet métier, choix, notification, mandat ou changement de compte.

| Situation propriétaire | Disposition consultative |
|---|---|
| Groupe personnel actif appartenant au compte source, mandat système propriétaire effectivement courant et permission directe canonique de gestion/transfert | Lien vers l'écran habituel Groups, avec les deux capacités réellement présentes distinguées. Les fonctions d'archivage et de transfert restent les actions propriétaires distinctes, à initier explicitement dans Groups ; aucune présélection de destinataire. |
| Groupe personnel logique mais mandat absent, expiré, suspendu, révoqué ou permission directe insuffisante | Blocage de vérification d'autorité annoncé sans divulguer le nom/UUID ou proposer une action indisponible. Pas de réactivation, ni permission dérivée de la propriété logique. |
| Espace avec mandat système propriétaire courant du compte source, permission directe propriétaire et entrée Équipe autorisée par le contexte de console canonique | Lien vers Équipe de l'Espace uniquement, pour examiner les responsabilités. Aucun compte cible ou collaborateur présélectionné. Une nomination/transmission de propriété via le domaine demeure distincte de la continuité d'identité. |
| Mandat non courant, autorité absente, permission uniquement héritée d'un autre contexte, équipe inaccessible, validation indépendante nécessaire | Aucune continuité automatique ni transfert offert par Q07. Le mécanisme de décision propriétaire doit être défini/sollicité là où il manque ; ne pas fabriquer une validation ou la remplacer par une notification. |
| Scope supérieur à 256 unités | État incomplet explicite sans liste tronquée présentée comme certifiée ; procédure future d'examen partitionné. |

La vue de préparation Web ne dévoile le nom et le lien qu'au compte source concerné, après tous les consentements courants et le même périmètre mémorisé. Le compte cible et les autres sources ne voient ni titres, ni références de groupe, ni informations de mandat de ce compte. Les liens sont des navigations GET vers les destinations propriétaires existantes, celles-ci réévaluent leurs autorisations. Un ancien lien ne crée ni droit ni mutation : la recette effectue un transfert indépendant avec les vrais services Groups puis constate que le compte ancien ne dispose plus du lien ou de l'accès au Groupe caché. Les informations de la préparation restent non stockées dans le cache HTTP. La maintenance de ces surfaces ne constitue pas un plan final, une preuve d'identité commune ni l'ouverture d'un exécuteur.

### Trois anomalies des services distincts de propriété, vérifiées avant correction

1. `groups.services.transfer_personal_group_ownership` pouvait réutiliser un mandat de destination au statut ACTIVE mais à validité expirée, modifier le propriétaire logique et révoquer l'ancien propriétaire : le nouveau propriétaire n'aurait pas de mandat courant.
2. Le même service pouvait accepter un objet utilisateur en mémoire encore marqué actif alors que le compte destinataire était déjà inactif en base.
3. `organizations.team_responsibilities.transfer_space_ownership` pouvait accepter un mandat Owner de destination ACTIVE mais expiré, retourner un succès et modifier la projection historique OrganizationMembership en Owner si l'acteur ne quittait pas sa propriété. La présence d'un autre propriétaire n'atteste pas la réalité de la nouvelle nomination.

Les [deux tests Groups rouges](../preuves/q07-ownership-handoff-2026-12-30/baseline-group-red.txt) et le [test Espace rouge](../preuves/q07-ownership-handoff-2026-12-30/baseline-space-red.txt) ont été exécutés avec les services propriétaires non corrigés (mêmes fichiers que la base précitée). Les corrections sont bornées aux opérations de transfert distinctes et explicites préexistantes : vérifier un destinataire actif relu en base, ainsi que le mandat effectivement courant retourné par le service propriétaire, avant de changer la propriété logique ou ses projections. Aucun renouvellement de validité, réveil de mandat révoqué/expiré ou transfert implicite Q07 n'est créé. Les autres mandats, origines et responsabilités conservent les règles existantes.

Groups prend les verrous des comptes acteur/destinataire en ordre d'identifiants avant le verrou Groupe, conformément à l'ordre du verrou de compte dans la suppression ordinaire. Sur PostgreSQL, NO KEY UPDATE conserve l'exclusion avec la mise à jour/retirement du compte tout en permettant les références FK sans modification de clé. Le test de concurrence utilise deux connexions, un verrou de ligne réel et `pg_blocking_pids` pour observer le transfert en attente d'une modification concurrente du statut du destinataire ; après le passage du destinataire à inactif, le transfert doit être refusé, sans mandat attribué. Cela ne constitue pas une preuve du verrouillage exhaustif des futures fusions de comptes.

### Qualification et limites

Le code de préparation et les services propriétaires sont distincts. Aucune migration supplémentaire : l'inventaire 316 direct/97 JSON-générique et le modèle de la tranche précédente restent inchangés. Voir [registre et migrations](../preuves/q07-ownership-handoff-2026-12-30/registre-et-migrations.txt).

La nouvelle tranche ne définit pas une politique de continuité d'identité par rôle/portée, n'assimile pas la maîtrise de deux comptes à une identité civile, n'accumule aucun pouvoir, ne change aucune responsabilité et ne transmet aucune notification. La future phase doit fermer les politiques propriétaires, vérifier les conflits/incompatibilités et les autorisations tierces indépendantes lorsqu'exigées, versionner les dispositions et confirmations finales, puis seulement qualifier l'exécuteur transactionnel. Les autres familles/portées ne sont pas validées par cet examen. Aucun compte réel ni production n'est touché.

### Résultats exécutés

Même environnement local isolé que la tranche Topics précédente : Python 3.12, Django 5.2.20, SQLite de test synthétique migrée, PostgreSQL 16.2 avec pg_trgm 1.6 de source PostgreSQL correspondante, base de test fraîche intégralement migrée puis détruite. La suite comprend les tests de la tranche et les tests antérieurs Q07/Topics/visibility/Groups/équipe de Space :

```text
python manage.py test accounts.test_account_merge_ownership_handoff groups.test_q07_owner_transfer_guards organizations.test_q07_space_owner_guard accounts.test_account_merge_interest_choices accounts.test_account_merge_consents accounts.test_account_merge_preparation accounts.test_account_merge_plan accounts.test_account_merge_preflight accounts.test_account_merge_inventory accounts.test_account_merge_indirect accounts.test_profile_visibility accounts.test_passport_visibility_integration topics.tests topics.test_passport_initial_disclosure groups.test_account_continuity groups.tests organizations.test_team_responsibilities
```

- [SQLite](../preuves/q07-ownership-handoff-2026-12-30/sqlite-final.txt) : **167 réussites sur 167 exécutés**, 169 nominaux, 2 qualifications réservées aux verrous PostgreSQL explicitement ignorées ; zéro échec/erreur.
- [PostgreSQL](../preuves/q07-ownership-handoff-2026-12-30/pg-final.txt) : **169/169 réussis**, zéro ignoré, zéro échec/erreur. Le blocage attendu par `pg_blocking_pids` puis le refus de transfert vers le compte devenu inactif ont été effectivement vérifiés. La concurrence des propositions Topics de la tranche précédente est également rejouée avec succès.
- Le registre d'introspection et la vérification de migrations sont intacts. Trois sondes rouges sur les anciens services sont conservées, aucune règle ou test existant supprimé. Aucune nouvelle migration, qualification distante GitHub, certification complète de Q07 ou exécution de fusion.
