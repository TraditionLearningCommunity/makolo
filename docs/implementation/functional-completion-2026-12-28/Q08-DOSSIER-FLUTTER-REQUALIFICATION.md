# Q08 — Requalification Flutter Dossier et Projet

Base locale 29f18bd918bafe2636c290446d151527fdcb4f0c, équivalente à l'arbre du palier 03 publié. Contrats : dossier-2027-universal-contextual-ux-2026-11-12, project-layout-ux-2026-11-12 et makolo-mes-demarches-projets-dossiers-journeys-experience.

- Deux échecs intégrés reproduits indépendamment : les attentes de mise en page, gestes, informations projetées et navigation étaient satisfaites, mais le framework signale un timer Drift en attente lors du démontage de l'arbre. La bibliothèque programme un nettoyage d'abonnement à délai nul lorsqu'un StreamBuilder se désabonne. Une première relance ciblant ces deux cas les valide, puis révèle le même défaut de fixture dans les autres tests du même écran. Le nettoyage de tous les onze tests Widget Dossier démonte explicitement la surface et fait progresser l'horloge avant le contrôle de fin de test et la fermeture de la DB mémoire. Les fixtures gardent addTearDown(database.close). Aucune assertion métier, graphique ou de confidentialité supprimée.
- Le contrôle de contexte Objective comparait la représentation textuelle de l'espace dans l'URL (%20 contre +). Les deux encodages de paramètre query sont admissibles. Assertion portant désormais sur les paramètres réellement décodés, y compris une valeur contenant un + et une tentative d'ajout d'un autre paramètre : le service reçoit exactement le nom du contexte demandé, sans paramètre injecté.
- Les deux tests historiques d'expansion ProjectDescription dépassaient la hauteur d'une fixture Scaffold non scrollable. Dans la surface propriétaire réelle, le composant est dans un ListView et peut grandir verticalement. La fixture reproduit ce comportement : zone scrollable, défilement jusqu'au bouton de repli, clic réel, contrôle du retour à trois lignes et du reset après changement du texte. La première relance élargie avait donné 11 Dossier réussis, puis 3 anciennes erreurs liées à ces deux fixtures. Corrections de qualification uniquement ; aucun changement runtime, aucun artifice de masquage.

Validation finale : Flutter exact 3.47.3/Dart 3.13.3, SDK et cache partagés, copie indépendante sans .dart_tool initial partagé ; génération déjà présente des deux fichiers .g.dart copiée, pub get --offline. Le format canonique du dépôt write puis check est passé (670 fichiers, aucun fichier modifié par check). **16/16 tests** réussis en relance séquentielle sur les six fichiers :

- dossier_compact_layout_test.dart : 2 ;
- dossier_2027_overview_test.dart : 3 ;
- dossier_2027_contextual_test.dart : 3 ;
- dossier_people_screen_test.dart : 3 ;
- objective_dossier_context_test.dart : 1 ;
- project_description_test.dart : 4.

La validation couvre exclusivement ces tests Flutter unitaires/Widget, notamment petit écran, navigation de responsabilité, filtrage, confidentialité de projection, états vides/partiels, échéances, et expansion/repli. Elle n'est pas une recette sur appareil Android ni une certification de tous les parcours ou des intégrations backend. Aucun push, merge main, déploiement, changement de permissions ou développement d'intelligence.
