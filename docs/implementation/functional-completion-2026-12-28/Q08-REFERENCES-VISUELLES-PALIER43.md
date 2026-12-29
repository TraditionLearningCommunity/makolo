# P43 — Références visuelles sombres réconciliées

Base P42 `4144bf6e520f54599a519367645bc94f43db9cfa`. [CI E2E 52565877917](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52565877917/job/162644879582) : 177 succès, 2 ignorés, 1 échec (3 comparaisons de captures agrégées), 180 scénarios. [Artefact officiel 18164513626](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52565877917/artifacts/18164513626), SHA256 archive vérifié `4b8ab2416f50b56ccdfc27d02d665d91f64af6008ddc7fb7097c1a0e172088dd`.

Les neuf images actual/expected/diff ont été ouvertes et comparées visuellement. Les fichiers expected correspondent aux trois blobs exacts de P42. L'analyse indépendante des pixels rouges de comparaison et des pixels RGB confirme :

| Capture | Dimensions attendu → obtenu | Pixels différents | Proportion exacte sur image attendue | Cause et verdict |
|---|---|---:|---:|---|
| Discovery sombre | 1440×4815 → identiques | 114 036 | 1,6447 % | Recherche + 7 CTA : contraste approuvé P41. Zéro différence RGB hors leurs rectangles (+2 px de frange). |
| Discovery proximité sombre | 1440×3561 → identiques | 72 150 | 1,4070 % | Recherche + 4 CTA : contraste approuvé. Zéro différence RGB hors leurs rectangles (+2 px). Carte, rayon, 4 résultats et disposition inchangés. |
| Scanner sombre | 1440×1177 → 1440×1173 | 19 120 | 1,1281 % | Évolutions du shell/contrôles déjà examinées P41 et contraste corrigé. P39 actual → P42 actual : dimensions 1440×1173 identiques et 22 278 différences RGB dans les 2 seuls CTA, zéro ailleurs. |

Playwright rapporte un ratio arrondi de 0,02 pour chaque comparaison, stable sur deux captures par cas. Le nouveau test de contraste a effectivement réussi sur six configurations scanner/Discovery × clair/sombre : contraste texte normal 7,3998:1, survol 9,0406:1, contour/focus sombre 6,3993:1, dimensions et contrôles focus conservés. Aucun changement de données, d'autorité, d'action, de disposition ou de contenu n'a été relevé sur ces fixtures. Pas de certification matérielle caméra ni d'accessibilité totale.

## Manifeste des PNG exacts du runner

Sous `e2e/specs/visual.spec.mjs-snapshots/` :

| Fichier | SHA256 | Blob Git exact |
|---|---|---|
| discovery-dark-desktop-chromium-desktop-linux.png | `c643b26f7321b18c76ae02fe7f18fe160e67488ea45437573e2790fdda01813c` | `371f8417688f65b9c2621d6b218b576a23a9d813` |
| discovery-nearby-dark-desktop-chromium-desktop-linux.png | `217098aff15788a25c41b53876072e7c1e80feed4308d1c62197ea3bfaf653f4` | `5b2691fce637fc2502cd4e417fd802465e5ea965` |
| scanner-dark-desktop-chromium-desktop-linux.png | `8566ab3418897c5cb2346c3ae7a3d89d77ec9a985fe052f00a1c80e98e87ab95` | `e31a45d63a87ffa4059df9248116052902da5d15` |

Les trois blobs préparés sont identiques aux octets actual du runner. Seules ces trois références sont à actualiser. Aucun snapshot local d'un autre Chromium, aucune mise à jour automatique, aucun seuil ou timeout de comparaison modifié, aucun test ignoré. L'échec P42 reste constaté ; un prochain run strict est indispensable pour qualifier les références actualisées.
