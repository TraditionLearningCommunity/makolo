# Lot 3 — Requalification du contrôle de quota TeamMembership

## RED officiel et cause

[Run 53279672116, job 164999254402](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53279672116/job/164999254402), SHA publié b5f99b18 : 4 847 tests, 3 009,881 s, 106 ignorés, un échec (aucune erreur) : `subscriptions.test_domain_enforcement_lot3.SubscriptionDomainEnforcementTests.test_team_limit_blocks_new_member_without_creating_mandate`, ligne 56, « ValidationError not raised ». Log exact consulté. Les fichiers `subscriptions/test_domain_enforcement_lot3.py`, `organizations/team_entitlement.py` et `organizations/services.py` sont identiques au parent candidat `6d24eb12335c730f530ace02095582cd0076c46b` (blobs respectifs 575f68445fc7aaf35e687470d28408ed5e559be5, 3727ab2862949f948cc23528b55e079b9140bee9, 7d173732e2b8902a63a1482d06087e0816ff1211).

Le test historique remplaçait la définition `subscriptions.entitlements.resolve_entitlement`, pas le symbole utilisé par le contrôle d'admission `organizations.team_entitlement.resolve_entitlement` importé au chargement du module. La suppression du second contrôle redondant a révélé l'absence de quota réel dans cette fixture : le BASE technique n'en déclare pas. La défaillance du test est explicable sans hypothèse d'ordre, de catalogue ou de cache. La qualification de runtime reste séparée.

## Delta test uniquement

Les trois assertions TeamMembership historiques utilisent désormais le vrai FeatureDefinition et le service canonique de grant, comme les tests `subscriptions.test_lot3_enforcement.RuntimeFeatureEnforcementTests`. Quota 1/usage 1/refus, absence de membre actif ET Mandate quelconque ajouté pour ce profil/espace. Quota 2 saturé/usage 2 : édition d'une responsabilité existante conserve le même TeamMembership sans consommation supplémentaire ; le vrai resolver est observé avec wraps au point d'appel owner, aucune décision simulée. BASE non configurée : valeur None vérifiée dans le vrai resolver puis admission historiquement prévue. Le test Activity original est conservé strictement.

Aucune modification de décision, modèle, migration, permissions, ou logique runtime. Pas de test supprimé ni assertion relâchée. Ce changement n'est pas une preuve que le nouveau candidat a passé les tests : l'environnement de l'agent est indisponible. Qualification ciblée attendue (settings de test, DB jetable) :

```sh
python manage.py test subscriptions.test_domain_enforcement_lot3 subscriptions.test_lot3_enforcement
```

Reproduire au préalable le test historique seul sur parent exact, et comparer au GREEN. Les partitions PostgreSQL déjà réussies attestent leurs propres scénarios seulement, pas une exécution de la nouvelle fixture. Aucun déploiement, ref ni donnée réelle.
