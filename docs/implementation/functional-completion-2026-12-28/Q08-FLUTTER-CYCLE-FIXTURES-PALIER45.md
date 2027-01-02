# P45 — Flutter: portée du diagnostic CI et candidat local (non exécuté)

Base exacte : `4144bf6` (P42), run [52565878134](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52565878134/job/162645160197), job 162645160197. Comparaison P39 : [52554426505](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52554426505/job/162605110427).
Format/analyze/garde architecture et tests ciblés Subscription Space P42 réussis. La suite impactée a été annulée; ce n'est pas un total de la suite : 494 lignes de résultats PASS nommés, 490 intitulés distincts, 22 groupes nommés en échec, 7 exceptions timeout de 10 min. P39 : 351 lignes / 347 intitulés distincts PASS, 13 groupes échoués, 8 timeouts. Dix des 13 intitulés échoués P39 sont explicitement PASS P42 : Discovery N2 et réserve unseen, document uniformity/reader, réponse longue et poll, Ongoing, Readiness technique, ressources petit écran, continuation Form, préférences notification hors connexion snapshot. Le test Question legacy sans autorité est PASS et la Question moderne a progressé jusqu'au POST (toujours absent).

## Candidat limité (6 fichiers)
- `conversation_mature_repository_test.dart`: tous les tests widgets de cette fixture partagent la même DB native; les traces C1 premier chargement montrent Timer périodique 20 s de ConversationRealtime.acquireInbox et Timer retry 0,88 s de _schedule. Unmount dans finally, pump(Duration.zero), dispose explicite de l'adaptateur de **test** après unmount, drain, fermeture DB hors fake clock. Pas de suppression du realtime ni modification runtime. C1 détail attend état réellement visible au lieu de 150 ms arbitraire; listes attendent la donnée, vérifient invitations dans leur panneau réellement accessible et l'erreur explicite après action Actualiser, aucune fausse absence. Cache non vide et erreur source préservés puis 403/effacement et état permission refusée. Les assertions C2 et C1_bus restent inchangées sauf lifecycle, leur passage n'est pas établi.
- `resource_resilience_checkpoint4_screen_test.dart`: Timer(0) exact StreamQueryStore.markAsClosed pendant StreamBuilder.dispose, puis !inTest (deux cas). Ouverture test DB et fermeture hors fake clock; reuse du PresentationHarness.testWithLocalStorage existant (unmount finally + pump(Duration.zero)). Les états disponibles n'affichent plus les notices passives obsolètes conformément au local-first silencieux. Maintien navigation, compteurs inconnus, premier échec non vide, message de reprise, document acquis, refus de preuve et droits. Normal PDF indisponible : vrai bouton Télécharger le PDF désactivé et absence de FileRecords; sensible : partage/download désactivés et aucune copie. Pas de permission inventée.
- `objective_organizer_screen.dart`: réel RenderFlex overflow 0,300 px dans le Row du bandeau, à viewport 393. Le bandeau horizontal persistant est désormais dimensionné par largeur intrinsèque, minWidth du viewport, scroll seulement sur excédent, aucun seuil de tolérance ni retrait de bouton, pas de modification de permissions. `objective_organizer_view_modes_test.dart`: mêmes contrôles modes et hiérarchie, exception nulle à 393 et 320, scroll vers commandes accessibles, test draft utilise lifecycle existant.
- `notification_preferences_screen_test.dart`: Null check exact MakoloThemeContext.makoloSurfaces dans NetworkStateCue déclenché par fixture MaterialApp sans extensions Makolo; ajouter thème officiel. Aucun changement de garde : zéro PATCH hors ligne, PATCH unique en ligne, erreur de confirmation + retour lecture seule après perte de réseau.
- `conversation_point_ux_test.dart`: _inlineChanged programme setState; test précédent saisit puis tape avant rendu du bouton actif. Pump de la frame intermédiaire, assertion FilledButton.onPressed != null et préservation stricte du POST exact et du payload. Hypothèse instrumentale à confirmer en CI, pas preuve de réponse réussie.

## Registre des 22 groupes P42
| Groupe | Cause immédiate observée | Statut candidat |
|---|---|---|
| C7 Space projection offline | Tavily absent | Hors phase IA, preuve gardée, test non supprimé |
| Question free-text | 0 POST | frame intermédiaire et activation contrôlée |
| Notification offline mutation | thème null, overflow cascade | fixture thème |
| Conversation details | Gérer les demandes d'entrée absent | non traité; contrôle owner et présence hors écran à vérifier |
| Modes organizer | overflow 0,300 px | correction runtime et contrôle géométrie |
| Conversation C1 first list | timers periodic 20s + retry 0,88s; timeout | cycle fixture |
| C1 first detail | LoadingState présent | attente bornée état réel + cycle fixture |
| C1 invitations indépendantes | titre conversation absent | acquisition vérifiée puis erreur invitation explicite |
| C1 empty with invitations | ancien libellé Invitations absent | badge et panneau propriétaire |
| Organizer pending draft | Timer(0) Drift puis timeout | cycle fixture |
| Space Passport | CupertinoNavigationBarBackButton absent après sheet | non traité; vérifier modal réelle et changement acteur |
| Resource hub | notice passive ancienne absente | fixture corrigée, navigation et compteurs inconnus maintenus |
| C1 offline/revocation | timeout 10m | cycle fixture, cache et refus inchangés en substance |
| Documents first acquire | Timer(0) Drift puis timeout | cycle fixture |
| Documents known 1,6x | !inTest après timeout précédent | cycle fixture, pas de verdict functional |
| Document normal offline | Bad state No element (ancien tooltip) | contrôle bouton PDF désactivé + aucune copie |
| Document sensible offline | ancienne notice absente | actions désactivées + aucune copie |
| C2 N1 Points | timeout 10m | cycle fixture, assertions conservées |
| Trust collection failure | Timer(0) Drift puis timeout | cycle fixture |
| Trust révoquée | !inTest | cycle fixture, assertions de refus conservées |
| Post-login handoff | ancien titre Connexion absent | non traité; contrat d'écran à confirmer |
| C1_bus composer | timeout 10m | cycle fixture, assertions conservées |

Les messages Drift multiple DB sont des symptômes/avertissements, pas une preuve à eux seuls. Le test timeout est **non validé** même si ses premières assertions fonctionnelles réussissent. Quatre groupes non traités, dont C7 explicitement hors phase IA. Les autres restent à vérifier, aucun PASS attribué au candidat. SDK Flutter indisponible localement, aucun bootstrap contourné. Vérifications seulement code et traces CI : correspondance des hashes Git des 6 sources P42, diff ciblé, contrôle git diff --check sans avertissement. Aucune IA, CI relâchée, production, déploiement, fusion ni push. Relancer les mêmes contrôles sur candidat autorisé; format/analyze à qualifier.

Qualification du coordinateur : Dart SDK 3.13.3 autonome, version canonique ; format appliqué sur les six fichiers, un seul fichier modifié, puis contrôle format --set-exit-if-changed 6/6 et zéro changement. Flutter SDK complet non disponible, aucune exécution de widget tests ni analyze locale. Les conclusions Django finales P42 sont 4 497 tests, 4 408 réussites, 86 ignorés, 2 échecs et 1 erreur exclusivement IA, conservés sans suppression. Les 5 anomalies précédemment corrigées ne sont plus présentes. Six groupes PostgreSQL et APK debug réussis. Aucune certification de l'appareil.
