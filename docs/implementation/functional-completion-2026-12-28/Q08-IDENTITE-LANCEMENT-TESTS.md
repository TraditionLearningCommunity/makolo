# Q08 — Identité et lancement : requalification ciblée Flutter

Base locale 29f18bd918bafe2636c290446d151527fdcb4f0c (tree 88c14b9, palier03 publié 9b77914). PR #522. Périmètre strict : les trois échecs Avatar/Launch du rapport de la suite Flutter ; pas de refonte UI ni de modification runtime.

| Échec historique | Cause constatée | Travail effectué |
|---|---|---|
| Avatar expose les actions globales, sans Compte et paramètres | Le test demandait « Agir comme ». Le runtime emploie « Agir en tant que », déjà documenté par la recette du 12 novembre (space-actor-picker-local-first-recette-2026-11-12.md). | Alignement sur le libellé actuel, maintien des actions et vérification que la tuile reste non cliquable lorsque le fixture ne possède aucun contrôleur ni inventaire d'acteurs. Aucun faux contexte. |
| Route login prioritaire lors du lancement natif | Le titre attendu « Connectez-vous à Makolo » est obsolète : makolo-auth-editorial.md, décision 11 décembre 2026, établit « Connexion ». | Contrôler le vrai path /login, le widget LoginScreen et les deux champs identifiant/mot de passe ; ajouter le ProviderScope requis dans le fixture. Toujours vérifier l'absence du home guest et d'une animation rejouée. |
| Launch authentifié local-first lors d'une panne | Le fixture de LaunchGate omettait le SyncLifecycle du MakoloApp de production et le compteur de requêtes générique enregistrait en réalité la présence Conversations, pas l'acquisition Now. « Now indisponible. » ne correspond plus au rendu courant. | Faire tourner SyncLifecycle, SyncEngine et Drift réels dans le widget test, simuler les frontières natives (connectivité, chemins temporairement indisponibles et stockage sécurisé synthétique), contrôler exactement GET /api/v1/me/now/. Deux lancements distincts : sans cache et avec snapshot. |

Le contrôle renforcé de Now exige que l'écran apparaisse avant la résolution du réseau, que l'acquisition Now soit réellement en attente, et distingue chargement sans observation locale d'une observation vide. En réponse à un 503, sans cache, l'erreur « Impossible d’afficher votre situation actuelle. » et sa reprise « Réessayer » sont vérifiées ; aucun faux vide. Avec snapshot connu, le contexte et le contenu restent affichés et aucune erreur globale répétée n'est présentée. Aucun changement de permission, de serveur ou de contrat d'acquisition ; aucun fournisseur d'intelligence utilisé.

Les deux lancements de ce contrôle s'effectuent dans un même test/zone fake-async (bases en mémoire distinctes) : la future sérialisation statique du coffre sécurisé peut rester liée à la zone précédente si le scénario est scindé artificiellement en deux tests dans le même isolate. Le premier scénario sans cache réussissait isolément tandis que le second n'atteignait pas le GET Now ; après réunion des deux sous-scénarios, les deux conditions de lancement réussissent. Il ne s'agit pas d'une preuve de défaut sur appareil. Les abonnements live sont démontés avant fermeture de Drift. Aucun changement du code Access.

## Validation exécutée

- Flutter 3.47.3 / Dart 3.13.3, dépendances réutilisées hors ligne (deux fichiers générés réutilisés depuis la base identique, aucun changement publié de ces artefacts).
- Exécution initiale : échec Avatar reproduit directement ; répétition complète interrompue après ce contrôle (la suite intégrée antérieure contient les trois échecs). Première version de la fixture renforcée : défaut de setup hôte détecté, puis mock des seules frontières natives ; test sans cache réussi, séparation des zones problématique documentée ci-dessus.
- Recette ciblée : Avatar 1/1 (targeted2.log) ; route login et test authentifié comprenant les **deux lancements** 2/2 (launch-final.log), soit trois tests ciblés et quatre scénarios effectifs. La suite complète Flutter n'a pas été répétée dans ce lot.
- Ce sont des tests Flutter widget et non une recette Android physique, graphique ou d'intégration réelle sur serveur.

Commandes locales (environnement Flutter configuré) :

    flutter test --no-pub --concurrency=1 --reporter expanded --plain-name 'Avatar exposes global app actions' test/avatar_sheet_test.dart
    flutter test --no-pub --concurrency=1 --reporter expanded --name 'priority login route survives|authenticated launch remains local-first' test/launch_gate_test.dart

Aucune mise en production, aucune donnée réelle, aucune fusion.

## Complément compte et composants Auth

Les quatre échecs des batches 0 et 1 ont été réexaminés à partir du même socle ; aucun changement runtime.

- Compte : l'ancien test exigeait une adresse mémorisée à côté de l'identifiant. Le contrat AccountScreen et le service EmailVerificationScreen distinguent l'identifiant local de l'adresse de récupération effectivement lue. Sans API, l'identifiant reste disponible mais aucune action de récupération ou de préparation de fusion n'est promise. Nouveau test de continuité : ancien e-mail mémorisé différent de l'e-mail courant du serveur, aucune divulgation de l'ancien ; ouvrir Adresse e-mail appelle exactement GET /api/v1/accounts/auth/email/ et montre l'adresse courante avec l'état de vérification propriétaire. Le transport est simulé, sans véritable envoi d'e-mail.
- Auth : les tests light/dark et action primaire attendaient les couleurs du modèle tout violet (champ ivoire, texte blanc sur écran violet, bouton blanc). La décision éditoriale du 11 décembre demande l'identité claire locale, avec fond ivoire, contrôles clairs, texte encre, header violet signature/profond et mark blanc ; le runtime matérialise cette décision. Les tests maintiennent et renforcent les contrôles : couleur de surface et label, dégradé exact indigo/deep dans l'en-tête, identité claire conservée sous thème sombre, mark blanc, position label, aide/autofill/semantics, saisie, action occupée bloquée, progression annoncée, action réactivée, contraste du bouton actif violet/blanc, couleurs d'état désactivé.
- Cinq tests ciblés **5/5 réussis** (account-auth-targeted.log), dont un nouveau parcours owner de compte. Aucune affirmation de recette Android/graphique réelle ni de délivrance SMTP.

Commande :

    flutter test --no-pub --concurrency=1 --reporter expanded --name 'account exposes supported access|account recovery address|editorial Auth labels|busy primary action' test/account_screen_test.dart test/auth_components_test.dart
