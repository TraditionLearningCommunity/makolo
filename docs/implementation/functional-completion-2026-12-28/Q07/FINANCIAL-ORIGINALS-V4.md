# Q07 — Préservation des faits économiques F3 (plan advisory v4)

Base publiée 7e2f02ed43468542c035e4ca9c53640e755f0548 (PR #522). Continuité de [PARTIAL-OWNER-PLAN.md](PARTIAL-OWNER-PLAN.md), [CREDENTIAL-PRESERVATION-V3.md](CREDENTIAL-PRESERVATION-V3.md) et [ARBITRAGE-FINAL.md](ARBITRAGE-FINAL.md).

## Examen des frontières économiques

Les contrats existants distinguent l'acheteur, le bénéficiaire du droit, le débiteur, le créancier, le payeur effectif, la destination financière et les auteurs historiques. Les rapprocher n'autorise pas leur substitution.

| Objet propriétaire | Conclusion déductible à ce stade | Condition / réserve |
|---|---|---|
| CommerceOrder, CommerceOrderItem (F1) | Prix et snapshot financiers historiques doivent rester intacts. | Le buyer/payee/beneficiary ne font pas partie d'une règle générale de substitution ; connaître le contrat commercial, les autres bénéficiaires et les obligations associées. |
| PaymentObligation F2 | Payer, payee, created_by sont des références distinctes ; l'obligation garde son montant, provenance et état propriétaire. | Changement de débiteur/créancier exige la politique du domaine, les droits et consentements applicables. Aucun solde transféré ou obligation créée/éteinte par Accounts. |
| FinancialAllocationLine F3 | Le bénéficiaire Profile porté par une ligne d'allocation historique immuable doit être conservé exactement. | La continuité de l'appartenance économique ou du droit d'en disposer n'est pas déduite de cette référence. |
| LedgerEntry F3 / FinancialAllocation | Append-only ; corrections par faits compensatoires propriétaires. | Ne pas créer d'écriture de transfert, ni rembourser ni recalculer depuis un compte fusionné. Le ledger est opérationnel, pas une qualification légale/comptable universelle. |
| FinancialDestination / Settlement / Payout F4 | Destination, fonds réellement détenus, payout et position économique sont distincts ; les termes historiques F4 sont conservés. | Les services vérifient l'autorité payee et les conditions mono-bénéficiaire, devise, custody, réservation, destination et statut. Settlement.payee_profile a un guard d'immutabilité dans save hors transition mais n'a pas le même contrat de protection exhaustive des lignes immuables F3 ; aucun autre adaptateur Q07 ni garantie de transfert. |
| Access / AccessCredential / AccessUse | Un droit et sa représentation révocable ne sont pas un paiement ou un document privé. | Continuité du titulaire et cohérence avec Journey, révocation, expiration, usage ; autorisation métier indépendante du contrôle du compte. |
| Funding, Subscriptions, Loyalty, Recognition, Promotions, Partners | Ne pas accumuler avantages, présumer la reconduction ou changer bénéficiaires/financements. | Règles propriétaires, tiers, contraintes et conflits à examiner séparément. |

Référentiels propriétaires : [Commerce/Capacity](../../../architecture/commerce-capacity.md), [F2](../../../architecture/finance-f2-obligations-subscription-billing.md), [F3](../../../architecture/finance-f3-allocation-ledger.md), [F4](../../../architecture/finance-f4-fund-flow-settlement-payout.md), [Access](../../../architecture/journey-request-access.md). Toutes les autres dispositions restent ouvertes.

## Disposition implémentée

Le modèle `payments.FinancialAllocationLine` utilise une FK PROTECT pour beneficiary_profile, un save refusant la réécriture de la ligne existante, un delete refusé et un QuerySet propriétaire bloquant update/delete. Le contrat F3 préserve les allocations historiques et les écritures append-only. Le seul raccordement Q07 est une conservation **non mutante** de l'association exacte ligne → bénéficiaire Profile source, sans lecture des montants, devises, snapshots, métadonnées, destination, identifiant d'allocation ou informations de la tierce partie. La requête ne récupère que PK et beneficiary_profile_id.

Le plan interne reste limité à 256 références par relation ; un dépassement interdit d'affirmer la complétude. Les UUID exacts ne sont pas retournés à l'utilisateur ; le plan est interne, le checkpoint durable ne contient qu'une empreinte opaque. Le v4 ne réutilise pas les anciens checkpoints v2/v3, conservés dans leur historique. Une nouvelle ligne modifie l'observation du plan ; cela ne confirme pas une transaction financière. Aucune migration ni nouveau modèle.

Le bénéficiaire source garde son association, pas d'autorité de la cible ; aucune création de mandat, lien d'équivalence, droit à un payout, destination, devise, transfert, écriture de reconnaissance ou compensation par le plan. L'identité commune et les autorisations du tiers restent non déterminées. Q07 n'exécute aucune fusion.


## Qualification locale

Arbre code/test exact `62212eb92e19c0adf15a874fda5ca4a6d1d81046`, objet `d201409006b1fc36025912fed01c11d71156d370`. Les trois fichiers documentaires seuls sont ajoutés après le replay.

| Essai | Résultat |
|---|---|
| Premier candidat 3d02c0f PostgreSQL fresh | 28 PASS, 1 ERROR au test négatif de bulk_update, exit1 |
| Premier candidat SQLite fresh | 26 PASS, 2 skips PG-only, 1 ERROR identique, exit1 |
| Candidat corrigé PostgreSQL 16.2 UTF8 fresh | **29/29 PASS**, zéro skip, 31,234 s, exit0 et destruction base |
| Candidat corrigé SQLite 3.55.0 fresh | **27 PASS + 2 PG-only skips**, 10,910 s, exit0 et destruction |
| Migrations / double garde | No changes detected ; 373 modèles, 317 relations, 97 indirectes, zéro non classé/obsolète |

L'erreur intermédiaire est conservée : le `bulk_update` volontairement refusé (ValidationError attendue) utilise une transaction Django interne sans savepoint, ce qui marque la transaction TestCase pour rollback ; `refresh_from_db` est ensuite refusé. Correction strictement de test : savepoint `transaction.atomic()` entourant la même assertion négative, aucune modification du propriétaire F3 ou de la politique d'immutabilité, nouvelle preuve fraîche.

Les tests ciblés exécutent la création d'un contexte F3 **synthétique** non payé par les services propriétaires, puis comparent l'état exact avant/après sur 11 modèles économiques. L'examen Q07 ne crée ni paiement, ni écritures ledger, ni destination/settlement/payout, ni fonds. L'autorité F4 du compte cible sur la source est refusée. Save, update, bulk_update et delete de la ligne originale sont refusés. L'observation SQL contrôlée ne lit pas amount, currency, source_metadata ou allocation_id. Les autres tests F3 propriétaires se déroulent sur les seules fixtures de recette existantes, sans provider production, paiement réel ni intervention extérieure.

Le scope cap, l'obsolescence de checkpoint v3, le nouveau checkpoint monotone, l'absence d'équivalence d'identité et d'exécution, les règles Trust et M21 croisées sont vérifiés. Deux tests PG-only de concurrence Q07 Credential et checkpoint sont effectivement exécutés sous PostgreSQL.

```sh
python manage.py test accounts.test_q07_financial_originals accounts.test_q07_identity_revision accounts.test_account_merge_plan accounts.test_q07_credential_preservation accounts.test_q07_epoch_m21_integration payments.test_finance_f3 --noinput --verbosity 2
python manage.py makemigrations --check --dry-run
python manage.py audit_account_merge --require-classified --require-indirect-classified
```

[Extraits des preuves locales](FINANCIAL-ORIGINALS-PREUVES.md).

Aucune CI distante nouvelle ni recette utilisateur n'est qualifiée ici. Aucun ref/main/déploiement, exécuteur global, mutation de droit actif ou transfert de fonds. Les autres familles Q07, notamment la preuve relationnelle d'identité commune et les validations propriétaires/tiers, restent ouvertes.
