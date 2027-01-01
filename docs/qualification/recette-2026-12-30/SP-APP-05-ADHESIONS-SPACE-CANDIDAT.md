# SP-APP-05 / ECO-009 : suivi des adhésions Space

Base exacte : `bec37e68759226536d394915d4268496530adbe4`. Tranche candidate, pas de recette physique ou qualification d'exécution revendiquée.

## Rupture constatée

Le contrat ECO-009 et SP-APP-05 distinguent création, adhésion, paiement et activation. Le Web dispose déjà du domaine Loyalty et de son workspace d'adhésions. L'API `OrganizationProgramAPIView(scope=space)` dépose seulement programme/niveaux/formules/récompenses et opérations de création. La profondeur Flutter `AppuisProgramDepth` lit les adhésions personnelles et ne sait donc pas consulter les adhésions collectives. Ne pas assimiler l'absence de projection à l'absence de demandes.

## Continuation owner

Le programme en scope Space ne propose la route de consultation des adhésions que si le propriétaire autorise directement LOYALTY_VIEW. La route dédiée vérifie à chaque page ce même droit, l'Espace, le programme et le sélecteur canonique de Loyalty. Elle retourne 50 éléments plus curseur signé par acteur/Espace/programme et ordonné par requested_at/id, sans décompte global ni plafond final ; les états existants restent inchangés. Les identités sont minimisées au nom de présentation, formule, état, dates et ID de ligne pour fusion. Aucun code d'avantage, adresse, email, téléphone, ni détail financier personnel. Réponse privée/no-store, y compris refus. Pas de modification des règles de domaine, pas de migration.

La profondeur commune du programme conserve parcours Profile et ajout de niveaux/formules/récompenses. L'accès Space ouvre uniquement la collection proposée par le propriétaire ; pas de requête avant action de consultation. Les pages précédentes sont conservées en mémoire pendant une acquisition, un échec ne constitue jamais un vide. Déduplication par identité de ligne ; continuation explicite ; refus efface cette collection et le changement d'acteur ignore réponse tardive. Pas de persistence de ces identités collectives dans projections Appuis personnelles ou cache disque. La lecture vérifie la lignée du runtime avant et après la requête.

## Reliquats

Activation manuelle finance existante (service, API et Web) et annulation ne sont pas raccordées par cette tranche. Le contrat sépare paiement et activation ; la projection actuelle ne fournit pas de reçu d'obligation ni d'autorisation explicite d'effectuer cette transition dans la profondeur collective. Ne pas fabriquer d'activation, de règlement ou de droit. Les mutations sensibles et le cycle complet de fidélité restent à examiner avec les contrats owner, sans réécriture. Recherche par membre, statut et analyse de coût SQL sur corpus volumineux restent distinctes. La consultation utilise le périmètre autorisé connu, pas une promesse de couverture universelle. Reprise après expiration de curseur relit la collection.

## Qualification à effectuer

Django : `loyalty.test_appuis_program_api` et suites Loyalty/autorité existantes ; nouvelle fixture 51 lignes même instant, pagination sans doublon ni fuite de codes, curseur falsifié, autre programme/Space/acteur, rôle finance réel et refus Platform, permission fraîche sur continuation. Vérifier contrôle migrations et PostgreSQL selon accès runtime.
Flutter : `mobile/test/space_loyalty_memberships_screen_test.dart` et `mobile/test/appuis_dashboard_test.dart`, puis suites Appuis, format/analyze. Cas page suivante, erreur initiale ≠ vide, refus lors de continuation, changement de contexte et réponse tardive, raccord de la profondeur par lien owner. Aucun test exécuté dans cette tranche d'assemblage ; qualification par coordination sur SHA exact, revue physique encore requise.

## Qualification effective

Backend du candidat convergé `7a6546cdb1c979c819ea3d49ee87ef81d0d9dfbf` : **27/27 Django SQLite** (loyalty.test_appuis_program_api et loyalty.tests), 9,403 s hors migrations, base synthétique neuve, zéro échec/erreur/ignoré ; SHA256 journal `ae0d494f75ea48ef9bc64a8d3a3f482d532bc38e40a06079a9045b08abf22779`. Flutter exact après formatage et lint `834d8de5fe85bdd0508d3d061a61a6e362e06af0` : **60/60 tests** dans huit suites Appuis/adhésions, analyse six fichiers sans anomalie, format stable ; SHA256 journal `3187667ecb277341dc413e16b65d7fa99c91b7caaf3748273c6356e7177531d2`. Avertissement debug de base mémoire Drift observé dans un test historique, sans échec.

Contre-revue : Mandate direct Space et permission active, Platform et autres Spaces exclus par garde et programme exact, code d'avantage jamais sérialisé. Lignée et runtime contrôlés avant/après réponse, 401/403/404 effacent observations, pas de persistance. Keyset signé une heure et scope exact, 51 lignes au maximum matérialisées ; pas de photographie exhaustive concurrente, coût du tri à mesurer sur PostgreSQL avant index éventuel. Une révocation survenant pendant une réponse déjà autorisée exige la prochaine revalidation, sans réutilisation entre contextes. Activation/annulation, chaîne paiement réellement qualifiée et Samsung restent ouverts ; SP-APP-05 reste **partielle**. Aucune mutation financière ou donnée réelle.
