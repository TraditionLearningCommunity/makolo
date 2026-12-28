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
