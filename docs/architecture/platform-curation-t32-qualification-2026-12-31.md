# Réconciliation du test T32 avec la file propriétaire de Curation (F4)

Référence applicative : `c2c3f2c71f644d775f06865408ad974aaa039caa` (#539). Qualification CI historique rouge : job PostgreSQL services 164191471640, test `services.test_task32_opportunities.ServiceOpportunityRequirementTests.test_curator_attention_withdrawn_requires_a_real_nonterminal_journey`, `KeyError: 'withdrawn'`.

## Cause et périmètre

La [qualification F4](platform-operator-f4-curation-referentiels-2026-12-31.md) remplace l'ancienne projection fixe `context["withdrawn"]` par les files paginées `curation_lanes`. La file `withdrawn` appelle le même sélecteur propriétaire `services.attention_selectors.opportunity_curator_attention()["withdrawn_with_active_journeys"]` et garde son contrôle d'autorité. Le catalogue peut légitimement conserver une Opportunity retirée même lorsqu'elle ne nécessite plus un traitement des conséquences. Il n'est donc pas la file de travail.

Le test historique lisait une clé de présentation abandonnée avant de vérifier l'invariant métier. Aucun changement runtime, aucune modification de permission, aucun changement de sélecteur, modèle, migration ou workflow. Le test initial est conservé et raccordé aux deux parcours réellement rendus (aperçu et file `lane=withdrawn`), avec des assertions supplémentaires : nombre de dossiers, option visible du filtre, action de traitement des conséquences, lien vers le dossier dans la file, état vide après la dernière annulation. Les assertions du sélecteur owner, de son dashboard et des liaisons historiques des deux Journey sont intégralement conservées.

## Qualification réellement exécutée

Copie locale : les 3217 blobs applicatifs et documentaires de la référence sont présents ; seul un écart local antérieur dans `platform-operator-checkpoints.md` a été constaté, uniquement documentaire et non impliqué dans l'exécution. Les fichiers runtime concernés correspondent aux OID de référence. Données exclusivement synthétiques en SQLite, migrations historiques effectivement appliquées par le test runner, base créée puis détruite.

- RED : test initial chargé avant modification, `1 test, 1 erreur KeyError: 'withdrawn'` (0,460 s hors migration). Le fichier a été modifié dans la copie après import de ce test, et le rendu du traceback a donc montré le nouveau texte à la ligne 99 ; l'exception du test chargé correspond au défaut de la CI.
- GREEN : `manage.py test services.test_task32_opportunities core.test_platform_curation_queue opportunities.test_t35_staff_web`, 20/20 réussis (2,881 s hors migration), aucun skip, zéro échec/erreur ; vérification système sans anomalie.
- PostgreSQL non rejoué faute de serveur synthétique local disponible ; reste à qualifier par CI. Aucune exécution navigateur réelle, aucun déploiement, aucune donnée réelle ou modification de ref.

La correction ne revendique pas une CI verte avant sa nouvelle exécution.
