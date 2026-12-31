# Q07 / I4 — Examen borné des mandats existants (v8)

Base c00e7416095cdf25d7cc7eea55eec5f3b1c54a65. Complément aux [invariants propriétaire](OWNERSHIP-CONTINUITY-REVIEW.md), à la [revue d’identité](IDENTITY-SECURITY-REVIEW-V2.md) et au [contrat Accounts](../../../architecture/account-identity-consolidation.md). Rien ne remplace les décisions antérieures.

Le diagnostic interne interroge au plus 256 mandats + une ligne témoin, pour les comptes participants seulement, dans les six portées du modèle Authorization. Si le plafond commun est dépassé, aucune liste tronquée n'est traitée comme complète. La validité utilise Mandate.is_current et distingue la révocation (y compris revoked_at), l'expiration et les autres états non courants. La correspondance cible exige le rôle **et** tous les champs de portée identiques, et un mandat de la cible effectivement courant. Aucun rapprochement de noms, permissions héritées ou agrégation de pouvoirs.

| Constat source | Disposition consultative |
|---|---|
| Révoqué ou expiré | Retenir l'historique, jamais réactiver. |
| Autre état non courant (suspension, future validité, rôle inactif) | Suspendre, examen propriétaire. |
| Plateforme courante | Suspendre, examen propriétaire spécifique, même avec un mandat cible déjà courant. |
| Mandat courant hors plateforme et correspondance cible courante | Maintenir seulement le mandat déjà détenu par la cible sans extension ; le sort source n'est pas autorisé. |
| Mandat courant sans correspondance cible courante | Suspendre en attente de politique propriétaire ; aucune conclusion de compatibilité ou incompatibilité. |

Le plan v8 conserve toutes les dispositions historiques v7 et leurs checkpoints immuables. Seuls l'empreinte HMAC de l'observation et l'indication d'exhaustivité bornée entrent dans le plan interne. Aucune référence, nom, nombre, permission, détail de portée ou empreinte n'est projetée aux clients. Le changement de validité temporelle, de statut ou de révision de ligne/Role modifie l'observation lorsqu'il change les faits observés. Ce n'est pas une fermeture des Permission, RolePermission, restrictions, conflits, Assignments, statuts des objets, autres propriétaires ou changements concurrents ; la preuve de compatibilité, l'exécuteur, les décisions indépendantes et le consentement final sont toujours absents. Le diagnostic dernier propriétaire existant demeure.

## Décision produit à résoudre, sans seuil inventé

Le contrat impose l'établissement suffisant du même titulaire avant une continuité et une autorité indépendante lorsque requise. Les consentements de préparation démontrent seulement le contrôle des comptes. Les vérifications PROFILE_IDENTITY de Trust sont individuelles ; leur coexistence n'établit pas que deux comptes représentent une personne. Aucun rapprochement automatique de documents ni identité civile obligatoire.

Il reste à établir, avec les propriétaires Accounts/Trust, **quelles preuves acceptables et consenties établissent la relation de même titulaire, qui peut les valider indépendamment et comment les invalider**. Pour chaque politique de continuité de mandat, Authorization et le propriétaire de la portée doivent définir les cas déductibles, les destinataires légitimes d'une notification, les validations indépendantes requises par les restrictions/conflits et les autorités compétentes. Un membre, une appartenance ou le créateur initial ne constituent pas implicitement un validateur, et une notification ne remplace pas une validation. Les services de nomination/transfert existants ne sont pas un service de continuité de la même personne. Réutiliser les notifications propriétaires seulement lorsque ces décisions et les autorisations d'audience existent. Aucune notification n'est émise ici.

Après cette résolution, les familles d'engagements, droits, patrimoine et obligations devront chacune qualifier leurs dispositions ; les changements doivent être confirmés dans un plan complet, revérifiés sous verrous et réconciliés avant clôture. Aucune substitution d'identifiants ni désactivation.

## Qualification

Exécution SQLite isolée : 38 tests réussis, zéro erreur/échec/ignoré, 15.445 s. Le runner de fixture synthétique réutilise les graines Authorization existantes (pas une preuve de migration historique). Les quatre tests nouveaux couvrent les six portées, les correspondances exactes, la révocation du mandat source/cible, les états expiré/futur/rôle inactif, la non-divulgation API pour source/cible/tiers, le plafond, le passage v7→v8 et l'absence de mutation ou notification. Les 34 tests ciblés de préparation et originaux sont rejoués. Aucun PostgreSQL sur cette tranche, aucune qualification de recette ni CI distante, aucune notification réelle, aucune fusion et aucun accès aux données réelles.

Les 19 fichiers applicatifs évolués de la base v7 à c00e741 ont tous été confrontés par SHA de blob au dépôt ; ils sont préservés tels quels.

Qualification PostgreSQL complémentaire le 31/12 : archive exacte `ed9c695d5fd2914e3e0c03862b7821278619e942`, **38/38 PostgreSQL 16.2** (28,201 s, mêmes tests sélectionnés plus quatre mandats), aucune omission, schéma courant et seeds propriétaires, cluster local synthétique neuf arrêté après essais. Pas de nouvelle qualification des concurrences ou chaîne historique complète. Aucun droit, consentement final, notification ou transfert réel.
