# Makolo — Consolidation des comptes et des identités

Référence de conception : #522, HEAD de départ 42e32883dc73e20f9e3b9c47e21c4b55ef1cf242.
Propriétaire : Accounts pour l'identité et l'orchestration ; chaque domaine
reste propriétaire de ses décisions. Voir accounts-rbac.md et
authorization-boundaries.md. Le contrat décrit la cible, pas une attestation
que toutes les capacités sont livrées.

## Invariants

- Un User UUID canonique et son UserProfile existant ; username est
  l'identifiant de connexion modifiable, pas la clé permanente.
- L'inscription reste possible avec identifiant et mot de passe.
- La fusion est volontaire, multicomptes, avec un compte conservé et un
  consentement distinct de chaque compte. Le contrôle des comptes ne prouve
  pas qu'ils représentent la même personne physique.
- Le patrimoine transférable est réellement consolidé sous le compte
  conservé ; pas d'union permanente de profils actifs ni de copie aveugle.
- Les anciennes références internes et l'historique minimal sont préservés.
  Les usernames peuvent être libérés après une protection temporaire ; les
  références officielles ne reposent pas sur un username réutilisable.
  Accounts et Sharing coordonnent la disponibilité de PublicIdentifier.
- Le rendu courant peut afficher l'identité actuelle. Un original signé,
  une transaction, une preuve à l'émission ou une décision d'audit conserve
  son intégrité et sa provenance. La confidentialité contextuelle prime
  sur cette règle de présentation.
- Un transfert de ressource n'est pas un transfert de son sujet, de sa
  preuve vérifiée ou d'une autorité. Aucun élargissement implicite de droits.
- Dédupliquer selon l'identité métier, jamais selon la simple ressemblance.
  Conserver les transactions, versions et usages indépendants.
- La primauté du compte conservé résout les choix personnels compatibles.
  Mode assisté déterministe ou choix personnalisé pour les véritables
  arbitrages. Préserver les acquis légitimes, pas maximiser les pouvoirs.
- Les rôles compatibles peuvent coexister. Les mandats existants sont
  maintenus sans extension ni renouvellement lorsque la politique le permet :
  continuité automatique, avec notification, validation indépendante, ou
  non transférable. Les portées Platform, Space, Group, Activity, Dossier
  et Project sont distinctes. Les acteurs de la fusion ne s'auto-valident
  pas lorsqu'une autorité indépendante est exigée.
- Un mandat expiré/révoqué, une restriction, un blocage, un litige ou une
  obligation ne disparaît pas par fusion. Aucun transfert automatique de
  capacité Django staff/superuser. Préserver le dernier propriétaire.
- Les règles de confidentialité restent applicables aux pseudonymes,
  audiences, conversations et données des Spaces. Bloquer plutôt que
  révéler une identité protégée sans autorisation.
- Les preuves/qualifications conservent leur portée et leur validité.
  Vérifier la continuité du titulaire si nécessaire, sans revalidation
  systématique. Readiness reste dérivée.
- Django décide ; Web/Flutter projettent. Aucun rejeu d'une intention
  locale sous un nouvel acteur sans décision propriétaire.

## Parcours cible

Choisir la destination, ajouter les comptes, contrôler l'éligibilité,
obtenir les consentements, inventorier, préparer un plan versionné, résoudre
les choix/validations, présenter les conséquences, confirmer, revérifier,
exécuter, clôturer. Un changement important invalide les confirmations
concernées. Un refus peut conduire à une révision du plan avant exécution.
Pas de succès annoncé avant confirmation durable.

## Politique et exécution

Les garde-fous proposés (7 jours entre fusions, 30 jours d'ancienneté
pour fusion sensible, 72 heures après changement du mot de passe, 7 jours
après changement de contact, 90 jours de protection du username) nécessitent
validation et intégration aux chemins existants. Ils ne prouvent pas une
identité commune. Authentification renforcée et continuité de confiance
proportionnées aux opérations sensibles.

Les services propriétaires traitent les relations selon leur sémantique :
rattachement, déduplication, conservation indépendante, choix, continuité,
réaffectation, revalidation, historique, révocation, reconstruction ou
blocage. Pas de remplacement global des UUID. Une référence inconnue
bloque l'activation du mécanisme d'exécution. Garantir concurrence,
idempotence, rollback/reprise, révocation des sessions et tokens et audit
avant l'exposition de la fusion. Publier les événements confirmés après
état durable, avec divulgation minimale. Mesurer les volumes avant de choisir
une stratégie transactionnelle fractionnée.

## Local-first et surfaces

Moi / Compte et sécurité pour la préparation ; Now seulement pour une
décision utile ; gouvernance propriétaire pour les validations. Réutiliser
AccountChooser, TokenStore, ProfileStore, DraftRepository, SyncEngine,
Outbox et les primitives Web/Flutter existants. Préserver les brouillons et
fichiers privés, notamment sur les appareils absents ; stopper les anciennes
acquisitions et intentions ; reconstruire les projections autorisées depuis
le serveur. Ne jamais mélanger les stores par un remplacement global de
profileId. Pas d'alerte réseau répétitive ni de faux succès hors connexion.

## État de ce checkpoint

- Inventaire du registre Django en lecture seule : commande
  audit_account_merge. Les classifications sont des candidates à examiner,
  pas des adaptateurs d'exécution. Les relations indirectes et la couverture
  métier restent à fermer.
- Modèles de demande et participants + services internes de consentement
  explicite. TTL de préparation proposé : 7 jours ; 2 à 10 comptes par
  demande pour ce checkpoint. Pas de contact vérifié obligatoire pour
  cette préparation ordinaire. La relecture vérifie l'état de sécurité
  et l'empreinte du consentement. Les comptes nécessitant MFA ou disposant
  de privilèges techniques sont exclus de ce flux password-only.
- Aucune fusion de données ni désactivation de compte n'est exposée.
  Aucun endpoint, écran, nouvelle autorité ou modification de username
  n'est livré dans ce checkpoint. Les consentements sont uniquement une
  autorisation de préparer, jamais une autorisation d'exécuter.
- Les tests ajoutés nécessitent l'environnement Django réel. Ne pas
  déclarer la migration, les tests PostgreSQL ou la CI verts sans preuve.
