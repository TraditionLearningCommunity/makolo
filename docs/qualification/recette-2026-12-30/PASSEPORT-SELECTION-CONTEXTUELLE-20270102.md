# Passeports natifs Profile / Space — sélection contextuelle du document

Base exacte de cette intervention : `45f1e47276f80e1281f99ca662ac45237e5d91ea`. #522, familles F Moi/Nous L6/M10 et PP31. Contrats consultés : [fermeture du contenu](../../architecture/profile-passport-stage3-content-closure.md), en particulier sections 1–5 et addendum contractuel Flutter du 3 novembre, [visibilité](../../architecture/profile-passport-visibility.md), les deux registres et la matrice consolidée. Les variantes restent des projections, jamais une seconde vérité métier. Personnalisé = socle public admis dont le titulaire retire des éléments, non modification de l'audience, ni publication/mandat.

## Cause confirmée

Profile et Space affichaient une liste de cases pour tous les éléments à présenter en variante Personnalisé avant l'aperçu. Le registre PAS-08 décrit la longueur et le manque de contrôle par rubrique. Les deux parcours emploient déjà les faits de leurs owners et les exclusions exactes. Ne pas refaire les projections.

Le nouveau premier test a également reproduit un problème applicatif non évident : sélectionner/désélectionner un élément de Profile changeait la clé du FutureBuilder de toute la surface (clé complète de la sélection, avec les exclusions). Le corps monté, donc l'éditeur de recherche, la position de lecture et la rubrique ouverte, était détruit à chaque choix. L'aperçu exact pouvait changer correctement mais l'opérateur perdait son contexte. Space n'avait pas cette remontée du corps sur choix local, mais la sélection n'était pas réinitialisée explicitement dans l'état de l'écran lorsque son owner runtime/slug changeait ou que la permission de consulter disparaissait lors de la sortie de l'acteur.

## Réalisation

- `mobile/lib/features/me/passport_selection_section.dart` : une même présentation de sélection, fournie par les deux contextes. Rubrique courte ouverte naturellement, rubrique longue repliée par défaut mais développable intégralement. Aucun plafond sur les options acquises, aucune pagination fictive, aucune sélection de masse par défaut. Le compteur « inclus sur proposés » porte uniquement sur les options réellement présentables reçues; il reste exact lors d'une recherche locale. La requête filtre les titres dans cette rubrique uniquement ; les exclusions restent attachées à l'identifiant owner, pas au libellé. Deux titres identiques aux identifiants distincts restent deux choix. Une option sans identité ou titre exploitable n'offre aucune action. Les enfants repliés ne sont pas maintenus montés ; le contrôle de recherche et la sélection du parent demeurent.
- `me_passport_screen.dart` : les rubriques activités, faits établis, attestations utilisent le composant partagé. Les options sont précisément admises à Public par composition owner, indépendamment de l'exclusion actuelle, ce qui permet la réinclusion. Si l'ancienne réponse n'offre pas la composition version 1, seul le résultat Personnalisé réellement reçu fournit les options; ne pas afficher les éléments du Complet comme s'ils étaient présélectionnables. Les possibilités historiques non retournées par ce cas de compatibilité ne sont pas inventées (ce reliquat ne concerne pas le contrat moderne version 1).
- Le cache de l'aperçu Profile reste attesté par **sa clé exacte de sélection**. Dans le seul chemin de composition locale version 1, la clé de présence de la surface est désormais owner+variant, et la réponse retenue par un FutureBuilder ne peut pas justifier l'affichage d'une autre sélection du même variant : seul le cache exact le peut. Les réponses distantes sans composition conservent leur clé de requête complète. Les refus, changement de Profile/API et l'édition/confidentialité préexistants invalident leurs projections. Aucun effacement des faits privés ou élargissement d'audience.
- `space_passport_screen.dart` : liste des activités partageables du même composant, exclue par ID exact via le comportement owner préexistant, réinitialisation des choix locaux lors du changement de runtime/slug et sur départ du contexte non autorisé. L'éditeur d'un nouvel acteur ne réutilise pas les exclusions du précédent. Aucun nouveau calcul des droits.

Les ensembles d'exclusion locaux existants, les opérations PDF, vérification de l'audience, émission de version, partage et révocation restent inchangés. Aucune donnée réelle, aucun nouveau service/API, aucun droit créé, aucun export envoyé.

## Matrice complémentaire (rapport distinct pour éviter conflit avec les lots parallèles)

| Identifiant | État candidat | Preuve / reste |
|---|---|---|
| PAS-08 | Corrigée partiellement techniquement, attente recette physique | Tests natifs avec corpus de 10/11 options publiques, deux homonymes et activité privée exclue, recherche et ouverture/repli, conservation de l'exclusion exacte, un seul GET owner, nouveau contexte sans choix précédent. Les menus restent adaptés au contexte et leurs options owner. PDF/aperçu réel Samsung à recevoir. |
| PAS-02 | Enrichissement partiel | Un seul composant de présentation des options par rubrique, utilisé dans les deux écrans. Cela n'est pas la mutualisation complète de tout le Passeport. |
| PAS-10, PAS-17 | Non-régression technique ciblée | Les tests de lecture propriétaire, variantes, refus et données privées existants restent exécutés. Aucun changement de politique d'audience. Recette confidentialité réelle et autres tests restent distincts. |

Les autres anomalies PAS-01–17, dont les versions historiques et l'édition, restent dans leurs états respectifs ; aucune clôture automatique.

## Qualification locale

Isolée sur le SHA de base exact, Flutter 3.47.3/Dart 3.13.3, dépendances et sources générées déjà vérifiées, sans pub get ni changement du verrou. Tests :

    flutter test --no-pub test/space_passport_screen_test.dart test/me_passport_custom_exclusions_test.dart test/me_passport_history_test.dart test/me_passport_stage3_content_test.dart --reporter expanded

Les deux nouveaux tests effectuent les parcours normaux, et le premier échec de remontage de l'éditeur Profile est conservé comme observation. Les difficultés du premier harnais Space après changement d'acteur (route retirée) ont été corrigées en rejouant une nouvelle ouverture du Passeport après retour au Space, sans faire revivre l'ancien écran. Aucun test existant n'est supprimé ou assoupli. Les tests sont des qualifications widget/owner simulé, pas une recette Samsung ou la validation d'un partage réel.

Résultat final : **16/16 PASS**, 0 échec, 0 ignoré, sortie 0. Log SHA-256 `4229945dde6b4baa3030271c97a4af9bfd5f050354dbd61e28cd939e80cfd33f`. Analyse ciblée des cinq fichiers Dart propre, formatage canonique 5/5 inchangé, diff-check sans erreur. Aucun changement de branche, fusion ou déploiement.
