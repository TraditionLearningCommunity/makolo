# Q07 — Contrôle des comptes, continuité d'identité et examen versionné

Base de qualification : `0740800ff2135aa2a645f8348baf2e687166e0f2` (tranches Topics, Groups/Espace précédemment qualifiées). Contrats propriétaires : [Accounts et autorité](../../../architecture/accounts-rbac.md), [consolidation des comptes](../../../architecture/account-identity-consolidation.md), [Trust](../../../architecture/trust-quality.md), [arbitrage Q07](ARBITRAGE-FINAL.md), [plan partiel](PARTIAL-OWNER-PLAN.md), [continuité des propriétés](OWNERSHIP-CONTINUITY-REVIEW.md). Cette réalisation est une étape de préparation, non un plan final ni une autorisation d'exécuter la fusion.

## 1. Ne pas confondre les preuves

| Fait constaté | Ce qu'il établit | Ce qu'il n'établit pas |
|---|---|---|
| Mot de passe correct, consentement dans le périmètre fixé et compte éligible | Contrôle du compte au moment de la preuve de préparation | Même personne physique, consolidation de l'autorité, autorisation de transfert |
| Appareil mémorisé, session active, identifiants Google/Makolo | Contexte et moyens d'authentification, selon leur propriétaire | Identité civile ou relation d'identité commune ; un appareil peut être partagé |
| E-mail/téléphone vérifié | Fait de contact du Profile | Identité commune, mandat, droit, preuve de transfert |
| VerificationClaim Trust PROFILE_IDENTITY courant | Vérification individuelle du Profile selon la décision Trust | Comparaison indépendante et autorisée de deux sujets, identité commune, permission ou mandat |
| Mandat actuel dans son domaine/portée | Autorité du Profile concerné selon les règles Authorization | Même identité que l'autre compte, transfert automatique ou extension de validité |

Même deux vérifications individuelles positives ne définissent pas la relation « même personne ». Les contrats et le modèle Trust actuels ne contiennent pas de preuve inter-Profile de cette relation, et il n'est pas permis de la fabriquer à partir d'un nom, d'une date de naissance, d'un numéro, d'une adresse électronique, d'une photo, d'un appareil, d'un document eu en possession ou d'une comparaison de contenu.

La préparation continue à fonctionner sans identité civile, e-mail ou téléphone obligatoire. L'authentification renforcée pour les comptes MFA/privileges techniques demeure hors de ce flux password-only. Un arbitrage produit reste nécessaire pour chaque portée ou domaine qui exige une preuve suffisante de même titulaire : quelle preuve indépendante ou déjà détenue par le propriétaire est acceptable, à qui revient la validation, et sous quelles conditions le résultat peut être partagé sous forme minimale. Des documents privés ou des justificatifs individuels ne doivent pas être copiés ou comparés par Accounts. Lorsque cette politique sera décidée, une relation probante ou décision propriétaire spécifiquement scoped pourra permettre, si les autres conditions sont réunies, une continuité sans nomination inutile ; elle n'est pas acquise et aucune validation tierce n'est remplacée par une notification. Les objets conservables sans mutation (originaux historiques, déclaration cible déjà existante) gardent leurs dispositions distinctes : on n'impose pas une identité civile ou une procédure de nomination pour chaque objet.

## 2. Révisions de sécurité et d'examen effectivement mises en œuvre

Trois anomalies ont été reproduites sur les services de référence avant modification :
- L'ajout d'une association d'authentification Google synthétique via le service propriétaire pouvait laisser le consentement précédent courant.
- Une nouvelle preuve de consentement n'affectait pas l'empreinte du plan v1.
- Une proposition Topics privée, valablement enregistrée, n'affectait pas l'empreinte du plan v1.

La quatrième sonde (révocation Trust et variation d'empreinte) réussissait déjà : ne pas la présenter comme un quatrième défaut. Voir [trace de référence](../preuves/q07-identity-plan-2026-12-30/baseline-red.txt).

### Consentement de préparation v2

Les preuves de préparation continuent à utiliser le mot de passe courant et les verrous Accounts existants. L'empreinte HMAC de consentement v2 lie les mêmes comptes et faits de sécurité, auxquels s'ajoutent les associations d'authentification/recovery existantes `SocialAccount` (identifiant de la ligne, provider, identifiant de liaison) et `EmailAddress` (identifiant, adresse, verified, primary), ainsi que la date de changement d'identifiant Makolo existante. Aucun jeton fournisseur, extra_data, document ou valeur de ces champs n'est exposé ou stocké dans le consentement. Toute nouvelle preuve avance un compteur de révision par participant, même si le temps local observé est identique, sans falsifier la date de consentement. Un compteur positif est nécessaire dans les prédicats du flux.

Les consentements v1 restent historiques, mais ne sont plus des preuves actuelles après cette migration/code ; les participants peuvent les renouveler via le parcours existant, sans collecte d'identité civile. Le test reproduit la véritable ancienne empreinte sur des valeurs synthétiques et vérifie ce refus et le renouvellement. Une association/dissociation d'un authentificateur observé invalide le consentement, sans désactiver un compte. Cette empreinte n'est pas un journal exhaustif de toutes les transitions de sécurité ni une preuve de fraîcheur des sessions de la future fusion. Les actions sensibles définitives devront réexaminer les sessions, authentificateurs, changements de coordonnées et révocations dans les contrats propriétaires ; les seuils de temporisation historiquement proposés ne sont pas activés arbitrairement.

### Plan v2, examen durable non exécutable

Le plan interne de préparation reste une observation partielle : il conserve les champs et invariants existants, ajoute le statut explicite « aucun titulaire humain commun établi / continuité d'identité non autorisée », et incorpore trois observations HMAC opaques :
1. révision de tous les consentements courants, composition, preuve actuelle ;
2. dernière disposition Topics privée par intérêt, exacte portée du propriétaire et obsolescence selon les révisions déjà qualifiées, sans libellé ni disposition en clair ajoutée à la projection ;
3. observation bornée des faits individuels de vérification d'identité Trust (référence technique, état, fenêtre et dates de révision/révocation), opacité sous HMAC, sans lire les pièces, notes privées ni comparer des personnes. Une frontière temporelle de validité modifie l'observation, même sans écriture. Le plafond de consultation rend le scope incomplet de façon explicite et ne permet aucune confirmation.

Le plan conserve les blocages propriétaires et les invariants existants ; les observations de propriétaire sont consultatives, non des signatures d'un plan final. Le plan v2 ne prétend pas couvrir les modifications de toutes les 316 références directes, 97 champs indirects ni la concurrence globale entre propriétaires. Il ne résout pas les conditions de notification/validation indépendante ; il prépare leur traitement.

Le POST Web existant « Examiner les conséquences de la préparation » (destination seulement, mêmes comptes mémorisés, CSRF et autorisations actuelles) conserve désormais un `AccountMergeReviewCheckpoint` durable = demande, séquence monotone, version de schéma et HMAC d'observation ; aucune copie du plan ni résultat d'un autre compte, ni preuve d'identité civile, ni liste de choix privée. Une observation inchangée est idempotente ; une observation ultérieure différente produit un nouveau point d'examen, jamais une réécriture d'une ligne. La demande verrouillée sérialise deux examens concurrents. Le HMAC ou la séquence interne n'est pas fourni au navigateur. Le retour Web annonce uniquement l'examen enregistré sans confirmation finale. L'utilisateur ne reçoit pas un statut qui permettrait d'isoler les choix ou réponses privées d'un autre compte.

Ces points d'examen ne sont pas des accords d'exécution, ni une reconstruction d'un ancien contenu : le HMAC seul ne restitue pas le plan ancien. Le futur **plan définitif**, ses dispositions validées par propriétaires et ses confirmations de conséquence par participants devront être conservés sous une forme adaptée à leur confidentialité et aux revérifications transactionnelles. Aucun exécuteur, aucune réconciliation des sessions, aucune mutation Trust, aucun transfert, aucune désactivation et aucune autorisation nouvelle n'est introduite.

## 3. Schéma et qualification

Migration additive 0017 : compteur de consentement par participant (défaut 0 pour lignes préexistantes), modèle de checkpoint d'examen append-only avec FK PROTECT vers demande, séquence unique positive. Aucun contenu privé complet, aucune preuve externe persistée. Voir [registre et migrations](../preuves/q07-identity-plan-2026-12-30/registre-et-migrations.txt).

Les tests dédiés couvrent authentificateur lié/délié synthétique, v1→v2, deux preuves au même instant, choix privé, validité et cap Trust, double vérification individuelle sans identité commune, checkpoint idempotent/non modifiable par service, acteur source refusé, Web CSRF et absence de divulgation. Les tests PostgreSQL comprennent la révision concurrente de checkpoint et les deux scénarios concurrents Q07 précédemment qualifiés. Aucune opération réelle de preuve civile ou authentification externe.

### Contre-expertise de la frontière de sécurité

Une sonde synthétique supplémentaire a **effectivement reproduit la limite** suivante : liaison d'authentificateur A→B, consentement devenu non courant ; retrait B→A sans nouvelle preuve, retour au même état observé, ancien consentement à nouveau courant. La sonde réussie [programme](../preuves/q07-identity-plan-2026-12-30/auth-snapshot-boundary-probe.py.txt) / [résultat](../preuves/q07-identity-plan-2026-12-30/auth-snapshot-boundary.txt) établit donc une limite, pas une propriété de sécurité souhaitable. Le compteur de repreuve v2 ne constitue pas une génération monotone des événements d'authentification/recovery. Il faut relier les transitions propriétaires (liaisons/déliaisons, révocations, mutations sensibles) à une révision de sécurité monotone suffisamment couverte, avec vérification concurrente et repreuve si nécessaire, avant toute confirmation de conséquence définitive. Aucun plan ou exécuteur final n'est ouvert sur la base de cet état. Cette limite ne doit pas être masquée par le résultat positif de la suite des scénarios actuellement contractés.

### Résultats locaux exécutés sur le code exact

Python 3.12 / Django 5.2.20, SQLite synthétique conservée et effectivement migrée ; PostgreSQL 16.2 local avec pg_trgm 1.6 correspondant, base PostgreSQL de test fraîche intégralement migrée puis détruite. Aucune donnée réelle ni provider externe appelé.

```text
python manage.py test accounts.test_q07_identity_revision accounts.test_account_merge_ownership_handoff groups.test_q07_owner_transfer_guards organizations.test_q07_space_owner_guard accounts.test_account_merge_interest_choices accounts.test_account_merge_consents accounts.test_account_merge_preparation accounts.test_account_merge_plan accounts.test_account_merge_preflight accounts.test_account_merge_inventory accounts.test_account_merge_indirect accounts.test_profile_visibility accounts.test_passport_visibility_integration topics.tests topics.test_passport_initial_disclosure groups.test_account_continuity groups.tests organizations.test_team_responsibilities
```

- [SQLite](../preuves/q07-identity-plan-2026-12-30/sqlite-final.txt) : **176/176 exécutés réussis**, 179 tests nominaux, 3 tests PostgreSQL spécifiques ignorés, aucun échec/erreur.
- [PostgreSQL](../preuves/q07-identity-plan-2026-12-30/pg-final.txt) : **179/179 réussis**, aucun test ignoré, échec ou erreur. L'examen concurrent du même plan enregistre une seule version, et les deux qualifications concurrentes précédentes sont rejouées.
- Le registre exact compte maintenant 372 modèles, toujours 316 relations directes et 97 champs indirects selon sa définition, sans inconnue ni classification obsolète. Un modèle technique de checkpoint et un champ de révision ont été ajoutés ; aucune nouvelle relation directe User.
- Le contre-exemple A→B→A est conservé séparément comme limite non résolue ; un résultat positif de 179 tests ne signifie ni qualification finale de la sécurité de fusion, ni preuve commune d'identité. Cette tranche reste strictement consultative.

**Continuation :** la génération monotone des événements propriétaires de liaison/récupération constitue la tranche suivante, documentée dans [SECURITY-EPOCH-OWNER.md](SECURITY-EPOCH-OWNER.md). La présente contre-preuve historique reste conservée, et la portée du correctif ultérieur ne vaut pas preuve exhaustive de tous les événements de sécurité.
