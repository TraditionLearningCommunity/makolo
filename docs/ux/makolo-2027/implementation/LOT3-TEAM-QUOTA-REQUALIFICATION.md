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

## Réception effective RED/GREEN

Le coordinateur a exécuté les deux essais sur des bases SQLite de test **neuves et distinctes**, avec migrations historiques, Python 3.12.16 et Django 5.2.20 (réinstallation propre, pip check conforme). Aucun accès aux données réelles.

| Essai | Référence code | Résultat | Temps corps | Code sortie | SHA256 log |
|---|---|---|---|---|---|
| RED ciblé, test historique seul | `6d24eb12335c730f530ace02095582cd0076c46b` | 1 échec, `ValidationError not raised` | 0,107 s | 1 | `eb33a5df54d37d2b4d9d9de4cca42968b00d46f40fe49a1898166e900020155a` |
| GREEN, deux modules indiqués ci-dessus | `7ef88aaec5f0ace1b1a3c62b4f6d053c28aa54a3` | **15/15 PASS**, zéro skip/erreur | 2,002 s | 0 | `2745889540cd7376cab98537c4f372047f643d3b84cda0beee2bfc2a323b4b82` |

La reproduction isolée du RED identique à la CI exclut la nécessité d'un ordre de suite longue pour expliquer ce défaut de fixture. Le GREEN sur quota réel et tests owner adjacents établit les invariants testés (notamment refus sur saturation sans création de Mandate/TeamMembership, réattribution à capacité constante, comportement BASE sans quota). Les empreintes correspondent aux logs d'exécution conservés par le coordinateur. Cet addendum n'a relancé aucun test et ne prétend pas à une nouvelle validation de l'intégralité de la CI ou des partitions PostgreSQL sur le nouveau candidat. Aucun code runtime, droit métier, environnement réel, ref ou déploiement modifié.
