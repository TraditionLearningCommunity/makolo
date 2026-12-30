# Qualification backend réconciliée M21.2 + Q07

Références : montage M21.2/M24/P51 `a816074b5d2505df7bbfd7838fd2818cec6ee713` (111/111 Flutter déjà qualifié, non réadditionné), Q07 `661498c2263598bc562e1cfd774542a3261d2c30`. Premier objet réconcilié `db8114b6c96d05d31321885a28c5a0c120994814` (arbre `868f8a1ac414155e349076e491398ebd96a74dc5`), puis cumul Q07 Groups/Space `0740800ff2135aa2a645f8348baf2e687166e0f2`. Objet avant preuve finale `0ad57a4608e752434eb2f7a915ce4180296063fa`, arbre `3199e07c366cc8383196bdf6d5549235e8057917`. Les 34 chemins du Q07 cumulé sont disjoints des 33 chemins M21.2/M24/P51. Aucun code runtime n'est réécrit pour la qualification. Seuls une sonde croisée `accounts/test_m21_q07_integration.py` et un ajustement de fixture TransactionTestCase M21 sont ajoutés au montage.

Les 15 fichiers backend du premier montage (6 M21.2, 8 Q07 comprenant template et test, 1 sonde) ont été comparés à leurs OID exacts. La qualification finale ajoute les sources exactes du cumul Groups/Space et remplace uniquement le test de concurrence M21 par une fixture compatible avec la suite composée. Les documents historiques de chaque contribution sont conservés et ne sont pas reproduits. La copie locale backend distincte contient les mêmes sources exécutables que le montage; les fichiers Flutter déjà qualifiés ne sont pas requis par cette exécution serveur.

## Méthode et périmètre

PostgreSQL 16.2 UTF8 local, nouvelle grappe initialisée, processus isolé sur boucle locale, compte et base exclusivement synthétiques; mail mémoire et Firebase désactivé. Le `--keepdb` de Django peut afficher « Using existing test database » lors de la création de la base de test; la grappe était neuve et le journal montre les migrations du début jusqu'aux feuilles actuelles. La grappe est arrêtée après la commande. Les bases d'autres travaux et de production ne sont pas consultées. Aucun déploiement ni mutation de branche.

Commandes de tests (environnement DJANGO_ENV=test, paramètres de PostgreSQL local explicitement renseignés) :

```sh
python manage.py test notifications.test_push notifications.test_push_logout_generation \
 core.test_mobile_api_contract.MobileMVPAPIContractTests.test_jwt_refresh_logout_and_password_change_invalidate_old_credentials \
 accounts.test_account_merge_consents accounts.test_account_merge_indirect \
 accounts.test_account_merge_interest_choices accounts.test_account_merge_inventory \
 accounts.test_account_merge_plan accounts.test_account_merge_preflight \
 accounts.test_account_merge_preparation accounts.test_account_merge_ownership_handoff \
 groups.test_q07_owner_transfer_guards organizations.test_q07_space_owner_guard \
 accounts.test_m21_q07_integration \
 --verbosity 2 --noinput --keepdb
```

Premier run : 73 tests collectés (26 M21, 46 Q07, 1 sonde), 72 effectivement exécutés verts, incluant la sonde, mais **une erreur de setup** du test concurrent Q07. Le journal montre une collision `django_content_type_app_label_model_76bd3d3b_uniq`, sur `(admin, logentry)`, pendant la désérialisation de la base de recette. La classe M21 TransactionTestCase non sérialisée avait émis post_migrate après flush, recréant des clés naturelles avec de nouveaux identifiants; le test Q07 suivant, serialized_rollback=True, restaurait ensuite les données d'origine. La correction consiste à donner aux deux tests de concurrence M21 `serialized_rollback=True`, conforme aux fixtures Q07. Cela inhibe le post_migrate de teardown et restaure la même référence; aucune assertion supprimée ni aucun mécanisme métier touché. Le premier run est conservé comme échec de composition de fixtures, non une suite verte.

Le second run monte le Q07 cumulé exact, ajoute les trois modules `accounts.test_account_merge_ownership_handoff`, `groups.test_q07_owner_transfer_guards`, `organizations.test_q07_space_owner_guard`, et crée une base PostgreSQL neuve de nom `test_makolo_reconcile_latest`, explicitement absente de la liste initiale des bases. Le graphe est appliqué à nouveau intégralement, pour exclure une perte de données de migration par l'ancienne fixture. 82 tests collectés (73 + 9 ciblés). Le premier test DB `test_postgres` a été conservé isolément; aucun usage de la grappe Q07 d'un autre agent. Pas de nouvelle campagne 169 tests ni addition de résultats de deux bases. Les qualifications sont indépendantes des 111 Flutter et des tests précédents.

## Sonde croisée

Deux comptes fictifs source et destination préparent une consolidation sans exécution. Ils consentent à la préparation; la source choisit une disposition privée pour un intérêt non public. Deux sessions JWT de la source enregistrent le même appareil, et la destination enregistre son propre appareil indépendant. Le logout avec le vrai bearer de la première session et son reçu de génération ancien doit blacklister son refresh, sans désactiver le nouvel enregistrement ni l'appareil de destination.

Comparaison exacte des lignes du plan de préparation, participants, consentements et choix avant/après. L'intérêt privé doit conserver son propriétaire et son statut, aucun intérêt n'est rattaché à la destination et aucun compte n'est désactivé. La nouvelle session de la source et celle de la destination doivent retrouver une préparation non exécutable sans divulgation d'identifiant ou libellé privé; une tentative POST d'exécution n'est pas permise. L'ancien refresh échoue; le refresh récent reste utilisable. Aucune fusion, aucun enregistrement FCM réel.

Les règles propriétaires sont inchangées : l'effet du logout porte sur la session et le reçu de génération, non sur les autorisations de fusion ni les droits métier. Une préparation valide n'est pas une preuve d'identité commune ni une exécution de fusion. Les limites R1 et Q07 restent explicitement ouvertes : appareils et sessions physiques, rétablissement réseau, désactivation distante non confirmée, parcours complets et exécuteur Q07 non autorisé.

## Résultats

Voir [extrait PG de qualification](preuves/reconciliation-backend-M21-Q07-20261230.txt). Le graphe statique avait déjà été vérifié : conflits {} et feuilles accounts.0016_account_merge_interest_choice et notifications.0006_push_endpoint_registration_generation uniques, Django check 0, makemigrations --check --dry-run : No changes detected. Cette exécution vise maintenant l'application réelle des deux migrations dans une base PostgreSQL neuve et les tests de non-régression conjoints.

Les résultats ne sont ni une CI distante ni une suite exhaustive. Aucun main, PR/ref, Vercel, APK, base réelle, compte réel ou autre programme n'a été modifié.

**Verdict terminal de la qualification commune cumulée : 82/82 tests PASS PostgreSQL 16.2 UTF8 (33,169 s de tests hors migrations), zéro échec ou test ignoré, Django check 0.** Les 274 migrations ont été réellement appliquées à la nouvelle base distincte, les deux migrations accounts.0016 et notifications.0006 sont explicitement OK. Les 4 tests de concurrence (2 générations push, 1 choix privé Q07, 1 verrou de handoff Groups) réussissent dans le même run et la sonde croisée JWT réussit. 22 blobs backend contrôlés après exécution, zéro divergence. Les résultats sont indépendants du run initial non vert et ne lui sont pas additionnés. La grappe PostgreSQL est arrêtée; les deux bases de test restent synthétiques et isolées. Le cumul Q07 est maintenant intégré au candidat backend de qualification, sans changement d'un seul fichier runtime M21.2/M24/P51 ou Q07.
