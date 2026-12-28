# Q05 — Espaces, archétypes et capacités économiques

Base applicative `2683041703637dc749edd0ce3e0a8f563e3ad02f` (recette documentaire ad19cfb). Périmètre R03–R08/R12, sans IA, aucun déploiement ni données réelles. Sources : référentiels Z15, W7, Piloter 08-10, Métier 31-10, contrats Partners, Service Analytics et rapports de recette.

## Réalisations

- R05/Piloter : la projection précédente ne connaissait que les événements et pouvait qualifier un Espace ayant des prestations et des démarches de « données insuffisantes ». Les agrégats Activity/Journey/Occurrence de l'owner Analytics sont maintenant présents en complément distinct de la fenêtre Event (40 derniers événements). Compte des prestations et de leurs démarches réalisées issu des faits propriétaires. Pas de score, de tendance fictive ni d'addition d'unités hétérogènes. Web et Flutter consomment les faits séparément.
- R05 : la console Analyses mène aux analyses de prestations déjà existantes de cet Espace (liste bornée à 40). Le détail réutilise le service analytics propriétaire et conserve un retour vers la console. Web/API reconnaissent explicitement la portée Espace, contrôlent le mandat direct et filtrent les montants à la source. La supervision historique non contextualisée reste distincte.
- R05 : dans la fenêtre Event du portfolio contextualisé, une autorité Platform combinée à un mandat Marketing ne suffit plus à obtenir les montants en tant qu'Espace. Le mandat Finance direct donne toujours la lecture. Le lien d'analyse avancée Growth vérifie sa capability `view`, pas la simple présence du module.
- R04/Appuis : `scope=space&organization=<uuid-ou-slug>` distingue explicitement le contexte collectif des lectures personnelles/historiques Partners. Les GET et POST de collections réutilisent les propriétaires existants et vérifient les permissions directes appropriées, y compris la concordance de l'Espace écrit. La finance reste séparée du marketing. Les links Workspace et le client Flutter demandent ce contexte. Les routes historiques sans `scope` ne sont pas supprimées.
- R03/R04/MOB-15 : lorsqu'un changement d'acteur ou de runtime interrompait une actualisation Appuis en vol, le verrou `_busy` pouvait rester activé et empêcher les futures lectures. Le verrou et la génération sont maintenant réinitialisés ensemble ; une réponse tardive est écartée. La clé locale Partners Space ne réutilise pas une ancienne projection mixte. Les autres familles et leurs droits restent indépendants.
- R03/R07/R08 et Q08 : `prepare_e2e` exécutait un flush puis ne rejouait que les migrations d'autorité 0002–0010, ignorant notamment Recognition, Projet, Conversations. La base de recette avait zéro permission Recognition malgré 0018 marquée appliquée. La commande isolée rejoue maintenant toutes les graines d'autorité jusqu'à la fusion 0019 ; l'extension Services ne rejoue plus le reset partiel des rôles 0012. Aucun changement de permission de production et aucune migration nouvelle. Vérification : commande E2E effectivement exécutée sur une copie de recette et 8 permissions Recognition, avec les 12 associations système attendues, retrouvées.
- R12 : En cours avait perdu son lien secondaire vers le formulaire Funding owner de W7. Raccordement rétabli, sans nouveau formulaire.
- Pas de changement de modèle, migration, politique de permission, orchestration d'IA, paiement réel ou fuseau de données. Les contrats owner existants ne sont pas dupliqués.

## Critères et portée

| Famille | Traitement |
|---|---|
| R03 | Appuis Recognition/Loyalty réemploi natif; correction du changement de contexte. Confirmation Mark traitée Q02/Q03. Aucune économie concurrente. |
| R04 | Collections Partners contextualisées, droits directs et finance vérifiés ; gestion historique Web owner conservée. Création de campagne native spécifique non ajoutée. |
| R05 | Correction Analytics/Piloter et raccordement Service ; CRM/Automation/Promotions reprennent les owners déjà livrés, pas de scoring avancé. |
| R06 | Platform distinct et supervision historique préservée; pas d'écran mobile artificiel. |
| R07 | Documents, versions, accès, partage et réemploi propriétaires conservés. |
| R08 | Les huit grammaires et leurs profondeurs MT existantes sont réutilisées, testées via leurs suites propriétaires ; aucun écran métier concurrent. |
| R12 | Funding, Subscriptions et paiement sandbox existants réutilisés. Création Funding personnelle raccordée à En cours. Aucun flux PSP réel déclenché. |

## Vérifications

Première reproduction ciblée sur copie privée d'une SQLite de recette synthétique (272 migrations déjà appliquées), transaction TestCase, sans clef de fournisseur : **9/9** réussites (8,575 s hors préparation du DB) : Partner management 5 dont commission/payout sandbox et garde Espace ; tests ajoutés Piloter prestations, portfolio financier, handoff Web et service détail Web/API. Aucune donnée réelle. Le contrôle complet des suites propriétaire et des modifications intégrées demeure à compléter avec les résultats Q08 ; les tests Mobile nouvellement ajoutés doivent être exécutés avec Flutter, pas seulement parsés.

Dart 3.13.3 exact : format de cinq fichiers modifiés vérifié, sans changements supplémentaires. Le SDK Flutter et ses dépendances ne sont pas résolus dans ce lot. La compilation, la recette Android, les permissions en appareil, la recette PostgreSQL et la qualification non-synthétique externe ne sont pas attestées.

**Suite large propriétaire :** 162 méthodes MT2–MT7, W7, Recognition, Loyalty, Partners, CRM, Automation, Funding, Space Documents, Subscriptions exécutées sur la copie E2E. 157 réussites, 5 échecs : deux assertions de tables globalement vides contredites par les données synthétiques préexistantes ; deux accès Recognition faux négatifs causés par les graines manquantes après flush ; un lien Funding absent d'En cours. Nouvelle copie réellement réinitialisée avec le correctif de fixture et extension Services : 13/13 méthodes W7 et Partners (dont les deux nouveaux contrôles scope direct de lecture/écriture) réussies en 5,525 s ; les deux méthodes Transport et SpaceDocument initialement contaminées réussissent 2/2 en 1,371 s. Aucun test supprimé ; les cinq échecs initiaux restent documentés et ont été rejoués avec succès. Un premier runner SQLite neuf a migré la base mais n'a exécuté aucun test à cause d'un import Python en mémoire durant une modification concurrente du module. Ce n'est pas une réussite de tests.


Le lot n'atteste pas la fermeture de toutes les commandes et surfaces natives R03–R08/R12. Restent notamment l'exercice intégral des opérations métier sur appareil, les parcours spécialisés partenaires/campagnes si exigés sur mobile, et les validations externes autorisées. Les signatures et les gates de sortie des owners restent la référence, non une métrique de couverture inventée.
