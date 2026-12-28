# Consolidation des comptes — inventaire et gates d'implémentation

Base : 42e32883dc73e20f9e3b9c47e21c4b55ef1cf242, branche fix/discover-a-continuation-context-20261014 (#522).

Exécuter dans l'environnement Makolo réel (aucune écriture métier) :

```powershell
python manage.py audit_account_merge
python manage.py audit_account_merge --format=json > account-merge-inventory.json
python manage.py audit_account_merge --require-classified --require-indirect-classified
```

La commande inspecte le registre installé, les modèles intermédiaires
auto-créés, les FK/OneToOne/M2M vers User et depuis User, les contraintes
nommées, les champs JSON et relations génériques. Elle ne lit aucune
donnée personnelle. Le mode strict signale les classifications directes
manquantes ou devenues obsolètes ; il n'est pas une certification de
l'exécution ni une preuve de couverture des références indirectes.
Réviser également les UUID stockés en JSON/texte, caches, fichiers, URLs,
événements, projections, index et bibliothèques tierces.

## Périmètres et invariants de revue

| Owner | Consolidation à contractualiser | Ne pas faire |
|---|---|---|
| Accounts + Sharing | UserProfile, contact, username, PublicIdentifier, historique, sessions, social auth | Transférer des secrets ou libérer un username encore référencé sans règle |
| Authorization + Organizations + Groups | Mandats par portée, appartenances, Assignments, dernier propriétaire | Additionner des pouvoirs ou réactiver une révocation |
| Personal Assets + Trust | Contrôleur, sujet, preuves, versions, usages, claims, litiges | Modifier le sujet d'un tiers ou créer une vérification fictive |
| Activity + Journey + Objectives + Requirements + Forms | Bénéficiaires, engagements, dossiers, assignations, pièces et réponses | Réécrire les acteurs historiques ou recalculer Readiness arbitrairement |
| Commerce + Payment + Funding + Partners | Commandes, obligations, ledger, destination, settlement, payout | Réécrire le payeur historique ou modifier une destination financière |
| Subscriptions + Loyalty + Recognition + Promotions | Couverture, entitlement, avantages, comptes et ledger | Additionner des soldes sans règles ou doubler des droits |
| Access + Capacity + Scanner + Operations | Bénéficiaires, placement, queue, credentials, affectations | Créer une place ou transférer un credential/mandat implicitement |
| Conversations + Social + Sharing | Participations, audiences, contacts, blocages, liens, captures | Fusionner les conversations par simple égalité de participants ou révéler un pseudonyme |
| Discovery + Topics + Goals | Marks, veilles, intérêts, objectifs | Dédupliquer des objets non équivalents |
| CRM + Analytics + Automation + Notifications | Contacts owner-scoped, faits, index, événements, endpoints | Élargir les audiences ou rejouer des opérations passées |
| Presentations + Space Assets | Propriété personnelle, versions, provenance | Absorber un document institutionnel |
| Verticales et autres apps installées | Vérifier les références résiduelles et les propriétaires canoniques | Dupliquer les mécanismes métier |

## Séquence de livraison

1. I0 : exécuter l'inventaire réel, compléter la classification précise
   par champ, les références indirectes et les contrats propriétaires.
2. I1 : historique username, politique de disponibilité atomique avec
   Sharing, garde-fous et événements de sécurité sur tous les chemins.
3. I2 : consentements internes du checkpoint ; compléter auth renforcée,
   invitations sans fuite, throttling et exposition autorisée.
4. I3 : plan versionné, déduplication, choix assisté/personnalisé et
   empreinte des faits ; consentements liés aux conséquences définitives.
5. I4 : politiques owner-backed de continuité des mandats, restrictions,
   incompatibilités, notifications et décisions indépendantes.
6. I5 : traitements propriétaires pour toutes les relations, tests de
   collisions et invariants métier ; aucun fallback générique de mutation.
7. I6 : exécuteur sûr, désactivation, révocation, audit, reprise et
   idempotence ; fermeture de toutes les références.
8. I7 : API, Web, Flutter et réconciliation des appareils, brouillons et
   intentions. Pas d'exposition de l'action finale avant les gates.
9. I8 : migrations, PostgreSQL/concurrence, tests de sécurité et métier,
   CI, recette Android/Web et vérification de branche.

Les modèles/services du présent checkpoint ne déplacent aucun patrimoine.
Aucun statut de consentement ne constitue une décision de fusion.

## Qualification complémentaire du 28 décembre 2026

Voir [Q07 / R13](functional-completion-2026-12-28/Q07/README.md). Le registre direct est désormais intégralement orienté vers des catégories candidates conservatoires ; cela ne clôt pas les références indirectes ni les décisions propriétaires. Le préflight serveur est une simulation de comptage non exécutable. La préparation consentie Web et sa consultation/annulation mobile ne déclenchent aucun transfert et ne constituent pas une fusion finale.

Complément Q07 : [registres et décisions indirectes](functional-completion-2026-12-28/Q07/INDIRECT-REVIEW.md). Le contrôle séparé des classifications indirectes porte uniquement sur leur couverture candidate, y compris le type du champ. Les 97 champs sont orientés, mais jamais traités comme fermés ; le préflight interne v2 maintient les verrous d'exécution.

Complément I3 : [diagnostic exact des quatre déclarations personnelles](functional-completion-2026-12-28/Q07/PERSONAL-COLLISION-REVIEW.md). Préflight v3, groupes de clés effectivement constatées et divergences de préférences explicites, aucun plan final ni opération de fusion.

Complément I4 : [diagnostic de continuité de la propriété](functional-completion-2026-12-28/Q07/OWNERSHIP-CONTINUITY-REVIEW.md), préflight v4. L'effet hypothétique du retrait conjoint des sources sur les mandats propriétaires courants et les groupes personnels actifs est contrôlé sans aucune mutation. Aucun transfert de mandat n'est déduit.

Complément I3/I4 : [ébauche de plan versionné à dispositions de préservation seulement](functional-completion-2026-12-28/Q07/PARTIAL-OWNER-PLAN.md). Trois références originales immuables et la préservation de quatre types de déclarations compatibles déjà détenues par la cible ; toutes les dispositions sources restent non exécutables. La consultation Web des conséquences ne divulgue aucun diagnostic inter-owner.
