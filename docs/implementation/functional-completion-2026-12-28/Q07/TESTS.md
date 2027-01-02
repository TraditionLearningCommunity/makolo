# Preuves de qualification Q07

- Django 5.2, SQLite isolé, sans clés ni services externes, jeu synthétique. Migration complète du schéma et 19/19 tests inventaire/consentement/preflight réussis sur une base créée pour la recette.
- Rejeu consolidé sur une copie isolée du schéma SQLite de recette Q08 (0 utilisateur au moment du snapshot, migrations restantes appliquées avant exécution), 24/24 méthodes réussies. Vérification des refus 400/403/405/429, CSRF, comptage et absence de transfert, consentement courant et retrait même après épuisement du quota de mot de passe.
- audit_account_merge --format=json --require-classified : retour 0 pour la classification directe ; 316/316 candidats, 0 obsolète, 97 indirects ouverts.
- Dart SDK 3.13.3 : format des trois fichiers touchés, puis contrôle --output=none --set-exit-if-changed : retour 0, 0 changement. Dépendance flutter_lints non résolue dans cet environnement ; Flutter analyze/test et appareil non exécutés. Un test widget est fourni ; il ne constitue pas une preuve d’exécution.
- PostgreSQL, concurrence multi-processus et recette graphique non qualifiés par ce lot.

## Méthodes réellement exécutées dans le dernier rejeu

- test_creation_requires_device_association_password_and_csrf (accounts.test_account_merge_preparation.AccountMergePreparationTests.test_creation_requires_device_association_password_and_csrf) : OK
- test_different_device_can_withdraw_but_not_confirm_unknown_scope (accounts.test_account_merge_preparation.AccountMergePreparationTests.test_different_device_can_withdraw_but_not_confirm_unknown_scope) : OK
- test_outsider_cannot_list_or_withdraw_or_confirm (accounts.test_account_merge_preparation.AccountMergePreparationTests.test_outsider_cannot_list_or_withdraw_or_confirm) : OK
- test_real_web_preparation_then_native_withdrawal (accounts.test_account_merge_preparation.AccountMergePreparationTests.test_real_web_preparation_then_native_withdrawal) : OK
- test_withdrawal_not_blocked_by_shared_password_attempt_budget (accounts.test_account_merge_preparation.AccountMergePreparationTests.test_withdrawal_not_blocked_by_shared_password_attempt_budget) : OK
- test_all_consents_required_and_non_member_denied (accounts.test_account_merge_preflight.AccountMergePreflightTests.test_all_consents_required_and_non_member_denied) : OK
- test_direct_django_privilege_blocks_preparation_even_without_staff (accounts.test_account_merge_preflight.AccountMergePreflightTests.test_direct_django_privilege_blocks_preparation_even_without_staff) : OK
- test_exact_direct_counts_are_advisory_without_any_transfer (accounts.test_account_merge_preflight.AccountMergePreflightTests.test_exact_direct_counts_are_advisory_without_any_transfer) : OK
- test_security_change_invalidates_preflight (accounts.test_account_merge_preflight.AccountMergePreflightTests.test_security_change_invalidates_preflight) : OK
- test_withdrawal_blocks_preflight (accounts.test_account_merge_preflight.AccountMergePreflightTests.test_withdrawal_blocks_preflight) : OK
- test_expiry_stops_consent_and_releases_overlap (accounts.test_account_merge_consents.AccountMergeConsentTests.test_expiry_stops_consent_and_releases_overlap) : OK
- test_ineligible_accounts_are_not_accepted_by_password_only (accounts.test_account_merge_consents.AccountMergeConsentTests.test_ineligible_accounts_are_not_accepted_by_password_only) : OK
- test_invalid_creation_has_no_side_effect (accounts.test_account_merge_consents.AccountMergeConsentTests.test_invalid_creation_has_no_side_effect) : OK
- test_outsider_cannot_read_accept_or_withdraw (accounts.test_account_merge_consents.AccountMergeConsentTests.test_outsider_cannot_read_accept_or_withdraw) : OK
- test_overlapping_open_requests_are_rejected (accounts.test_account_merge_consents.AccountMergeConsentTests.test_overlapping_open_requests_are_rejected) : OK
- test_security_change_invalidates_previous_consent (accounts.test_account_merge_consents.AccountMergeConsentTests.test_security_change_invalidates_previous_consent) : OK
- test_three_accounts_consent_independently_without_verified_contacts (accounts.test_account_merge_consents.AccountMergeConsentTests.test_three_accounts_consent_independently_without_verified_contacts) : OK
- test_withdrawal_is_terminal_and_releases_overlap (accounts.test_account_merge_consents.AccountMergeConsentTests.test_withdrawal_is_terminal_and_releases_overlap) : OK
- test_wrong_password_does_not_record_consent (accounts.test_account_merge_consents.AccountMergeConsentTests.test_wrong_password_does_not_record_consent) : OK
- test_command_json_is_schema_only_and_stable (accounts.test_account_merge_inventory.AccountMergeInventoryTests.test_command_json_is_schema_only_and_stable) : OK
- test_protected_references_are_not_reassignment_candidates (accounts.test_account_merge_inventory.AccountMergeInventoryTests.test_protected_references_are_not_reassignment_candidates) : OK
- test_runtime_inventory_contains_owner_and_historical_references (accounts.test_account_merge_inventory.AccountMergeInventoryTests.test_runtime_inventory_contains_owner_and_historical_references) : OK
- test_strict_command_direct_classification_passes (accounts.test_account_merge_inventory.AccountMergeInventoryTests.test_strict_command_direct_classification_passes) : OK
- test_strict_command_reports_incomplete_classification (accounts.test_account_merge_inventory.AccountMergeInventoryTests.test_strict_command_reports_incomplete_classification) : OK

## Commande

python manage.py test accounts.test_account_merge_preparation accounts.test_account_merge_preflight accounts.test_account_merge_consents accounts.test_account_merge_inventory --keepdb --verbosity=2

## Complément indirect, base 398cf5a

- Audit installé exécuté avant et après : 370 modèles, 316 directes bit-à-bit identiques dans les exports JSON, 97 champs indirects JSON identiques en clé et type, 97 orientations candidates, aucun champ ou entrée obsolète non classifié. Comparaison CSV/JSON exacte. Le contrôle strict direct + indirect réussit sans lire de données métier.
- Tests : 31/31 en 37,158 s avec SQLite isolé, dont 29 tests Accounts (inventaire, consentements, préflight, Web/API, cinq nouveaux contrôles) et deux tests propriétaires existants : snapshot historique Commerce immuable en cas de changement de politique ; cœur du passeport immuable. Les nouveaux contrôles vérifient les catégories sensibles, la dérive du type, les entrées absentes/obsolètes, l'empreinte du préflight et la non-divulgation/non-copie d'une métadonnée synthétique.
- Le premier lancement avait nommé un module Web inexistant ; le lancement suivant, avec le bon module, échouait sur les cinq parcours Web faute de manifest WhiteNoise. Collectstatic exécuté (252 fichiers copiés, 1202 post-traités), puis reprise de l'ensemble avec les deux contrôles propriétaires : résultat ci-dessus. Aucun test ou politique de production affaibli.
- La base isolée a été copiée d'une précédente base de tests synthétiques, après vérification : zéro compte. Aucun accès à une base réelle. Makemigrations --check --dry-run : aucune modification détectée. Aucune exécution PostgreSQL ou appareil Flutter supplémentaire.
- Le registre enrichi peut être régénéré en lançant le script export_indirect.py depuis la racine, avec PYTHONPATH égal au dépôt et les réglages Django locaux. Il inspecte seulement les déclarations installées.

Verdict : orientation/régression qualifiée, aucune fermeture sémantique automatique et aucune fusion réelle.

## Simulation des conflits personnels, base 3aa0e88

- Suite Accounts : 32/32 tests réussis en 53,812 s sur SQLite isolé (copie de la base de tests synthétique dont le nombre de comptes, avant exécution, est zéro). Pas de migrations à appliquer, aucun problème de configuration signalé par Django.
- Trois tests nouveaux : favoris privés anciens, groupes multicomptes et exclusion des lignes non participantes/non pertinentes ; intérêts et préférences de sollicitation, conflit des booléens explicites, doublon interne de topic NULL et empreinte de changement à effectif constant ; cap de traitement et maintien du blocage. Les comparaisons avant/après des lignes concernées confirment la non-mutation.
- Dernière réexécution ciblée 2/2 en 4,334 s : cap atteint sur la source et sur la destination, et préparation Web réelle suivie de consultation/arrêt par API, sans données du préflight interne dans la réponse client. Aucune fusion réelle.
- Verdict : diagnostic I3 partiel qualifié dans ce périmètre, pas un plan définitif ni une autorisation d'exécution. PostgreSQL/concurrence et Flutter sur appareil ne sont pas requalifiés par ces tests. Aucun développement de l'intelligence.

## Continuité propriétaire, base f28a5e7

- 18 tests ciblés : suite du préflight, entrée Web et API, deux contrôles de révocation/maintien du dernier propriétaire d'Espace, deux tests existants de continuité des groupes personnels. 17/18 au premier passage, dont les nouveaux contrôles retrait conjoint et limite de revue ; seule erreur de fixture, le service grant_space_role n'accepte pas valid_from/valid_until. Correction du fixture synthétique par dates de validité contrôlées sur les deux mandats concernés, sans modification du service ; réexécution ciblée 1/1 réussie (2,788 s). Les 18 méthodes ont donc toutes réussi dans les exécutions cumulées ; aucune revendication d'un nouveau run intégral 18/18.
- Trois nouvelles méthodes couvrent : deux propriétaires sources alors que chaque suppression individuelle est possible, compte cible déjà titulaire et tiers restant (sans divulgation du tiers), propriétaire futur/expiré/inactif, Groupe personnel actif, exclusion des groupes archivés et des groupes externes, borne de coût et non-mutation des lignes. Le test Web/API vérifie aussi que le diagnostic reste interne.
- Base SQLite isolée, copie de recette synthétique dont la table accounts_user contient zéro compte avant lancement. Collectstatic local 252 fichiers, 1202 post-traités ; aucun avertissement de contrôle Django. Makemigrations --check --dry-run : aucune modification. Aucun test PostgreSQL/Android supplémentaire. Les anciennes suppressions testées sont des scénarios existants sur comptes synthétiques, jamais une fusion ou un compte réel.
- Seul le prédicat de lecture de mandats propriétaires est partagé avec le garde de révocation existant, sans élargir ses droits. Aucun exécuteur ni mutation de fusion, aucun propriétaire ajouté.
