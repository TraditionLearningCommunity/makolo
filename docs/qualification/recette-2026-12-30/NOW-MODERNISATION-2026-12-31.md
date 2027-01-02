# Now — modernisation Profile et Space, bilan d'implémentation et qualification

31 décembre 2026. Mandat urgent 14:03 CAT. Branche de convergence : fix/discover-a-continuation-context-20261014 (#522). Références : [contrat UX Now](../../architecture/ux-now.md), [contrat maître](../../ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md), [contrat collectif](../../ux/Makolo_Contrat_Space_Now_et_Decouvrir_Gele_2026-10-06.md), [architecture locale](../../ux/makolo-2027/09-ARCHITECTURE-LOCALE.md), [états et local-first](../../ux/makolo-2027/04-ETATS-LOCAL-FIRST-NOW.md) et [qualification PP21–24 historique](PP21-24-TEMPORALITE-NOW-MARK.md). Les preuves antérieures restent distinctes des nouvelles.

## Livrables

- [Audit, corrections et preuve backend NOW-M1/M2/M5/M6](NOW-M1-M2-M5-M6-BACKEND.md), final 149afdd (code 577a7323).
- [Flutter NOW-M3/M4/M5/M6, tests et captures](NOW-M3-M6-FLUTTER.md), final 54cd9236 (code a1d4bb8).
- [Web NOW-M3/M4/M5/M6/M7 : tests migrés, navigateur et captures](now-modernisation/web/RAPPORT.md), code 8f87112f et correctifs backend.
- [Capture mobile Profile](preuves/now-flutter-20261231/now-profile.png) · [Capture mobile Space](preuves/now-flutter-20261231/now-space.png) · [Web Profile desktop](now-modernisation/web/captures/profile-desktop.png) · [Web Space desktop](now-modernisation/web/captures/space-desktop.png).

## Chaîne et décisions

La sélection appartient aux owners et à la projection serveur ; le client détient son contexte, l'état local et des calculs sûrs. La présentation Flutter réutilise NowSelector, NowView, NowSituationPresentation, LoadedContextSearchBar, NowMediaViewer et les routes propriétaire existantes. Web mutualise la normalisation et les fragments de situation, actions, média, focus et recherche. Profile et Space ne sont ni des modèles métier fusionnés ni deux UI indépendantes. Le niveau d'attention, la nature de l'action, l'exigibilité et l'autorité ne sont pas inventés en présentation. S1–S5 composables ; une unité simple peut être plate, une relation (S5) peut présenter plusieurs cartes, le média (S2) peut dominer ou rester discret, une attente (S4) reste possible dans une composition média ou relation. Le média ne déclenche pas la profondeur métier. Le bouton générique remplacé par un pictogramme accessible ne supprime pas l'action propriétaire.

Corrections métier démontrées : Journey liée à une occurrence DRAFT non admissible à Jour J ; suppression de la limite arbitraire de trois attentes ; distinction confirmation de réception Obtention et confirmation d'une démarche ; temporalité Space à l'instant observé ; normalisation autorisée Profile/Space et protection des médias. Un faux calme a été reproduit avec 21 démarches synthétiques : 20 silencieuses et une plus ancienne avec étape obligatoire échue. Une fenêtre saturée propage désormais une couverture partielle et ne proclame plus le calme sans preuve ; aucun curseur factice. La couverture exhaustive au-delà des fenêtres propriétaires reste une amélioration indépendante ; ne pas la confondre avec la correction de ce faux calme. Les enregistrements spécifiques de la base réelle de Gilbert ne sont pas modifiés ni qualifiés par ces essais.

## Qualification effectivement exécutée

| Domaine | Référence et preuve |
|---|---|
| Backend | 105/105 sur f97d76ac, puis 106/106 sur correctif 577a7323 (schéma courant SQLite, sans migrations historiques dans ce profil) et test complémentaire pagination 1/1. Preuve RED distincte. 34 SQL / 6 648 octets inchangés sur cas de prévisualisation ciblé. |
| Web et backend réconciliés | **54/54** essais Django sur SQLite synthétique avec historique migré (réutilisé pour replay après couverture, aucune migration nouvelle), 17,288 s hors migration ; quatre viewports Chromium, sept captures, zéro erreur JS de page. Réel test Client HTTP + interception locale ; pas un navigateur de production. |
| Flutter Now + Space | **116/116** sur onze suites réelles, 0 échec/ignoré, SDK Flutter 3.47.3 et Dart 3.13.3, analyse ciblée finale propre. Captures 390 × 844 exécutées et inspectées. Rejeu des deux échecs de CI et test session B/repository A. |
| Stabilisation parallèle #541 | 2c4a7477 : 1 666 tests impactés et 13 tests abonnement distincts, Mobile CI verte. Les sept erreurs des fixtures historiques de Jour J avaient été corrigées et requalifiées sur 017407 (145/145 SQLite normal). Stage Now 5ac078 a révélé 2 échecs (1683 réussis) et 4 lints ; les correctifs ont été rejoués dans le lot Flutter 116/116. Ne pas additionner les suites recouvrantes ni attribuer ces comptes à la future CI intégrée. |
| Sécurité / release | PostgreSQL local bloqué par socket ; CI officielle au nouveau SHA nécessaire. Samsung, accès aux données réelles, APK final, et qualification sécurité complète restent distincts. Aucun déploiement, fusion main ni migration de base réelle. |

## Matrice du mandat M7

**Exécuté** signifie vérifié dans les tests cités ; **partiel** signifie un volet automatisé existe mais la recette de l'ensemble ou sur appareil reste nécessaire.

| Scénarios | État et preuve |
|---|---|
| 1–9. S1 plat, Card unique décision, plusieurs cartes relationnelles, dominante texte/média/action/attente, relation, combinaison | Exécuté par tests de composition, captures Flutter/Web. Les 8 valeurs d'archétype utilisent le même rendu ; ce n'est pas une recette complète de leurs domaines. |
| 10–14. Plusieurs formats, sans média, indisponible, séparation lecteur/profondeur | Tests exécutés pour image+texte+PDF lien/route, retrait/refus et ouverture indépendante. Lecture native audio/vidéo/PDF et galerie sur Samsung encore à qualifier. Space ne fabrique pas de média privé/personnel. |
| 15–16. Action directe et confirmation, situations simultanées | Exécuté sur tests owner et projections/fixtures ; aucun paiement, accès réel ni confirmation sur compte réel. |
| 17–20. Recherche/filtres, absence de résultat, partiel, calme établi | Exécuté Web/Flutter et backend, y compris test de saturation et pagination sans faux calme. Recherche locale ne garantit pas le corpus non acquis. |
| 21–24. Local-first avec/sans contenu, révocation, Profile↔Space | Tests de rendu de snapshot, états d'absence/révocation, protections de session, scénario Space A→B et tests historiques de continuité. Mode avion/arrêt processus réels restent à qualifier. |
| 25–26. Responsabilités, Web desktop/mobile | Exécuté sur fixtures de projection périmètre et tests Web avec quatre viewports. Périmètres métier des huit archétypes restent hors certification exhaustive. |
| 27. Grandes polices et accessibilité | Composants accessibles et contrôle de rendu visuel ; pas de campagne TalkBack/VoiceOver ni certification générale de tous thèmes. |
| 28. Restauration après média/profondeur | Rejeu navigation et séparation + retour testé, conservation locale par acteur. Persistance Web après navigation complète et métriques réelles réseau/batterie restent à qualifier. |

## Limites et suite

Le changement est une implémentation de la modernisation fondée sur les capacités déjà présentes, pas une refonte des domaines ni une prétention à livrer les algorithmes de pertinence reportés. Les quatre exemples métier observés dans la base réelle, la fatigue visuelle après plusieurs sessions, les médias natifs en réseau dégradé, les recettes physiques et la sécurité supply chain sont à qualifier. Un build Android sera lié à son SHA réel ; aucun ancien APK ne doit être présenté comme correspondant à cette intégration. La CI globale et les migrations PostgreSQL sur ce nouveau SHA doivent être suivies avant toute décision de livraison. Aucune affirmation de production ou de certification des 28 scènes sur Samsung.
