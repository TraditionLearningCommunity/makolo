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

## Complément de qualification du 31 décembre — replay réel

L'étape initiale ci-dessus demeure historique : les dépendances manquaient alors. Depuis, la CI Mobile du stage exact 5ac078107d7cba5e2449fddb5c24265d25936978 ([run 52963248985](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52963248985), job 163981135794) a exécuté 1683 tests réussis et deux en échec. Analyse : quatre infos lint de Now. Le rapport précédent ne doit donc pas servir d'affirmation d'une CI verte.

- Correctif lint b8820d13a14dd354078cf05cbccf1c9d6f6256d5 : quatre infos résolues, sans changement d'assertions ou de comportement.
- Correctif a1d4bb8375b10c08697c0532382bc9cf1bc12749 : l'ancien scénario Space local-first avec session absente ne rendait plus le snapshot car le NowView recevait un Profile nul. La source correcte est le repository local exact, avec ActorContextController du même Profile. Une session étrangère active entraîne refus de rendu et de refresh; le transport média ne dispose d'API qu'avec une session du même Profile. Pas d'autorité ajoutée. Le test historique de changement de Space est conservé à l'identique et un test négatif session B / repository A ajouté.
- Le test document échouait uniquement par attente IO réelle avec horloge fake. L'attente est maintenant bornée, exécutée en IO réelle; l'assertion couvre effectivement le texte lu et l'unique requête owner, puis révocation, disparition de l'action d'export et séparation avec la profondeur. Aucune assertion affaiblie.

### Exécution locale

Flutter 3.47.3, Dart 3.13.3, dépendances résolues. Source stage 5ac078 et 16 blobs historiques de baseline rétablis à leurs SHA distants exacts; générés copiés à l'identique après build_runner (SHA256 DB 30d4773a30b7064d06045be456b96033034b0f967398ff48b39a6291c340a800 ; projection dcc5972313364761e18c88d4c4078b0c20381ad6cdf78d7173abfc721f1b2d8e). Deux blobs lint et quatre fichiers de correction a1d4bb8 appliqués; format 4/4, analyse ciblée finale « No issues found! ». L'analyse complète du stage + lint avait déjà donné « No issues found! » après restauration de baseline. Aucun build Android ne résulte de cette exécution.

Commande réellement exécutée, depuis mobile, avec capture optionnelle du vrai widget :

```bash
MAKOLO_NOW_CAPTURE_DIR=/path/to/isolated/evidence \
MAKOLO_NOW_FONT_DIR=/path/to/flutter/bin/cache/artifacts/material_fonts \
flutter test --no-pub --concurrency=2 --reporter expanded \
  test/now_modernization_test.dart test/now_screen_test.dart \
  test/now_selector_test.dart test/now_media_viewer_test.dart \
  test/now_media_in_app_test.dart test/now_owner_action_test.dart \
  test/now_n2_focus_test.dart test/space_now_composition_test.dart \
  test/now_gallery_scenarios_test.dart test/now_cross_surface_contract_test.dart \
  test/space_foundation_stabilization_test.dart
```

**116/116**, zéro échec/ignoré, durée rapportée 13 s hors initialisation du runner. Rejoué après suppression du dernier import inutile. Inclut les 19 scénarios nouveaux, le nouveau test de mismatch actif et tous les tests historiques des onze suites (y compris les deux échecs de CI reproduits auparavant). Les tests de widgets/sources synthétiques ne certifient ni Samsung réel, ni performance réseau/mémoire, ni effets métier sur production. Le prochain état de CI intégré doit être mesuré sur le SHA d'intégration, pas déduit des tests ciblés.

### Preuves visuelles effectivement rendues

- [Profile 390 × 844](preuves/now-flutter-20261231/now-profile.png)
- [Space 390 × 844](preuves/now-flutter-20261231/now-space.png)

Rendu WidgetTester / RenderRepaintBoundary, thèmes Makolo et police de substitution Roboto + MaterialIcons du SDK chargées pour l'examen (Flutter test Ahem initial impropre à la lecture). Données entièrement synthétiques; pas de vraie photo, de donnée de production ni de capture Samsung. Les deux PNG ont été ouverts et comparés : focus par icône, barre de recherche proportionnée, S5 deux membres figurés en cartes distinctes, état d'attente associé au tour, autre situation plate. Ce sont des captures du code Flutter exécuté, non des maquettes ou des nouveaux goldens officiels. La démonstration de lecture document vient du widget test précis, pas de ces deux images. L'absence de preuve visuelle d'un média réel dans ce couple de captures n'est pas une validation des variantes multimédia. Qualification physique vidéo/audio/PDF, galerie sur appareil, scénarios de performance et APK de convergence restent distincts.
