# Lot 05 — Stabilité ergonomique, accessibilité et critères de qualification

Base PR #522 : `c150120d4f91f98c2f1fde636338512ef2d52aa5`. Étude uniquement. Les vignettes « avant/après » sont des scénarios conceptuels et ne prétendent pas montrer l'interface rendue. Aucun golden, navigateur, test Flutter ni appareil réel exécutés ici.

## 1. Conservation de l'identité Makolo

Respecter la charte V1.1, son thème, tokens d'espacement, typographie et couleurs sémantiques, composants et primitives existants. La stabilité n'est pas l'immobilité du contenu : les situations peuvent effectivement évoluer, être résolues, promues ou rétrogradées. Ce qui doit rester constant est la grammaire du geste, la place logique de l'action et la continuité de ce que l'utilisateur est en train de considérer. Aucun nouveau feed, animation de rétention, page universelle de tableau de bord ou redesign de Mark.

| ID | Invariant ergonomique | Critère de vérification |
|---|---|---|
| E05-01 | Repères de navigation constants et compréhensibles | ouverture, retour, deep link, changement de taille : navigation primaire accessible, même vocabulaire/icônes, contexte actif visible sans duplication |
| E05-02 | Identité stable d'une situation/continuation | lors d'un refresh sans modification sémantique, même unité, ordre justifié, sélection et profondeur conservées ; pas de marque NEW déclenchée par un pull |
| E05-03 | Ancrage de lecture | insertion/suppression au-dessus d'une zone visible : conserver ancre d'identité et décalage utile si faisable ; si objet disparu, voisin logique ou racine sans saut inexpliqué |
| E05-04 | Retour prévisible | mobile étroit N2 remplace seulement N1, retour restaure N1 ; large split uniquement après sélection réelle, ne pas afficher deux niveaux redondants |
| E05-05 | Actions accessibles sans ambiguïté | libellé/icone/taille selon primitives, propriétaire valide, niveau et confirmation appropriés ; clavier, lecteur d'écran et toucher permettent le geste ; état désactivé motivé |
| E05-06 | Textes et densité cognitive | contexte et contenu non répétés, priorité à conséquence/réponse utile ; un seul titre fonctionnel ; pas de score/compteur décoratif |
| E05-07 | Normalité silencieuse | refresh automatique, attente réseau ou reprise ne déplace pas les commandes et ne crée pas des notices persistantes inutiles ; erreur visible lorsque la conséquence est réelle |
| E05-08 | Reflow et taille de texte | pas de troncature critique, recouvrement ni CTA hors accès ; orientation, clavier, zone système, mode sombre/clair ; scroll local quand nécessaire |
| E05-09 | Navigation accessible | focus visible, ordre de focus conforme au sens, retour du focus à l'identité ouverte, icônes nommées, état non exprimé par couleur seule, alternatives aux gestes |
| E05-10 | Motion proportionnée | pas d'animation continue, réduction motion système respectée y compris repositionnement, scroll programmatique et skeleton |
| E05-11 | Chargement proportionné | skeleton seulement sans contenu local utilisable ; ne pas recréer structure et images à chaque refresh ; ne pas bloquer navigation sûre |
| E05-12 | Fichiers et médias | identité visuelle liée au contenu réel, alternative accessible autorisée, chargement à taille raisonnable, aperçu uniquement lisible, aucune ressource identifiable issue d'un scope non autorisé |
| E05-13 | Confidentialité de continuité | après changement Profile, Space ou autorité, ni focus, scroll, cache ou média révélant le contexte précédent ; conservation des données privées du bon Profile suivant le kernel |
| E05-14 | Conclusion et sortie | état calme légitime bref, pas de sollicitation décorative ; autres univers restent accessibles sans ajout de faux contenu |

## 2. Lecture du code Now : acquis et limites

Dans `mobile/lib/features/now/now_screen.dart`, `_NowViewState` associe `ScrollController`, `_selectedKey`, option `_newSituationsAvailable`. Un nouvel item de tête après scroll >=120 peut suggérer « De nouvelles informations » ; une pagination ajoutée n'est pas censée déclencher ce message. Les items secondaires possèdent `ValueKey('now-unit-${item.identity}')`, le champ a `PageStorageKey('now-field-scroll')`. Le code protège la conservation de la sélection tant que son identité existe ; PopScope ferme la profondeur. La largeur adapte contenu et split via MakoloLayout. Le test de largeur vérifie split à 960 et non en dessous ; ne pas inventer un autre breakpoint.

Ces acquis réduisent la nécessité de refonte et doivent être réutilisés. Mais le maintien d'un `ScrollController` en pixels avec une insertion au-dessus n'établit pas à lui seul l'ancrage par identité (E05-03). `didUpdateWidget` efface l'indication de nouvelles situations au changement Profile, et efface la sélection si l'identité n'est plus dans la nouvelle liste, ce qui ne démontre pas un effacement effectif si identités coïncident. Vérifier la véritable portée du widget et son parent avant conclure à une fuite : ce sont cas de qualification, non preuve de régression.

Le champ compose en colonne d'éventuels cues au-dessus de la surface, dont LinearProgressIndicator minHeight 2 pendant syncing. `MakoloFreshnessNotice` retourne SizedBox.shrink pour les niveaux non critiques, mais le parent fournit un Padding lorsque la cue n'est ni unknown ni current. Contrôler que l'apparition d'une notice vide n'introduit pas de déplacement d'espace. Le `_showRecentSituations` appelle animateTo(0, duration 240 ms) ; inspecter le respect de Reduce Motion système à cette voie spécifique, avant correction éventuelle par primitives existantes. Ne pas confondre ce diagnostic statique et observation visuelle.

Les widgets `_NowSemanticContent` et helper `_distinctPresentationText` suppriment les répétitions textuelles évidentes et ne promeuvent pas un média non lisible. Les résultats owner et l'exécution des actions restent des tests distincts des snapshots. Les tests existants vérifient notamment : N1 unités plates, répétition, N2 compact et split, text scale critique, CTA uniquement avec handoff exécutable, ouverture propriétaire native. Ils donnent une base réutilisable ; aucune réexécution dans ce mandat.

## 3. Grille de qualification (candidats, pas résultats)

| ID | Scénario et méthode | Acceptation objective |
|---|---|---|
| E05-T01 | Now 320/390/768/960/1440, clair/sombre ; sans selectedKey puis détail choisi | navigation et CTA visibles et atteignables ; aucune coupure critique ; une profondeur sur compact ; split au seuil prévu |
| E05-T02 | fort agrandissement de texte + rotation + clavier affiché | texte lisible/reflow, contrôles atteignables, aucun débordement fonctionnel ; pas de requête owner causée par simple layout |
| E05-T03 | lecteur d'écran et clavier : ouvrir, agir, retour, annuler | label/état explicite, ordre correct, focus visible et restitué, alternative sémantique au geste |
| E05-T04 | scroller une liste, injecter nouvel item au-dessus lors d'un refresh | identité lue reste ancrée ou changement expliqué et choisi ; notification optionnelle non intrusive, pas de double annonce |
| E05-T05 | pagination append en fin de liste | pas de nouvelle arrivée fictive ; pas de doublon d'ID ; échec ciblé avec réessai |
| E05-T06 | refresh automatique répétitif sur cache valide, puis revalidation requise | rectangle de la lecture/CTA stable pour bruit technique ; état critique correctement visible, message à conséquence action |
| E05-T07 | acteur résout une situation pendant N2 ; données owner changées par action | retour cohérent, issue exacte ; aucune sélection fantôme, aucun résultat fabriqué |
| E05-T08 | changement Profile/Space avec même identifiant apparent ; anciennes requêtes en vol | nouvelle portée confirmée avant restitution ; aucune fuite image/titre/selection, même à une frame |
| E05-T09 | Reduce Motion + mise à jour liste + geste « De nouvelles informations » | animations non nécessaires réduites, résultat de navigation identique |
| E05-T10 | réseau intermittent + média local et distant indisponible | information lisible maintenue ; erreur de média à l'emplacement ; pas d'icône trompeuse, contrôle accès |
| E05-T11 | aucun snapshot → chargement → calme établi / partial / indisponible | pas de layout inventant des opportunités ; états distincts, navigation toujours possible |
| E05-T12 | comparer N1/N2/owner, Web compact et Flutter | une même action ne doit pas être exposée de manière incohérente ; différence légitime selon charte ; résultat owner vérifié |

Metrics de preuve : capture des zones significatives avec données/viewport identiques, mesure de overflow, ordre clavier, labels sémantiques, repère d'identité avant/après et position de lecture, état owner avant/après, test utilisateur/automatisé du geste. Si un changement intentionnel modifie les golden, documenter la différence exacte plutôt que relâcher la tolérance. Les captures doivent être rendues et inspectées avant une déclaration de conformité visuelle. Un screenshot ne prouve pas l'accessibilité ni le bon résultat métier. Utiliser les cibles de la charte et les composants existants plutôt que redéfinir des tokens arbitraires.

## 4. Avant/après conceptuel — non-captures

**A (retour consultation)**  
Avant-type : `[liste] → [détail] → refresh complet / retour en tête`.  
Après cible : `[même unité] → [détail] → [sélection conservée / ancre du retour]`. Une situation réellement supprimée produit une sortie cohérente, non une illusion de maintien.

**B (réseau en fond)**  
Avant-type : `[notice technique] [loading] [liste déplacée]` à chaque retour.  
Après cible : `[mêmes faits lisibles, mêmes CTA autorisés]`, actualisation silencieuse ; message uniquement si la décision ou la disponibilité est affectée. La sécurité prime toujours sur la continuité visuelle.

**C (responsive)**  
Avant-type : colonnes et cartes identiques à tout écran, bouton hors zone.  
Après cible : mobile profondeur unique, grand écran split conditionnel, reflow et commandes accessibles. Aucun effet décoratif nécessaire pour matérialiser ce comportement.

## 5. Références contrôlées et limites

- [Charte V1.1 §§10–17, 20–24](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-visual-charter-v1.1.md), motion, navigation, accessibilité, normalité silencieuse.
- [Runtime charte](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-visual-charter-v1.1-runtime.md).
- [Interaction Grammar §§7–9](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/ux/interaction-grammar/01-interaction-contract.md).
- [Contrat maître Now §§37–42, 53–61, 73–75](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md).
- [Now Flutter](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/features/now/now_screen.dart) : _NowViewState, _NowField, _NowSemanticContent.
- [Now test](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/test/now_screen_test.dart) : cas media/CTAs, compact, breakpoint, text scale, duplicates.
- [Surface states](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/mobile/lib/design/surface_states.dart) : état et feedback.

La matrice prépare qualification et correction fonctionnelle ultérieures sans redéfinir le design system ni promettre une recette réelle. Distinguer les tests statiques, widgets, exécution intégrée et tests sur appareil. Ne fermer un cas qu'avec preuve correspondante.
