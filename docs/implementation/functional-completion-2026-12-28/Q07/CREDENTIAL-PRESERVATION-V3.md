# Q07 — Continuité du titulaire et conservation des Credentials (plan v3)

Référence précédente : [IDENTITY-SECURITY-REVIEW-V2.md](IDENTITY-SECURITY-REVIEW-V2.md), [SECURITY-EPOCH-OWNER.md](SECURITY-EPOCH-OWNER.md), base Q07/M21 3d06a4bbbb801e369260c75ce680b9153e8a5961.

## Le contrôle ne constitue pas une identité commune

Le contrat [account-identity-consolidation](../../../architecture/account-identity-consolidation.md) stipule expressément qu'un contrôle de comptes ne prouve pas qu'ils représentent la même personne physique. Il distingue contrôles de préparation, continuité de confiance et confirmations de conséquences. Le contrat [Trust & Quality](../../../architecture/trust-quality.md) définit les vérifications mono-sujet, pas une relation probante entre profils. La matrice [ARBITRAGE-FINAL.md](ARBITRAGE-FINAL.md) exige que les droits et les mandats restent chez les propriétaires.

| Source canonique | Fait défendable | Limite |
|---|---|---|
| `accounts.merge_consents`, empreinte/epoch | Chaque compte a indépendamment consenti à préparer sur son état de sécurité courant | Le titulaire humain commun, la confirmation finale, les droits et mandats ne sont pas établis |
| `accounts.google_identity.link_existing_google` | Liaison d'un identifiant fournisseur à un propriétaire, vérifiée par le service dans son contrat | Un identifiant déjà associé est traité comme cette liaison, pas comme une preuve entre deux comptes distincts |
| `User.email_verified`, `phone_verified` | Confirmation du contact du compte | Contacts partagés, réutilisés ou modifiés ne constituent pas l'identité humaine commune |
| `trust.VerificationClaim` PROFILE_IDENTITY (status et temporalité) | Vérification indépendante d'un seul Profile ; une requête vise exactement un sujet Profile/Space | Deux résultats positifs ne disent pas que les sujets sont identiques; aucun code ou relation permettant la comparaison probante n'existe |
| `TrustEvidence`, notes de review | Pièces privées d'un claim/report, accès contrôlé par Trust | Ni comparaison systématique ni divulgation inter-comptes ne sont autorisées |
| `Credential`, `Proof` | Attestation d'émetteur ou fait métier canonique, sujet précis | Une attestation de participation ou accomplissement ne constitue pas une identité commune |
| `Mandate`, Membership / Assignment | Autorité et périmètre définis, ou relation précise chez leur owner | Un même rôle, nom ou organisation n'est ni identité commune ni autorisation de transfert |

Le seul besoin résiduel de produit est donc **la définition d'une preuve proportionnée et suffisamment fiable de même titulaire lorsque la disposition propriétaire l'exige** : quel objet et quelle autorité sont habilités à produire cette relation, quel niveau de confiance selon risque et quel périmètre (paires/groupes précis, révision de consentement, révocation, expiration). L'autorité `platform.trust.review` sur les claims individuels ne donne pas arbitrairement cette compétence. Cela ne doit pas imposer une identité civile globale, un fournisseur externe ou une nouvelle qualification pour tous les comptes. Une autorité de l'organisation garde ses décisions de continuité et les incompatibilités éventuelles. Une preuve relationnelle ne serait jamais le transfert d'un droit. Faute de règle déjà ratifiée, aucun nouveau claim, endpoint, rapprochement d'attributs, stockage d'identité civile ou moteur de vérification inter-comptes n'est créé. Le plan maintient `common_person_established=false` et `identity_continuity_authorized=false`.

## Disposition propriétaire indépendante : les références immuables

`trust/credential_models.py` protège explicitement les références `subject_profile_id`, `issuer_profile_id`, `issued_by_id`, et, après révocation, `revoked_by_id` (FK PROTECT ; contrat save avec assertion d'immutabilité ; bulk update/delete refusés). Les Credential sont des attestations, distinctes des Proof et des claims Trust. `trust/credential_services.py` reste propriétaire de la décision d'émettre, révoquer et contrôler l'autorité, et `trust/credential_selectors.py` propriétaire de leur vérification.

Le plan advisory Q07 v3 ajoute ces quatre **références originales** à la conservation non mutante. L'identité métier de l'attestation, l'auteur humain et la révocation réelle demeurent intacts ; l'original ne devient ni une copie de la cible, ni un Credential délivré à la cible, ni une habilitation de la cible. Une éventuelle continuité d'affichage, rattachement ou réémission reste à déterminer par Trust et sous autorités actuelles. Pas de revalidation ou réémission automatique, de droit acquis déduit de l'original, de mutation du statut par Accounts.

L'observation opaque par relation inclut le cycle propriétaire (status, révocation et dernière mise à jour) pour détecter un changement, sans lire les titres, déclarations, raisons de révocation ou public_id. Les UUID de références n'existent que dans le plan interne, jamais dans la réponse Web/API. Le cap par relation reste fermé, une observation non exhaustive bloque la préparation finale. Le plan version 3 invalide la réutilisation des checkpoints v2 ; les originaux v2 restent consultables dans l'historique technique sans être requalifiés. Aucune migration ni nouveau modèle.

## Correction propriétaire PostgreSQL

Le test réel de révocation d'un Credential détenu par la source et émis par un autre Profile, sur la première version bea6ea3ef15746b49ad5d41273c6128d04882bc1, a échoué sur PostgreSQL `FOR UPDATE cannot be applied to the nullable side of an outer join` dans `revoke_credential`. Le même scénario était vert sous SQLite. La correction autorisée verrouille la ligne Credential concrète uniquement (`select_for_update(of=("self",))`), comme les autres opérations Trust de ce type. L'évaluation des autorités et le lifecycle ne changent pas. Épreuve concurrente de deux révocations autorisées : même auteur, raison, instant conservés, statut révoqué et sujet inchangé.

## Qualification locale

Objet code/test effectivement qualifié `5db3433529452a5ca41144dc593323c1662944f9`, arbre `5a7248e40da3b5cdaa0f0867fea262de29391df2`. Le rapport et les preuves sont les seules modifications postérieures.

| Environnement isolé | Résultat |
|---|---|
| Première version, SQLite 3.55 / Python 3.12.16 / Django 5.2.20 | 14/15 PASS, 1 PG-only ignoré, exit 0 |
| Première version, PostgreSQL 16.2 | 14/15 PASS, 1 erreur owner nullable JOIN, destruction base réussie, exit 1 |
| Version corrigée, PostgreSQL 16.2, base fraîche | 31/31 PASS, 0 SKIP, 23,404 s, destruction de la base réussie, exit 0 |
| Version corrigée, SQLite fraîche | 29 PASS, 2 PG-only SKIP, 11,489 s, exit 0 |
| Migrations standards, `makemigrations --check --dry-run` | Pas de nouvelle migration requise |
| Double garde du registre | 373 modèles, 317 directes, 97 indirectes, 0 non classé/obsolète |

Les deux tests PG-only réussis sont la révocation owner concurrente et le checkpoint concurrent. Non-régressions des suites Trust G5 et security, Q07 identité et plan, M21/Q07 epoch/logout : succès. Aucun accès, authentification externe réelle, compte tiers, notification nouvelle, CI distante ou recette Samsung exécuté.

```sh
python manage.py test accounts.test_q07_credential_preservation accounts.test_q07_identity_revision accounts.test_account_merge_plan accounts.test_q07_epoch_m21_integration trust.test_g5_credentials trust.test_g5_credential_security --noinput --verbosity 2
python manage.py makemigrations --check --dry-run
python manage.py audit_account_merge --require-classified --require-indirect-classified
```

Extraits des résultats : [CREDENTIAL-PRESERVATION-PREUVES.md](CREDENTIAL-PRESERVATION-PREUVES.md).

## Limite et décision

La consolidation de cette disposition historique n'autorise pas l'exécution Q07. Les preuves de même titulaire, le choix/consentement propriétaire des autres éléments et les validations indépendantes de l'autorité, la clôture des références indirectes et de la sécurité (sessions, appareils, flux non raccordés), le vrai plan final et la qualification de l'exécuteur restent ouverts. Les recettes physiques, CI et intégration sont des portes distinctes. Aucune ref publiée ni fusion réelle.
