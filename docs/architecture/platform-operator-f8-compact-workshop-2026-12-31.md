# F8 — Raccordement compact de l'atelier Abonnements à 820 px

Base du correctif : `a885b13f5b87ae78bddb884807325d4794f3d84b` (candidat détaché F05, union F04/F06/F17). Référence précédente [atelier F8](platform-operator-f8-workshop-shell-2026-12-31.md).

## Preuve du défaut

[Job Chromium 164191471666](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53026280423/job/164191471666) : 122 tests réussis, 2 ignorés, 1 échec. Le scénario atelier 820 px mesure un `document.documentElement.scrollWidth` de 848 px, pour un maximum accepté de 821 px ; 390 et 1280 px réussissent sur cette exécution historique. Ce résultat ne qualifie pas les candidats ultérieurs.

L'[artefact de diagnostic 18355611947](https://github.com/TraditionLearningCommunity/makolo/actions/runs/53026280423/artifacts/18355611947) officiel a été effectivement téléchargé ; capture de l'échec et snapshot de la page Catalogue examinés. La capture montre un rail fixe de largeur 235 px et un espace de travail réduit, avec le haut du catalogue tenant jusqu'à environ x795. Le snapshot établit également la présence du formulaire Créer une offre plus bas, avec ses propres grilles basées sur les breakpoints du viewport et les contrôles natifs. Les rects hors viewport n'étant pas enregistrés, la trace ne permet pas d'attribuer par mesure le dépassement à un seul contrôle.

## Correction structurelle ciblée

- Le catalogue prend comme référence le champ de travail restant ; sa grille et ses items peuvent réellement se contracter (`minmax(0,...)`, `min-width:0`). Le desktop conserve sa composition à deux colonnes.
- Les champs des formulaires propriétaires adoptent une grille selon l'espace disponible dans leur propre conteneur, plutôt que deux colonnes forcées à une largeur de fenêtre de 768 px. Les champs larges gardent une ligne entière et les checkbox restent associées à leurs labels tactiles. Ces règles sont limitées au shell Platform et n'affectent pas les surfaces participant.
- Aucun contenu ni débordement n'est masqué, aucun seuil ou test Axe affaibli. Le scénario Playwright conserve exactement l'invariant `scrollWidth <= width + 1` aux trois tailles ; en cas d'échec seulement, il indique les classes/rects des éléments de l'atelier débordants (sans texte ni données métier).
- La compilation réelle `npm run build` a réussi avec les dépendances existantes : empreintes SHA-256 de tous les fichiers `static/dist` et du package-lock identiques avant/après. Syntaxe Node du scénario : PASS. Les nouveaux sélecteurs sont des classes sémantiques et ne nécessitent aucun changement des artefacts générés.

## État de qualification

**12/12 tests Django SQLite réussis**, base synthétique neuve (migrations appliquées puis base détruite), aucun échec ni ignoré, 2,545 s hors migrations : `operations.test_subscription_catalog_workshop`, `operations.test_subscription_features_workshop`, `operations.test_subscription_version_retirement`. Cette preuve vérifie les pages et formulaires, pas leur mise en page physique. **Aucune qualification navigateur locale n'est revendiquée** : Chromium exécutable absent ; la mesure historique à 820 demeure l'échec de référence jusqu'au rejeu. Le diagnostic de nœuds en cas d'un nouvel échec doit permettre de confirmer ou préciser la cause. Aucune fusion, aucun déploiement, aucun changement de ref et aucune donnée réelle.
