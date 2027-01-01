# Résultats de veille — acquisition par page et continuité locale

Base exacte : `4f9a79076d2603b209bf11d80ac32ee90d35d5d8`. Registre 1 REV-041.01–02/05, REV-042.03–06, et couverture PP28. La correction s'inscrit dans le contrat Discovery et le kernel de continuité : le moteur de recherche et les critères restent propriétaires; la page présente seulement les résultats reçus pour la veille exacte.

## Cause confirmée par lecture du code

`DiscoveryWatchResultsScreen` partageait un booléen de refresh pour toutes ses pages. Avec le cache de la première page disponible, passer à la suivante pendant la relecture courante pouvait appeler `_refresh()` qui quittait immédiatement car une autre page était en cours. Une ancienne réponse pouvait aussi mettre fin à la représentation de la nouvelle acquisition après changement de veille/repository. Une page vide supprimait entièrement le bouton Précédent; une page sans cache n'affichait pas de navigation. La source owner de résultats est déjà définie par le repository, clé `watchId:page`, et la projection existante utilise ce même couple sous ProfileStore. Ne pas confondre un 404 de page (pagination devenue hors limites) et une suppression de la veille sans fait owner supplémentaire.

## Modification

- Requêtes et états de refresh liés au repository exact (identité de runtime/compte), à la veille et à la page. Revenir à une page encore en cours réemploie sa requête non terminée; passer à une autre ne la bloque pas. Une terminaison tardive ne réécrit pas l'état courant. Les streams stables de projection et de source suivent le même scope; pas de relecture locale redondante préalable.
- Conserver une page locale autorisée pendant sa relecture silencieuse. L'invalidation owner de la page masque la projection même si l'ancienne émission n'a pas encore disparu; l'indisponibilité temporaire conserve la page acquise. Pas d'inférence de révocation sur les autres pages ou d'effacement global.
- Distinguer page non acquise/invalide, page acquise vide, et dernier résultat vide conservé en échec réseau. N'afficher « aucune correspondance » que pour la page reçue; le prochain lot ne peut être demandé que si le propriétaire l'annonce. Précédent reste accessible si on se trouve au-delà de la première page, même si la page courante est vide, en acquisition ou devenue indisponible.
- Handoff N2 propriétaire existant conservé, aucune action métier ajoutée, aucun changement d'API, stockage, critère, scheduler, droit ou IA. Bouton Réessayer explicite lorsqu'aucune page n'est disponible; pas de double actualisation dans le header de cette situation.

## Preuves à établir

Nouveau fichier de tests widgets `discovery_watch_page_continuity_test.dart` : vrai écran, vrai selector/format de projection, double déterministe du repository (pas de vraie requête HTTP). Quatre exercices : page suivante pendant refresh, aller-retour sans duplication de requête, terminaison de la page antérieure sans libérer la page actuelle / page vide avec retour; refus owner source même si vieille projection encore émise; switch veille puis compte avec réponses retardées; page conservée vide vs page manquante offline. Tests préparés mais non déclarés exécutés par cette tranche. Rejouer depuis le SHA de convergence exact avec format et analyse et suites Discovery local-first/selector/wire existantes. Les tests de l'API owner `discovery.api.test_mature_discovery` restent pertinents; l'API n'est pas modifiée.

## Limites

Pas de prétention à refonte de la veille, à surveillance périodique/IA effective, à intégration externe, ni à une recette Samsung. Une veille et ses possibilités de recherche ne sont pas des droits d'engagement. Les cas de changement des critères pendant lecture, transport réel, rendu physique et résultats multi-pages sur appareils restent à qualifier. Aucune ref, déploiement ou donnée réelle modifiée.

### Qualification effective

Le premier rejeu a reproduit un défaut du candidat : le callback de setState retournait le Future affecté à la map de requêtes, provoquant une exception de widget sur les quatre nouveaux scénarios. Correction par bloc synchrone sans modifier la requête. Format des deux fichiers et quatre lint accolades de la fixture. Contre-revue : DiscoveryRepository conserve identité d'objet, streams et ValueKey no cross context, refus page-local, aucun autre défaut de concurrence trouvé dans ce périmètre.

Code exact `2be4b5dbbda0444a5c12ad12f7a78cdfbe8b3c16`, arbre `21622f28ba2aec1d550c0ce45ca6883bdc4e0e14`. Quatre widgets 4/4 au rejeu ciblé puis **101/101** dans 6 suites discovery_watch_page_continuity, discovery_mature_screen, discovery_mature_selector, discovery_stage08_local_first, discovery_space_shared_flow, discovery_wire (8 s, exit0). Analyse deux fichiers propre, format stable, SHA256 journal `fe4638acd07603b2ec46a125099ec60f85b3d799278ed299a14b5a2c98972df7`. Les 513 lignes du registre sont conservées ; sept IDs enrichis, restent partiels. PP28 couverture conditionnelle (pas de schéma, de moteur, de cadence ni d'autorité ajoutés). Pas de test réseau HTTP réel, backend, PG, Web, Samsung ni changement des critères pendant GET.
