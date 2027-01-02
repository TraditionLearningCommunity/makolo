# Deux recettes — Recherche Découvrir sur écran compact

Référence intégrale : [fcf7b2af2f3911815c5b46210073c7c258a6c0f7](https://github.com/TraditionLearningCommunity/makolo/commit/fcf7b2af2f3911815c5b46210073c7c258a6c0f7), fichier de référence `mobile/lib/features/discovery/discovery_screens.dart`, blob `648b3101ab46826d9685625cb993f3e676e94850`. Registres [01](REGISTRE-ANOMALIES.md), [02](REGISTRE-ANOMALIES-02.md), TR-R02/03, SP-DEC-05. Ce correctif indépendant est réalisé sur la référence avant intégration du pilote d'en-tête dynamique.

## Reproduction et cause

Pendant la qualification du header transversal, la route réelle `/discover/search` ouverte depuis Découvrir à 360 × 800 produisait deux erreurs Flutter. La même route appelée directement sur l'AppShell de référence non modifié reproduit le défaut, qui ne provient donc pas de la variation du header.

Les deux nouveaux scénarios widget utilisent `createMakoloRouter` et le vrai `DiscoverySearchScreen` ainsi qu'un store local Drift avec projections synthétiques et un transport simulé. Sur le code non modifié :

| Conditions | RED |
|---|---|
| 360 × 800, thème clair, texte ×1 | Overflow Flex horizontal 14 px (action « Affiner la recherche » et note tarifaire), vertical 28 px (colonne des commandes et résultats). |
| 360 × 800, thème sombre, texte ×2 | Overflow Flex horizontal 270 px, vertical 690 px. |

La première ligne imposait à la note un espace résiduel insuffisant ; la section de contrôles de recherche ne disposait d'aucune limite de hauteur, même lorsque les résultats devaient rester utilisables. Le clavier ne doit pas constituer un motif de changement du parent de l'éditeur.

## Correction localisée

- L'action et son avertissement de frais restent visibles et identiques, mais la ligne peut se répartir en plusieurs rangées à la largeur disponible. Aucun coût de service n'est inventé, aucune action n'est invoquée automatiquement.
- Une même zone scrollable de contrôles utilise au maximum la moitié du viewport réellement disponible. Si le contenu est plus court, sa hauteur naturelle est conservée ; si l'espace est réduit, les contrôles demeurent accessibles par défilement et les résultats disposent de l'autre partie sans chevauchement. La zone ne partage pas le contrôleur primaire des résultats.
- Même `SearchFilterBar`, mêmes filtres, champs, catégories, labels, actions et clés. L'arbre de l'éditeur reste stable quand le clavier redimensionne la fenêtre. Aucune modification des providers, du propriétaire Discovery, de la synchronisation, des critères, du contrat API, des routes, de l'authentification, de Now ni du Shell transversal.

## Qualification

Flutter 3.47.3, Dart 3.13.3, dépendances verrouillées, codegen standard ; aucun service réel contacté. Les deux nouveaux essais passent 2/2. Ils vérifient à 360 × 800 en clair ×1 et sombre ×2 : ouverture sans overflow ; clavier simulé de 300 dp ; conservation de **la même instance de FocusNode**, texte et focus après redimensionnement/saisie ; critères de recherche réellement transmis à l'owner simulé ; données locales correspondantes conservées en cas de réponse HTTP 500 ; actions de clarification et recherche de sources toujours présentes, accessibles et activables sans les exécuter ; note tarifaire conservée ; catégorie atteinte par défilement horizontal réel et sélection sans perdre le texte ; ouverture/fermeture du panneau de filtres avec maintien du critère et des résultats.

`flutter test --no-pub --concurrency=1 --timeout=45s` sur sept fichiers : 90/90 (aucun ignoré).

- `discovery_search_layout_test.dart` : 2 nouveaux scénarios ci-dessus.
- `discovery_search_keyboard_test.dart` : 4 scénarios, notamment filtre géographique, gestion des insets et texte agrandi.
- `discovery_shell_contract_test.dart`, `discovery_space_shared_flow_test.dart`, `discovery_mature_screen_test.dart`, `dg_discovery_geography_test.dart` : conservation des contrats, aperçu et profondeur, état de recherche, droits et acquisition, carte et continuité.
- `surface_loading_regression_test.dart` : 3 scénarios de récupération sans instantané.

## Limites et état de suivi

TR-R02 : défaut de rendu compact de la recherche Découvrir corrigé techniquement ; recherche + catégorie + filtres + contexte local conservés sur le parcours simulé. La disponibilité permanente des filtres de **Now**, le geste de réapparition du header et la bannière d'un Space appartiennent à leurs propres lots ; ne pas les déclarer clos par ce correctif. Le layout spécifique à la disponibilité de services externes n'a pas été redéfini. Le fonctionnement physique sur Samsung, clavier réel, traduction et autres tailles (notamment 320 dp), expérience Search Space de bout en bout, demeurent à valider. Les tests existants de Space et géographie sont des preuves de non-régression ciblée, non une recette réelle Samsung.

Candidat détaché ; pas de mise à jour de la branche, de déploiement ou de données réelles.
