# Now — Profile et Space : M3–M6 Flutter

Référence de réalisation commune 017407e825c7f15be58fb5c620ae60c6ce8d118c. Comparaison du 31/12 avec bce0ade4ca9c2cc0d75ae5e7a186cda115972be3 : 17 commits d'avance, aucun changement des fichiers Now/media/filter concernés. Les 12 blobs source/test historiques modifiés ont été contrôlés avec le SHA GitHub avant rédaction. Le HEAD distant de #522 était bce0ade au contrôle initial. Aucun ref déplacé, aucun workflow, aucune base réelle, aucune distribution.

Sources : mandat urgent 31/12 (775 lignes), docs/architecture/ux-now.md, docs/ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md, contrats Space Now/Découvrir et architecture, docs/implementation/functional-completion-2026-12-28/Q08-W1-NOW-MEDIA.md, docs/ux/makolo-2027/04-ETATS-LOCAL-FIRST-NOW.md, docs/qualification/recette-2026-12-30/PP21-24-TEMPORALITE-NOW-MARK.md, projections actuelles NowSelector et SpaceShell. Contrats historiques sous d'autres noms à raccorder à l'inventaire NOW-M1. Aucun nouveau domaine ou kernel.

## Chaîne effective et décision de présentation

Django/owners → snapshot local → NowSelector → NowSituationPresentation → NowView, commune à Profile et Space. NowView conserve sélection, recherche, position, complément de sélection et profondeur N2; routes owner existantes. Nouveau niveau attentionLevel exclusivement lu du serveur : foreground visuellement principal, autres niveaux sans promotion arbitraire; fallback historique de l'ordre seulement si champ absent. « Aussi maintenant » ne sépare plus arbitrairement le premier item : seulement lorsque l'emphase descend. Aucun changement d'admission, classement, droits ou vérité métier.

| Motif | Décision |
|---|---|
| S1 sens/context/conséquence | Titre et profondeur ciblés, texte dédoublonné, ligne plate; une situation simple ne nécessite pas de Card. |
| S2 média | Reconnaissance associée au sujet sous vignette, image/vidéo de compréhension/constat pouvant dominer, documents/audio en lignes lisibles; ressources secondaires par binding préparation/tour/action. Le même média n'est pas redessiné simultanément dans N1 et N2 de la sélection large. |
| S3 action | Handoff owner et contrôles de décision existants; un groupe de décision directe concrètement disponible peut s'articuler dans une Card unique; la Card n'est pas la frontière de situation. |
| S4 attente | Turn, horizon, exit explicites composables même lorsque S2/S5 domine; aucune attente fictive ajoutée. |
| S5 composition | Relation propriétaire vérifiée, membres en blocs lisibles distincts, y compris plusieurs Cards quand justifiées; résumé et membres préservés. |
| Profondeurs | Titre/icone d'approfondissement → N2, média → lecteur, action → propriétaire. « Lire dans Makolo » supprimé, « Voir les détails » générique remplacé par icône avec tooltip. Actions sémantiques conservées. |

La recherche conserve le filtrage local littéral, accent-insensible, par titre et texte réellement projeté. Choix de réponse seulement parmi les valeurs owner effectivement présentes; petit popup plutôt qu'un panneau à 85% de l'écran, réutilise LoadedContextSearchBar sans changer les surfaces riches. Un résultat nul n'est ni calme ni absence métier; couverture partielle explicite sans « éléments chargés ». Pagination manuelle pendant filtre, ordre serveur inchangé, reset à changement de Profile/Space, clés de scroll distinctes. Les avertissements de fraîcheur nécessaires à une action restent; la barre passive redondante et les notices sans contenu ne poussent plus le contenu.

## Média, autorité et continuité

- NowMediaViewer existant (image/zoom, vidéo et audio par PrivateVideoControllerFactory, PDF par PrivatePdfView, document texte et export explicite). Galerie images via accès précédent/suivant dans le même lecteur; pas de nouveau moteur de média.
- Le client n'accepte que l'URL exacte du propriétaire et du resourceRef. Le Space ne peut jamais utiliser l'API me/now/media/journey-artifacts; seul le media use de reconnaissance publiée exactement projeté et dont actor/viewer correspondent peut emprunter le transport existant. La vraie projection Space actuelle ne contient pas ces bindings. Aucun média ni permission fictifs. L'API directe d'action personnelle n'est pas remise à Space; les handoffs owner existants restent.
- Le catalogue média est borné à la situation/acteur/profile : un changement de contexte, un binding retiré ou une révocation observée invalide la lecture et les exports ouverts. Les leases par binding empêchent un retour après retrait; une nouvelle situation indépendante n'invalide pas arbitrairement un lecteur. La route focus reste distincte.
- downloadForProfile et getPresentationImageForProfile sont des extensions additives du transport existant : jamais de transfert au compte d'une connexion ultérieure; vérification avant requête, refresh et acquisition; suppression du fichier partiel en cas de changement. Les anciennes méthodes publiques restent compatibles avec les clients existants. Les aperçus Now utilisent cette autorité de transport explicite.
- Cache existant de reconnaissance publiée, distinct des artefacts privés transitoires; révocation serveur explicite évince le cache, panne transport/5xx peut conserver une photo déjà acquise. Les bindings privés ne sont pas stockés durablement. Respecter l'export volontaire. Le viewer ne revendique pas une lecture carte/graphique/Live qui n'est pas supportée par ce contrat média. Carte et Makolo Live gardent leur owner; faute de projection Space média privée explicite, pas de contournement.

## Qualification

19 scénarios nouveaux dans mobile/test/now_modernization_test.dart : 5 tests de transport/projection/autorité, 4 interactions réelles via NowView (relation+attente, groupe de décision, filtre, document opposé à profondeur et révocation), 8 compositions synthétiques d'archétypes au même moteur Now, 2 captures optionnelles de la vraie surface Profile/Space. Les huit fixtures ne prouvent pas l'effectivité des huit owners et leur projection runtime; aucun test physique Samsung n'est déclaré.

Run proposé avec SDK et dépendances vérifiés, depuis mobile :
```bash
flutter test test/now_modernization_test.dart test/now_screen_test.dart test/now_selector_test.dart test/now_media_viewer_test.dart test/now_media_in_app_test.dart test/now_owner_action_test.dart test/now_n2_focus_test.dart test/space_now_composition_test.dart test/now_gallery_scenarios_test.dart test/now_cross_surface_contract_test.dart
MAKOLO_NOW_CAPTURE_DIR=/path/to/isolated/evidence flutter test test/now_modernization_test.dart
flutter analyze
```
Les captures optionnelles sont des rendus de vrais widgets, non des maquettes; les anciens PNG restent historiques, pas des preuves de ce candidat. Le SDK Dart 3.13.3 disponible a formaté les fichiers modifiés ; la résolution de flutter_lints et des autres packages est absente. Aucun test Flutter, analyse de types, golden, capture ou build effectivement exécuté au moment de l'enregistrement; vérifier par CI autorisée de convergence. Aucune affirmation de qualification visuelle. Le cache publié fait encore une revalidation du propriétaire à nouvelle ouverture pour sécurité; pas de mesure de trafic ni de nouvelle stratégie ETag ni de promesse de suppression de tous les retéléchargements. Les gestes vidéo/audio/PDF, l'accès aux ressources sur un Samsung et le cycle écran de verrouillage restent à qualifier. Pas de swiper horizontal de galerie (précédent/suivant accessibles, zoom existant). Le calcul d'attention et les éventuelles anomalies métier des situations expirées/confirmées relèvent de NOW-M2 backend et de la convergence, jamais d'une suppression cliente.
