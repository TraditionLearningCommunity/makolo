# Lot 03 — Situations universelles, intentions et continuité de navigation

Base examinée : `TraditionLearningCommunity/makolo@c150120d4f91f98c2f1fde636338512ef2d52aa5` (PR #522). Les diagnostics ci-dessous résultent de lecture de sources à ce SHA ; aucune application exécutée, aucune capture, aucune mesure terrain. Les cas sont des contrats proposés pour la qualification, pas des résultats déjà obtenus. La priorité « plateforme sans IA » demeure.

## 1. Le point d'entrée n'est pas un domaine métier

La demande UX rapportée concerne l'expérience d'ouverture et de retour, d'interruption, de familiarité et d'environnement. Elle ne vaut pas constat de reproduction de chacun de ces cas. Un même utilisateur peut entrer par différents chemins, dans plusieurs états de connaissance. La conception doit répondre à ce qu'il cherche à faire et au contrat métier, pas le maintenir dans un écran par une règle d'engagement. Aucun score, profil comportemental ou suivi de l'environnement n'est ajouté. La familiarité est réalisée par la cohérence des repères et gestes, non par un système qui mesure la personne.

| ID | Situation universelle | Comportement attendu | Frontière / repli |
|---|---|---|---|
| U03-01 | Première ouverture ou nouveau Profile | Résoudre contexte autorisé et lecture locale, ensuite racines ; onboarding seulement si requis ; accès primaire stable | Absence de données ≠ absence d'activité ; pas de calme simulé |
| U03-02 | Retour dans une session active/après pause système | Rétablir écran, identité sélectionnée, profondeur, filtres et position utiles dans la portée actuelle | Les permissions et la validité métier ont priorité sur la mémoire UI ; si destination devenue inaccessible, retour sûr au contexte autorisé |
| U03-03 | Ouverture sans destination précise | Now expose l'attention réelle du Profile ; si calme vérifié, conclusion courte. Les autres espaces restent accessibles | Ne pas inventer de recommandations, de missions, ni reproduire Découvrir pour occuper la personne |
| U03-04 | Intention connue | Accès navigation primaire et recherche transverse ; entrer dans le propriétaire métier compétent | Now ne devient pas moteur de recherche universel |
| U03-05 | Consultation exploratoire | Découvrir, filtres déterministes, opportunités réelles et détails ; retour à la racine exploratoire | Aucune promotion vers Now sans admission autoritative ; aucune déduction de goût |
| U03-06 | Poursuite réelle | En cours ou destination explicite → état, prochaine étape, action propriétaire, résultat | Une continuité sans attention immédiate n'est pas obligatoirement Now |
| U03-07 | Action-contextuelle depuis notification/partage/deep link | Résoudre destination, Profile/Space et autorité, présenter contexte minimal, permettre retour | Si inexistant/révoqué, expliquer conséquence et accès alternatif autorisé ; ne pas chercher une autre personne par supposition |
| U03-08 | Interruption au milieu de formulaire/commande | Préserver brouillon dans stockage Profile autorisé ; si transaction incertaine, réconcilier avant rejeu ; reprendre au bon point | Ne pas convertir un brouillon ou intention locale en succès serveur |
| U03-09 | Interruption au milieu d'une lecture média | Préserver position et sélection localement si permis ; revalidation des droits média/fichier avant reprise si nécessaire | Si local non lisible, pas de faux aperçu ; ne pas exposer d'ancien média à un autre Profile |
| U03-10 | Changement volontaire d'espace/de rôle | Nouvelle autorité et navigation dans le nouvel univers ; restauration seulement d'une session UI appartenant à ce contexte | Aucun mélange de données, compteurs, brouillons, files d'attente ou portée précédente |
| U03-11 | Réseau faible, intermittent ou absent | Afficher instantanément les faits lisibles du même Profile, sans animation d'effondrement ; actualiser discrètement et réconcilier à la reprise | Les actions critiques demandent propriétaire/autorité valable ; pas d'accès ou paiement fictif |
| U03-12 | Faible luminosité, appareil étroit, forte taille de caractères, clavier ou lecteur d'écran | Thème, dimensions et accessibilité système pris en charge ; gestes alternatifs, accès identique aux actions | Environnement = contraintes explicitement disponibles au runtime, pas caméra, localisation ou capteurs ajoutés |
| U03-13 | Utilisateur peu familier ou expérimenté | Même grammaire ; intitulés naturels, affordances visibles, explication contextuelle succincte à la demande | Pas de tutoriel imposé à répétition, pas de classification novice/expert inférée |
| U03-14 | Fin de tâche, sortie ou retour propriétaire | Retour logique à l'espace d'origine, mise à jour résultat sans duplication | Ne pas retenir artificiellement le visiteur ; la résolution métier vient du serveur |

## 2. Composition selon le besoin, non selon une liste de pages

- **Now** : attention active réelle, état, conséquence, réponse, prochain mouvement ; consultation calme possible et fin légitime. Une situation peut être documentaire/visuelle ou orientée action. La première situation ne doit pas être un écran d'accueil décoratif.
- **En cours** : continuité d'une réalisation engagée (settled/my side/elsewhere/next et autres éléments selon contrat), sans redondance forcée avec Now.
- **Découvrir** : opportunités réellement accessibles à consulter, conditions, ressources, démarche ; pas un substitut à une information manquante de Now.
- **Moi / Nous** : identité, capital, relations et gouvernance selon acteur et contexte.
- **Mark** : entrée d'intention ou contenu autorisée ; conservation et continuation déterministes ; ne pas réintroduire une boîte « Mes réceptions ».
- **Métier / Piloter / Jour J / Live** : surfaces spécialisées quand rôle et occurrence le justifient, pas imposées à tous les Profiles.

La navigation primaire demeure reconnaissable. Une action n'est pas une nouvelle branche UX lorsqu'un propriétaire existe : le niveau DIRECT_NOW, FOCUSED ou DOMAIN_DEPTH découle du contrat. Au retour d'un propriétaire, la source doit être réconciliée ; le contexte UI local n'autorise pas l'action.

## 3. Croisements à qualifier

| ID | Parcours croisé | Preuve attendue |
|---|---|---|
| U03-T01 | ouverture froide, cache absent, réseau lent → réseau OK | premier rendu non mensonger ; seule la réception autoritative rend le calme ou les situations |
| U03-T02 | reprise formulaire avec réseau coupé, rotation et réouverture | brouillon préservé, revenu au même dossier autorisé, pas de duplication de commande |
| U03-T03 | notification d'un Space pendant consultation personnelle | navigation explicite vers contexte autorisé, retour à la lecture précédente ; interdiction éventuelle correctement représentée |
| U03-T04 | retour Now après action propriétaire puis refresh | ancien résultat non inventé ; continuité réelle/identité stable ; aucune réapparition artificielle NEW |
| U03-T05 | espace ancien cache en mémoire puis changement Profile | aucune visibilité transitoire du premier Profile ; résultat async tardif ignoré |
| U03-T06 | accès Mark depuis appareil modeste et contenu local, échec extraction | source conservée, aucune interprétation fabriquée, action déterministe quand disponible |
| U03-T07 | lien externe avec droit révoqué pendant pause | refus et sortie sûre ; pas de contenu privé conservé affiché par habitude |
| U03-T08 | utilisateur revient par choix à Découvrir après calme Now | aucune section recopiée dans Now ; exploration volontaire conservée |

Critères observables : mêmes identités métier avant/après hors mutation ; écran de retour stable ; pas de double commande, pas de fuite interscope ; actions conformes au propriétaire ; message d'erreur attaché à la conséquence ou à la décision. Noter scénario, environnement, données synthétiques, état serveur, cache et horodatage, résultat de l'action. Qualification séparée Web, Flutter statique/widget, intégration et appareil. Ce lot n'est pas certifié par le présent document.

## 4. Illustration conceptuelle (pas une capture)

- Avant à éviter : retour d'interruption → spinner global → accueil générique → recherche répétée du dossier → action potentiellement ancienne.
- Après cible : réouverture → même dossier local autorisé → actualisation discrète → résultat ou décision revalidée ; en cas de non-autorisation retour sûr sans données divulguées.
- Avant à éviter : racine Now vide à ouverture → conclusion fictive ou sections Découvrir dupliquées.
- Après cible : attente locale brève si nécessaire → état Now authentique (attention, calme ou impossibilité de confirmer) → navigation primaire inchangée.

## 5. Références contrôlées

- [Contrat maître Now/Ongoing/Découvrir](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md), notamment invariants, Now §§20–39, 62–77, 79–82, En cours §§54–66.
- [Grammaire d'interaction](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/ux/interaction-grammar/01-interaction-contract.md), §§2–9.
- [Local Data Kernel](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-local-data-kernel.md), §§3, 11–19, 23.
- [Sync & Continuity Kernel](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-sync-continuity-kernel.md), §§7–21, 24–29, 32–34.
- [Charte mobile V1.1](https://github.com/TraditionLearningCommunity/makolo/blob/c150120d4f91f98c2f1fde636338512ef2d52aa5/docs/architecture/mobile-visual-charter-v1.1.md), §§10, 13–17.
