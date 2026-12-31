# M26 — Contraste des actions et du focus dans le thème commun

Référence applicative intégrale : [3b97b11903d268158543d9c1e28bee90af9ca70e](https://github.com/TraditionLearningCommunity/makolo/commit/3b97b11903d268158543d9c1e28bee90af9ca70e), arbre `2c79b4c111929683e094170b5066191a1ab6a558`, blob initial `mobile/lib/design/makolo_theme.dart` : `94394311b4d7260bd91b9880d81e26e9e214a9b3`. [Registre 01](REGISTRE-ANOMALIES.md) : accessibilité transversale, contraste et clavier ; [registre 02](REGISTRE-ANOMALIES-02.md) : SP-NOW-07, SP-DEC-06, SP-APP-02, NOW-R08/14, TR-R03.

Références : [Charte visuelle mobile V1.1](../../architecture/mobile-visual-charter-v1.1.md) §§3–4 ; [runtime Flutter](../../architecture/mobile-visual-charter-v1.1-runtime.md) ; [D11, matrice Makolo 2027](../../ux/makolo-2027/10-MATRICE-DECISIONS.md) ; [V29, scénarios](../../ux/makolo-2027/11-SCENARIOS-QUALIFICATION.md) ; [qualité industrielle et accessibilité](../../ux/makolo-2027/phase-2/05-QUALITE-INDUSTRIELLE.md), seuils de contraste de texte normal 4,5:1 et frontière visible de contrôle/focus 3:1 pour cette qualification ciblée.

## Défaut confirmé

Le thème explicite sombre réutilisait l'indigo de marque `#5232DB` comme foreground des commandes TextButton et OutlinedButton par défaut sur les surfaces sombres. Cela ne manifeste pas toute la palette, mais constitue un défaut de contraste transversal vérifiable. Les mêmes primitives sont consommées par plusieurs parcours personnels/collectifs et commerciaux. Le focus de champ héritait également d'un trait indigo.

Rapports de luminance relative sRGB calculés pour les couples de couleurs opaques (arrondis) :

| Fond canonique sombre | Indigo ancien | Violet clair existant #B9ACFF |
|---|---:|---:|
| Ink #0F172A | 2,41:1 | 8,85:1 |
| Low #151E32 | 2,25:1 | 8,24:1 |
| Surface #1B2438 | 2,09:1 | 7,68:1 |
| Raised #232D43 | 1,86:1 | 6,81:1 |

Le CTA de marque rempli indigo et texte blanc reste à 7,40:1. La charte conserve Indigo comme marque : modifier globalement `ColorScheme.primary` aurait déplacé les fonds de marque et risqué des incompatibilités avec les icônes/logos qui restent conçus pour ces fonds.

## Correction limitée au thème

- Foreground normal des boutons texte et contour en sombre : rôle secondaire violet clair **déjà existant**, pas de nouvelle palette ; clair : rôle primaire inchangé.
- Traité au niveau central du thème réellement résolu (y compris les boutons à styles locaux ne surchargeant que leurs dimensions), et non écran par écran.
- Bordure de focus de champ de saisie : même rôle contrasté, largeur 2 dp conservée. Label, texte, gestes, contrôleurs et actions existants inchangés.
- Fonds remplis, couleurs primitives, officiel Makolo Mark, surfaces, hiérarchie des matériaux et états sémantiques conservés. Une couleur de danger ou une surcharge locale légitime continue de prévaloir ; un contrôle non autorisé reste désactivé.

## Vérification

Flutter 3.47.3/Dart 3.13.3, verrou inchangé, codegen standard ; aucun service réel, aucun lancement d'action métier réelle. Les mesures de texte utilisent le `RichText` effectivement rendu par les widgets, contre leur fond, non uniquement la valeur théorique d'une constante. Les champs sont réellement focalisés. Les fixtures commerciales sont synthétiques et les lectures owner simulées.

RED final répété en restaurant **exactement** le blob thème de référence : 1/5 (témoin clair), 4/5 échouent uniquement sur le contraste attendu : commandes communes sombres 2,41:1, Découvrir collectif « Voir plus » 2,41:1, Appuis collectif « Tout voir » 2,41:1, bordure focus de l'éditeur commercial 2,25:1. GREEN final : 5/5.

1. Contraste effectif des labels des actions quiet et secondary sur chacun des quatre fonds, thèmes clair et sombre, couleur remplie canonique, contrôle désactivé distinct, callbacks synthétiques et absence d'overflow.
2. Véritable N1 Découvrir collectif, description repliée → « Voir plus » → « Voir moins »; libellés accessibles et geste conservé.
3. Véritable Appuis collectif (partenaires) : « Tout voir » et action créer le programme de fidélité ; texte lisible, callback synthétique inchangé.
4. Véritable éditeur d'offre commerciale personnel, même éditeur que Métier : champ nominatif focalisé lisible, trait de focus visible ; retour aux offres contrasté, CTA créer en brouillon conserve marque et contraste. Seuls GET synthétiques, aucune offre créée.

Qualification complémentaire ciblée : `makolo_theme_test`, `action_controls_test`, `behavior_primitives_test`, `ux_action_and_preview_test`, `discovery_mature_screen_test`, `appuis_dashboard_test`, `personal_offer_provider_handoff_test`, `space_work_commerce_create_test`, `discovery_commerce_primary_action_test`, `space_actor_shell_test`, `app_shell_test`. Total avec les cinq nouveaux : 162/162 sur 12 suites, aucun ignoré.
Analyse ciblée des deux fichiers Dart : aucune anomalie. Format canonique 723 fichiers, zéro changement.

## Défaut distinct et limites

Lors de la première préparation du test Appuis, le header de Reconnaissance (`appuis_dashboard.dart:338`) a produit un overflow horizontal de 55 px à 360 × 800 avec la fixture de quatre accomplissements. Le composant rendu était distinct de la commande étudiée et cet overflow persiste après la correction de contraste. La contre-vérification finale de contraste utilise donc le véritable header Partenaires, à la même taille, sans masquer l'exception préexistante. Ce problème de géométrie est à traiter séparément dans le périmètre owner Appuis ; aucun changement à ce fichier dans cette tranche.

SP-DEC-06 et SP-APP-02 : défaut du composant commun des commandes corrigé techniquement, preuves réelles widget. SP-NOW-07/NOW-R08/14 : le thème partagé bénéficie aux commandes qui le consomment ; les autres éléments utilisant explicitement `scheme.primary` comme texte/icône et les autres couleurs sémantiques ne sont pas certifiés par ce lot. SP-NOUS-04, SP-MARK-10, boutons à surcharge locale, navigation active personnalisée, focus clavier intégral, TalkBack/VoiceOver, rendu de polices réelles et mesures visuelles physiques restent à examiner. Pas de certification globale WCAG ni de recette Samsung.

Aucune altération du métier ou des accès, aucune nouvelle dépendance, aucune mise à jour de branche ou déploiement. Candidat détaché sur l'union exacte.
