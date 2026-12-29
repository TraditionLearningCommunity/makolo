# 12 — Synthèse, décisions ouvertes et feuille de route

> Statut : dossier de revue humaine, **aucune implémentation autorisée par ce document**. Base de lecture c150120d4f91f98c2f1fde636338512ef2d52aa5, PR #522. La validation de l'étude n'est pas une certification de la version fonctionnelle. Voir [document maître](README.md), puis [matrice](10-MATRICE-DECISIONS.md).

## 1. Ce que l'étude établit

- Au niveau des contrats, 135 capacités utilisateur, huit archétypes, portes personnelles/collectives, actions owner et continuités sont cartographiés. Des capacités seulement prévues ou dont preuve non établie demeurent incluses. Les éléments Q07 et IA reportés ne sont pas implicitement livrés.
- Au niveau du produit, la grammaire Now/En cours/Découvrir/Moi et Space/Nous/Métier demeure la boussole. La difficulté utilisateur rapportée dans Now constitue une question de disponibilité, de vérité et de continuité, non la justification d'un dashboard d'accueil.
- Au niveau de Flutter : l'architecture locale est déjà riche et les propriétaires métier demeurent indépendants. Réduire les répétitions dans les cues et compositions existantes est plus intéressant que créer un nouveau moteur. Les 34 OID vérifiés par le lot07/09 et neuf features modifiées relues au HEAD étayent ce choix ; le comparatif global plafonné ne démontre pas l'identité du checkout.
- Les 10 familles F08 montrent coexistence d'acquis, risques et réserves. La présence d'un code ne suffit pas à certifier un parcours. Le cas de calme invalidé et de vide inconnu est le diagnostic le plus utile à tester précisément; la fermeture realtime après changement de contexte est un risque ciblé à qualifier, non une fuite reproduite. Une différence de widget ou d'intitulé n'est pas automatiquement une duplication.
- Au niveau technologique, recommander l'usage natif de Flutter et Riverpod/go_router/Drift ; composants typés, design tokens, écrans déclaratifs réactifs, adaptations via contexte minimal, restauration et progressive disclosure. Les politiques locales finies, non compensatoires, peuvent être utiles pour des motifs effectivement récurrents. Rejeter par défaut SDUI complète/DSL interprétée/serveur de layout et moteur universel de règles. Schémas de formulaire bornés, flags versionnés, statecharts ou CRDT sont conditionnels à un besoin démontré ; aucune nouvelle dépendance. Personnalisation statistique, IA générative/agentic/on-device et low-code produit ne sont pas nécessaires ici.
- La phase fonctionnelle doit fonctionner sans IA. Les améliorations de cette étude sont réalisables **pour la plupart côté client** à partir des données existantes ; là où la preuve owner de couverture/fraîcheur ou une nouvelle opération fait réellement défaut, c'est une dépendance hors périmètre, à signaler sans y suppléer localement.

## 2. Choix et invariants non négociables

| Sujet | Recommandation | Ce qu'il ne faut pas faire |
|---|---|---|
| Now | Garde explicite calme/vide/inconnu/partiel et disponibilité; traiter réessai comme une action ponctuelle | Nouvel accueil par heure/personne, feed Découvrir, « tout va bien » sans donnée |
| Local-first | Dégradation progressive, erreur attachée à conséquence, maintien des contenus légitimes | Bannières réseau permanentes, retry sur rebuild, cacher un refus |
| Navigation | Repères identiques, ancre d'élément, restauration scoped, focus stable | Déplacer bouton fondamental selon un score ou compter chaque interaction |
| Identité | Scope et origine vérifiés avant toute lecture/commande, révoquer accès invalide | Cache ou préférence = permission; effacer les archives utilisateur |
| Métier collectif | Primitives communes, compositions typées spécialisées et actions exactes | Un seul CRUD générique pour huit archétypes ou huit applications |
| Mark | Même symbole et geste, intention et continuation owner, contenu persistant | Chatbot fictif, « Mes réceptions », provider LLM obligatoire |
| Présentation | Réutiliser adaptateur de projection + état de surface avant abstraction | Copie de règles métier, nouvelle DB de comportement, télécommande de layout |
| Aide | Explication courte et contextuelle, volontaire, gestes habituels | Profiling novice/expert, gamification, onboarding forcé de retour |
| Tests | Rejouer chemins owner, native et scénarios croisés sur app/dev isolés | Tester uniquement DTO, case unitaire ou capture décorative |

## 3. Risques, coûts et gates

Les 18 fiches de la [matrice D01–D18](10-MATRICE-DECISIONS.md) documentent les coûts, risques/replis, alternatives et catégories de décision. Risques critiques : fuite Profile/Space, faux paiement/accès/Readiness, faux calme, perte de draft ou de patrimoine lors d'une reprise, duplication de commande. Un seul cas réel suffit à bloquer une qualification de l'amélioration. Risques moyens : sauts de scroll, contrôles qui changent place, coût rendering, état ambigu, abstraction difficile à tester. Risques de sophistication : interprétation arbitraire de schémas, surarchitecture, dépendance fournisseur, profiling ou instabilité. Les coûts indicatifs expriment un ordre de grandeur par pilote, pas un devis ni une estimation d'un backlog complet. Aucune dépense, achat de fournisseur, télémétrie ni donnée personnelle supplémentaire.

## 4. Séquence de réalisation éventuelle, après GO

| Phase | Entrée / travaux | Lots de décision | Prérequis et critère de sortie |
|---|---|---|---|
| A — Revue et référence | Revoir cette étude, actualiser SHA de clôture fonctionnelle et reprendre test/CI; préciser le cas Now rapporté sans bloquer les autres cas. Choisir environnement isolé/Android. | D01–D07/D18 | GO explicite pour tout changement; critères owner confirmés; base de comparaison et source d'exécution définies |
| B — Now pilote | Qualifier N04-T01 à 13 et V02–V06 ; corriger uniquement gardes/rendu démontrés, pas de serveur composition. Étudier cas calme avec WAIT/MONITOR réel et compatibilité legacy sans inventer TTL. | D01–D03/D13 | Tous états pertinents distinguables, aucune fuite, aucun faux calme, aucune multiplication d'écrans; tester navigation et Mark/En cours/Découvrir non dupliqués |
| C — Continuité | Qualifier le retour/navigation, scroll, draft, changements d'acteur et fermeture realtime. Corriger défauts mesurés à la frontière existante. | D04–D06 | V05–V09/V16/V21/V33 et preuves effectives Android pour les mécanismes natifs; aucune perte/commande en double, owner-safe même si résultat async tardif |
| D — Cues et composables transversaux | Compare usages de state view/cues ; réutiliser primitives, réduire seulement répétitions identifiées ; erreurs/action, partial data, local-first, accessibilité. | D03/D07/D10/D11/D13 | Pareil ou meilleur sur critères de tâche et code/test, pas de perte de gestes métier; cas négatifs, 8 archétypes, rendu 320/grand, TalkBack |
| E — Extension prudente | Découvrir, Mark, formulaires, Journey, ressources, Conversations, notifications, Mes accès, Jour J/Live et surfaces collectives : appliquer les motifs validés uniquement où utiles, pas redessiner marque | D07–D12/D14/D15 | Revue par propriétaire et parcours V10–V32 ; preuves et limites consignées, réutilisation avant création |
| F — Recette finale | Rejouer les contrôles PR existants et les améliorations, Android, comparaisons baseline/candidat, validation sécurité et qualification de non-régression | Toutes décisions retenues | Rapport exact SHA, aucun test affaibli, pas de certification si appareil, PG, CI ou externe restant non exécutés ; aucun déploiement automatique par ce mandat |

Pistes D14–D17 conditionnelles ou reportées ne sont pas un lot obligatoire à implémenter. En particulier ni SDUI globale ni IA générative. Si le pilote Now n'apporte pas de gain démontré à la lisibilité, au contrôle ou à la continuité, ne pas généraliser son architecture; revenir à la composition directe. Les tâches techniques ordinaires de finalisation fonctionnelle peuvent continuer sous leur mandat distinct, sans prendre ce dossier pour une approbation de refonte.

## 5. Questions ouvertes à soumettre à la direction produit

1. **GO de réalisation** : valider le dossier et choisir un pilote borné Now avec les critères objectifs; aucune décision de design générale à prendre avant essai. Je recommande B après référence A.
2. **Définition du calme sous connaissance incomplète** : contrat Now existant autorise « Tout est en ordre » lorsqu'établi. La garde exacte et les payloads legacy/WAIT/MONITOR doivent être éprouvés ; privilégier le mécanisme de données existant, ne solliciter direction que si les propriétaires ne fournissent pas réellement de distinction exigée. Une éventuelle modification owner est hors périmètre Flutter et nécessite son propre mandat.
3. **Restauration durable** : choix de granularité de session et de durée de conservation à établir à partir de tests de reprise; pas d'historique de navigation serveur. Si une conservation de données privées supplémentaire est réellement nécessaire, soumettre la politique de confidentialité.
4. **Recette appareil** : accès à un Android neuf et un legacy dont l'origine est attestée, base de recette sans données sensibles et droits synthétiques. Les conditions coûteuses ou réelles (paiement, FCM, appareil, prestataires) exigent autorisation appropriée; pas d'installation risquée sur patrimoine historique.
5. **Q07 et chaîne de production** : arbitrages métier de fusion et audit de sécurité restent traités dans programme fonctionnel dédié, non résolus par présentation. Pas de solution Flutter parallèle ni neutralisation de tests.
6. **Technologies futures** : seulement si le pilote prouve une limitation substantielle de composants/contrats existants : formulaire metadata, flags versionnés ou autre rendu borné. Aucune validation actuelle pour serveur de composition, analytics de comportement ou IA.

## 6. État de preuve et limites

Le dossier cite les contrats, rapports historiques, source exactes et CI disponibles. Toute observation d'un chemin statique est étiquetée comme telle, sans transformer un état possible en incident reproduit. Les 87 textes récupérés, les 135 unités de besoin et les 34 scénarios sont des unités documentaires, **pas** des mesures de couverture, des utilisateurs ni des tests exécutés. L'arbre historique de centaines de fichiers et le plafond du comparatif API expliquent l'échantillonnage code ; les maquettes externes/images originales non accessibles et tous cas de production restent non vérifiés. Voir [index](01-SOURCES-ET-CONTRATS.md) pour limitations exactes. Les preuves CI au SHA d'étude sont bornées : Web E2E 178 PASS, MT1–8 27 tests PASS, APK DEV compile avec 67 tests pré-build, Django 4 498 tests dont 4 409 PASS/86 skips/2 failures+1 error exclusivement IA, PG cinq voies réussies avec Services interrompue et T33 restante, audit sécurité rouge. Mobile global actif lors du relevé, appareil réel non qualifié. Ces tests sont antérieurs/indépendants de la présente étude, aucune CI nouvelle n'a été lancée pour une proposition. Pas de certification de production.

**Verdict de l'étude documentaire :** les 12 lots ont des livrables pour revue, avec limites de l'exhaustivité et de preuve explicites. Le bon prochain geste est une revue humaine de D01–D03 et D13, puis un GO borné pour qualifier le pilote Now. Ne pas déclencher une refonte généralisée ni une implémentation avant ce GO.
