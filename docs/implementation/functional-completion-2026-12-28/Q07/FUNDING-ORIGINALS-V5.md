# Q07 / M10 / PP36 — Funding : préservation du contributeur original (plan consultatif v5)

Base groupée examinée : `084a51f3558a192735723be19a7efe94b0f8a482`. Référence PR #522. Cette tranche complète [PARTIAL-OWNER-PLAN.md](PARTIAL-OWNER-PLAN.md) et [FINANCIAL-ORIGINALS-V4.md](FINANCIAL-ORIGINALS-V4.md) après le GO de direction. Elle n'est ni un transfert financier, ni une décision de même titulaire, ni un exécuteur de fusion.

## Justification et disposition

`funding/models.py:FundingContribution` représente une **intention de contribution volontaire**; le paiement demeure propriétaire de la réalisation. Le modèle protège explicitement au niveau de son `save` : financement, contributeur, montant, devise, référence client. La liaison à une `PaymentObligation` peut être effectuée une fois par le propriétaire Funding et doit respecter le contributeur, le montant et la devise. `delete()` d'une contribution auditée est refusé. Le service `funding/services.py:create_funding_contribution` applique l'éligibilité et l'état d'ouverture, crée l'intention puis lie une obligation unique. Il ne prouve pas que la contribution a été payée. Le QuerySet Funding ne fournit pas la même protection bulk que F3 : aucune garantie exhaustive contre écriture directe/administrative ou SQL n'est revendiquée.

La disposition déductible, accordée par l'invariant de conservation historique, est limitée à **conserver la référence originale du contributeur**. Elle ne rattache pas l'obligation à la destination, ne modifie ni le débiteur ni le bénéficiaire, ne fusionne pas deux contributions équivalentes et ne modifie ni solde, ni couverture, ni droits. Les décisions actives Funding / Payment / Finance restent propriétaires; les neuf classes de dispositions autorisées ne se substituent pas aux validations nécessaires.

Le plan v5 ajoute une seule relation `funding.fundingcontribution.contributor_profile` aux observations déjà qualifiées du plan v4. Lecture SQL : PK, contributor_profile_id et payment_obligation_id, filtrés sur les seuls comptes source et plafonnés. Seuls l'identifiant technique de la contribution et du contributeur original figurent dans le résultat interne; un HMAC opaque lie l'observation de la référence d'obligation sans exposer cette dernière, ni montant, devise, titre, contenu ou référence client. La liaison opaque n'établit ni paiement ni droit. Ce résultat interne n'est jamais renvoyé aux participants. La destination peut seulement enregistrer un checkpoint consultatif, une fois les consentements courants de préparation obtenus.

Un cap dépassé bloque explicitement la complétude; aucune confirmation finale ni mutation ne devient disponible. Le passage v4→v5 crée une révision advisory de checkpoint lorsqu'un examen est de nouveau demandé; les anciennes versions restent historiques, inchangées, et ne sont pas des plans d'exécution. Une nouvelle contribution source change l'observation; un nouvel examen identique garde son checkpoint. La génération de sécurité et les règles de session M21 restent inchangées.

## Cartographie de clôture

| Périmètre | Statut au présent candidat |
|---|---|
| Contrôle distinct des comptes, période de préparation, retrait, sécurité monotone et choix Topics | Tranches existantes préservées; couverture des autres mécanismes sensibles non exhaustive. |
| Examen versionné | Plan consultatif v5 proposé; conservation v2/v3/v4; pas de confirmation définitive. |
| Funding | Conservation exacte du contributeur historique; pas de réaffectation, transfert, déduplication, ou paiement. |
| Contrats économiques actifs, obligations, droits d'accès, mandats, validations tierces | Réservés aux véritables décisions et verrous propriétaires, aucune autorisation implicite. |
| Réconciliation finale sessions, intensions locales, révocation et clôture source | Impossible à certifier sans plan final et exécuteur autorisés; M21 existant reste autonome. |
| PP36/Q07 | Mise en œuvre partielle strictement non mutante quant aux patrimoines; Q07/R13 et gates M10 non clos. |

## Tests et état de preuve

Nouveau module : `accounts.test_q07_funding_originals`. Les trois scénarios utilisent de vrais services Funding de création synthétique d'intention non payée, vérifient l'exclusion de la cible et du tiers, le refus avant consentements et pour l'acteur non autorisé, la stabilité de toutes les lignes économiques et du montant collecté, les guards propriétaires `save/delete`, l'étendue exacte des colonnes SQL, le cap, et le passage d'un ancien checkpoint v4 conservé à un checkpoint v5 idempotent. Les assertions existantes de version courante deviennent 5; les versions historiques v2/v3 sont conservées. Aucun paiement, appel provider, réconciliation financière ou donnée réelle.

```
python manage.py test accounts.test_q07_funding_originals accounts.test_q07_financial_originals accounts.test_q07_credential_preservation accounts.test_q07_identity_revision accounts.test_q07_security_epoch accounts.test_account_merge_plan accounts.test_account_merge_preparation funding.tests
```

Les fichiers Python sont syntaxiquement valides. Le coordinateur a matérialisé l'archive Git exacte `d6065f68dc6aa962f1658af1aafe4f00e2121d3e` et exécuté les sept modules Accounts ci-dessus (hors `funding.tests`, non exécuté). Django 5.2.20 / Python 3.12, schéma courant synthétique, seeds propriétaires historiques, sans migrations historiques complètes. SQLite : 36 tests collectés, 32 PASS et 4 conditionnels PostgreSQL ignorés. Une première exécution avait 3 erreurs de fixture de groupe, corrigées uniquement dans le harness local par le seed prévu, sans modifier tests ni runtime. PostgreSQL 16.2 : première suite 36 collectés, 33 PASS et 3 erreurs de fixture après flush des données de souscription dans des TransactionTestCase. Les trois cas identiques de concurrence ont été rejoués séparément sur une base de test fraîche et réensemencée : checkpoint concurrent idempotent 1/1, événement epoch concurrent 1/1, déconnexion/reproof sérialisées 1/1. Aucun test ni assertion affaibli. Les bases synthétiques sont détruites et serveurs arrêtés. Ce sont des preuves ciblées distinctes, pas une exécution intégrée PostgreSQL 36/36. La qualification des migrations historiques complètes, la CI globale et Q07 exécuteur restent ouvertes. Aucun transfert d'actif, de droit ou de paiement réel.
