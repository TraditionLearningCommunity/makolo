# Jour J et Makolo Live — lecture opérationnelle et couverture

Base exacte : `d1449f3c6ca8632bcf80e29f99b87e44b164cd61`. Registre 2 : LIVE-R01/R03/R04, JJ-R05 (partiel, fuseau et recette physique distincts). Couverture PP05/PP10. Le contrat mature unifié `docs/ux/Makolo_Jour_J_et_Live_Contrat_Cible_Mature_Unifie_2026-11-09.md` (§ lecture de réalité observée, couverture distincte, compact/reality-first) et la projection propriétaire `operations/occurrence_experience_facts.py` gouvernent cette correction.

## Déficit concret au HEAD

Le renderer commun Profile/Space ne présente plus de dump de maps suite aux correctifs précédents. Il continue cependant à composer une carte pour chacun des faits, à répéter son domaine, et à placer les horaires prévus avant les faits opérationnels. La couverture explicite PARTIAL/UNAVAILABLE est consommable dans l'enveloppe owner mais non affichée; l'absence de faits affichés ne permet pas de déduire absence d'événement. Le label de phase « En cours » de la fenêtre Live est facilement confondu avec un début effectivement constaté. L'aperçu Jour J ne montre ni couverture ni vérité du premier fait.

## Correction de cause commune

- Le renderer Live conserve chaque fait déjà autorisé, son label/valeur, vérité et moment effectif si présent; il les compose par domaine (Ma situation, Opérations, Démarche de mon Espace, autres faits projetés), sans répéter chaque responsabilité ni inventer groupe absent. Le double contexte personnel bénéficiaire/mandaté n'impose pas deux pages.
- Couverture explicite, sobre : PARTIAL, UNAVAILABLE, ESTABLISHED ou non établie; l'absence de faits reçus n'est pas une preuve d'absence d'activité. Un état Live mis en cache et devenu non actualisé n'est pas présenté comme observation actuelle. La dernière lecture, lorsque disponible, est distincte de l'instant du fait.
- Les faits passent avant le contexte prévu; préserver les dates sans heure (aucun minuit inventé), ne pas transformer une destination prévue en position observée ni un horaire en fait réel. Distinguer fenêtre de suivi ouverte et état effectif de l'Occurrence.
- Dans Jour J, conserver l'aperçu d'un fait seulement, avec la même lecture de couverture et de vérité et le handoff owner existant; ne pas reproduire toute la page Live.
- Aucun producteur, API, règle d'admission, fenêtre, mandat, lien/permission, Scanner, profondeur ou appareil modifié. Le serveur continue à décider exclusivement des sections et actions. Aucun flux/delta/position/média fictif introduit. La source backend peut exposer des snapshots PARTIAL ou UNAVAILABLE mais pas un stream complet; cette tranche ne revendique donc pas de suivi temps réel exhaustif.

## Vérifications à exécuter

Quatre tests widget ajoutés au renderer existant : (1) simultanéité des deux rôles personnels et conservation des faits distincts, compact 360×800, horaire prévu sans faux début; (2) Space avec faits opérationnels et institutionnels mais pas de fait participant, observation ancienne, aucune profondeur inventée; (3) distinction des couvertures indisponible/partielle/inconnue avec absence honnête; (4) aperçu Jour J orienté vers exact lien autorisé, valeur et vérité explicites. Rejouer `occurrence_experience_content_test.dart`, `jour_j_live_closeout_test.dart`, `occurrence_continuity_l6_test.dart`, `occurrence_sync_revocation_l6_test.dart`, `occurrence_scope_parser_l6_test.dart`, `occurrence_owner_queue_continuity_test.dart`, `occurrence_readiness_scope_test.dart` et `occurrence_scanner_context_race_test.dart`, format/analyse ciblés. Préserver les tests propriétaire existants : `operations.test_o4_occurrence_live_api`, `operations.test_o3_live_queue` selon disponibilité. Les tests sont préparés; aucun résultat de runtime n'est attribué à ce candidat avant exécution réelle par la coordination.

## Reliquats

Ordre de priorité entre faits d'un même domaine reste celui fourni par le propriétaire, pas de score ou d'inférence locale. Les vrais changements temporels, sources de faits plus riches, observations de positions et médias, couverture de producteurs, fuseau de référence de l'Occurrence, Web et qualification opérateur sur appareil restent à examiner séparément. La nouvelle présentation ne remplace pas la recette Samsung. Pas de main, déploiement, mutation de données réelles ni déplacement de ref par ce candidat.


### Qualification effective

Code formaté `98a24769b8e842dead88d7f4833c959afd30e9d3`, arbre `c78fa09c24a8cd1551579245d764fbdae9ad41bf` ; deux blobs Dart formatés et vérifiés, analyse 2 fichiers sans problème. 8 suites Flutter ciblées (occurrence_experience_content, jour_j_live_closeout, occurrence_continuity_l6, occurrence_sync_revocation_l6, occurrence_scope_parser_l6, occurrence_owner_queue_continuity, occurrence_readiness_scope, occurrence_scanner_context_race) **44/44 réussites**, 7s, exit0, journal SHA256 `7e54dae775d343467c5ec8b714665a38618d0b6de8a550b712479285112bf5c0`. Producteur et autorité backend inchangés ; aucun nouveau test serveur/PG, Web ou Samsung exécuté. Matrice 513 entrées conservées, quatre ID concernés uniquement ; aucune clôture physique.
