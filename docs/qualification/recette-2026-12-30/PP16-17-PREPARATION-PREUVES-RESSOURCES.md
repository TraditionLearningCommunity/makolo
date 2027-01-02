# PP16–17 — préparation, preuve, réutilisation et partage

Référence de composition : 1871b43e4df596d1a237e6627349899ccc477d44, dont les deux différences depuis 4447aa6 sont un test Commerce et son document ; les tests présents de préparation, documents, Journey et Requirements ont été exécutés sur l'archive de convergence antérieure, sans changement runtime.

## Observations et frontières
- PP16 : `preparation/services.py` et la suite R1 proposent une préparation liée à la révision exacte et au type de justificatif. Un candidat compatible peut rendre la **préparation** READY sans créer d'assessment ; cela n'est jamais une satisfaction du Requirement d'une démarche.
- `questionnaires` fige la version publiée et valide la réponse côté serveur. Les formulaires requis contribuent à une Readiness dérivée, les facultatifs ne bloquent pas. Permission du propriétaire et scope sont vérifiés.
- `services/api_requirement_evidence.py::ServiceRequirementEvidenceAPIView` sert les deux contextes : bénéficiaire Profile ou bénéficiaire Space avec scope propriétaire. Seule la pièce de la Journey est acceptée ; un artifact superseded est refusé, une preuve soumise est une relation pending, sans évaluation ni satisfaction. `journeys/collaboration_services.py` garde la revue, le rejet, le remplacement et la version approuvée ; possession ou chargement d'une pièce ne résout pas un blocker.
- PP17 : `personal_assets/services.py` contrôle bibliothèque, version, sensibilité et provenance. Réutilisation produit un snapshot JourneyArtifact distinct, pas un changement rétroactif du contenu. `core/api/z8_views.py::PersonalResourceVersionReuseAPIView` exige droits Journey et version propriétaire et retourne explicitement satisfied_by_reuse:false. L'archivage ne supprime pas les versions anciennes mais interdit la récupération active. `services/trusted_reuse.py` revalide la politique, le sujet, la version, l'expiration, le consentement et les Proof révoquées ; pas de transmission sensible avant confirmation.
- `sharing` sépare partage destinataire, export de document et réutilisation de Journey. Un partage révoqué ne peut plus matérialiser de nouvelle utilisation ; le destinataire doit rester autorisé ; un template réutilisé ne transporte pas les données privées de la démarche source. On ne prétend pas effacer rétroactivement des copies licites déjà constituées, ni révoquer un objet d'un autre domaine par implication.
- UX commune : `mobile/lib/features/journey/journey_routes.dart` raccorde **le même** `JourneyRequirementEvidenceScreen` avec actor context Profile/Space et routes propriétaires distinctes ; `SpaceBeneficiaryIntakeScreen` est également réutilisé pour l'intake personnel. La coexistence actuelle de JourneyDetailScreen et SpaceBeneficiaryJourneyScreen ne doit pas devenir deux architectures : mutualiser les compositions et widgets existants lors d'un prochain travail d'harmonisation, sans élargissement de droits ni création de nouveaux domaines. La présente tranche ne modifie aucun écran.

## Tests réellement exécutés
Première tentative d'exécution synthétique : 63 tests, 29 erreurs de préparation des fixtures, rôle système activity-service-manager manquant parce que le harnais de convergence désactive les migrations historiques. Reprise en ajoutant uniquement l'appel à la fonction de semence propriétaire existante `authorization.migrations.0012_services_opportunity_permissions.seed_t34b_authorization`, sans changement des permissions applicatives ni neutralisation de contrôle.

**68/68 SQLite en 11,840 s** :
- preparation.test_r1_prepared_start (11)
- questionnaires.tests (7)
- personal_assets.test_q2_reuse (6)
- personal_assets.test_q2_views (7)
- sharing.test_journey_reuse (9)
- journeys.test_task31_services_core (6)
- services.test_q4_trusted_reuse (17)
- services.test_task34a_requirements.ServiceHorizontalRequirementTests (5)

**28/28 SQLite en 2,694 s** :
- sharing.test_p4_documents (15)
- sharing.test_direct (10)
- core.test_z8_secondary_surfaces_api.Z8SecondarySurfacesAPIContractTests : test_reuse_creates_journey_artifact_without_satisfying_requirement, test_resource_detail_versions_download_and_idor, test_archived_resource_remains_inspectable_but_not_downloadable (3).

Total **96 tests distincts réussis**, schéma de test synthétique, contenu synthétique, migrations historiques non exécutées. Preuves positives et refus : version exacte et preuve révoquée, accès Profile et Journey, revue document rejet/remplacement/acceptation avec notes privées non projetées, soumission idempotente d'evidence laissant l'assessment UNASSESSED, partage destinataire seulement et révocation, réutilisation sans satisfaction, export restreint et stockage privé.

## Limites et suites
PP16 et PP17 ont des mécanismes propriétaires éprouvés sur les parcours isolés Web/API et service, mais ne sont pas clôturés : aucun test PostgreSQL de concurrence ni nouvelle exécution Flutter/Samsung dans ce lot, pas de preuve d'un parcours intégral physique avec sélection, reprise hors connexion et changement Profile/Space. La convergence du parcours personnel/collectif est distincte du domaine de preuve ; la qualification ultérieure doit vérifier les mêmes étapes communes avec contextualisation, sans écran parallèle artificiel. Aucun écart comportemental reproductible n'a justifié ici un changement de code.
