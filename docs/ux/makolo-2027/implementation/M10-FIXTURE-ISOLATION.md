# M10 — Réconciliation des fixtures Q07, notifications, Platform et S5

## Référence et causalité vérifiée

CI Django 2136f6e, job 163140392137 : erreur `setUpClass` de PushLogoutGenerationConcurrencyTests (unique `django_content_type.app_label, model`). L'ordre exact déterminé sur la découverte Django place, juste avant, une classe PlatformConcurrentConnectionTests normale (elle faisait son setup puis ignorait son test sur SQLite), deux classes PG-only ignorées, et la fixture Push sérialisée. `TransactionTestCase` fait la préparation dès le setup de classe. Un flush normal recrée les ContentType via post_migrate ; le prochain restore sérialisé insère ces clés naturelles une seconde fois.

Reproduction minimale, sur 761ca679, **RED** :
- SQLite fresh : Platform skip puis erreur Push setUpClass, UNIQUE django_content_type, exit1.
- PostgreSQL fresh : Platform PASS puis erreur Push setUpClass, duplicate key admin/logentry, exit1.
- Destruction des deux bases réussie.

Correction fixture Push : le gate feature est au niveau classe, mêmes conditions de skip, et aucun besoin de restaurer des données migrées pour deux utilisateurs et leurs endpoints créés par GenerationFixture. La fixture n'inhibe plus post_migrate. Le test Credential reçoit également le gate classe avec son besoin PG de catalogue préservé. Les corps de 7/7 tests Push et 3/3 Credential restent identiques par comparaison AST.

Le replay intermédiaire de 51 tests sur 70acec0 montre le RED initial éliminé : SQLite 43 PASS + 8 PG-only skips, exit0 ; PostgreSQL 50 PASS, 1 erreur **différente** : après les fixtures Q07 sérialisées, Platform ne restaurait que le seed d'autorités, son premier User échouait sur l'absence de BASE Profile. Les deux courses Push et les courses Q07 étaient bien réussies. Correction Platform ea5c56f : appelle le propriétaire `subscriptions.catalog_defaults.ensure_default_catalog()` avant création des profils synthétiques (catalogue technique BASE, sans tarif/abonnement commercial inventé) ; même condition PG déplacée au niveau classe, assertions inchangées.

S5 47d173ac3894272146149f3e0985c49ba90886e9 : le test beta ne peut pas dépendre d'une classe précédente ; le helper `test_support.authorization_catalog.restore_test_authority_catalog` reprend les appels de l'outil prepare_e2e et le test beta utilise cette restauration quand le catalogue d'autorité est absent. S5 a été qualifié séparément par l'agent propriétaire sur PG UTF8, 182/182 PASS, et SQLite 178 PASS/4 PG-only skips. La présente qualification teste leur composition, pas un remplacement de ces suites.

## Montage vérifié

Base 761ca679ce95485781d79817a68061ac9ab27262. Cinq blobs de S5 (y compris les deux corrections gate Q07/Push communes) + un blob Platform, aucune collision. Arbre code/test exact `0a322fe738fdfee936420dfc4d617b7d6b0337e3`, objet `68aaee6677f896c44736c1eef22a4d87a488b08e`. Le checkout relais a été vérifié en recalculant le Git blob SHA-1 et le mode de **4726/4726 fichiers suivis**, zéro divergence. Aucune ref modifiée.

## Qualification combinée effective

PostgreSQL 16.2, `SHOW server_encoding` = UTF8, port loopback et base synthétique exclusivement, Python 3.12.16 / Django 5.2.20. Migrations complètes avec accounts0017/0018 et notifications0006 effectivement appliquées. **53/53 tests PASS**, zéro ignoré, zéro échec, 84,657 s d'exécution des tests, destruction de la base réussie, sortie 0.

La fin du run atteste l'ordre réel : cinq courses Q07 (security epoch, checkpoint, Topics et Credential), Platform concurrent, deux Push concurrentes, deux beta. La cause antérieure BASE Profile manquant n'est pas reproduite, le test beta reste valide et idempotent, sa précondition as_of explicite demeure contrôlée.

```sh
python manage.py test accounts.test_q07_security_epoch accounts.test_q07_identity_revision accounts.test_account_merge_consents accounts.test_account_merge_interest_choices accounts.test_account_merge_plan accounts.test_q07_credential_preservation accounts.test_m21_q07_integration accounts.test_q07_epoch_m21_integration intelligence.test_c8_platform_creation_concurrency.PlatformConcurrentConnectionTests notifications.test_push_logout_generation automation.test_demo_seed.CanonicalBetaSeedTests --noinput --verbosity 2
```

[Preuves de la combinaison](M10-FIXTURE-ISOLATION-PREUVES.md).

## Limites

La suite complète Django 4522 et les CI distantes ne sont pas déclarées vertes. Le précédent replay SQLite ciblé 51 (43 PASS, 8 skips PG-only) et la qualification S5 178 PASS/4 skips restent des preuves distinctes, pas une prétendue nouvelle exécution SQLite de tout le montage. Les fichiers modifiés sont limités aux fixtures et à la mutualisation de l'outil de recette prepare_e2e ; aucun comportement applicatif de production, droit, contrat métier, migration ou test d'assertion n'est modifié. Q07 demeure non exécutable, sans preuve relationnelle suffisante de titulaire commun. Aucune ref/main/déploiement ni donnée réelle.
