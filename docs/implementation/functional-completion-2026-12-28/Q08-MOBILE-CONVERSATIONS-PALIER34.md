# P34 – Mobile, première acquisition C1 et preuves de portée

CI Mobile 52529330962 job 162518570729, commit c72249b (annulation en cours de tests). Registre exact de 25 noms/échecs dans CI-FAILURES.txt ; absence d'exécution des cas après interruption ne signifie pas succès. Aucune intelligence, backend, baseline P33, main, déploiement ni publication modifiés.

## Causes établies et delta

- **C1 liste** : état absent après acquisition échouée était converti en liste vide par le branchement available || (_attemptedRefresh && !_refreshing), contredisant ProjectionSurfaceAdapter et le test. Désormais, rendu de liste seulement si une projection existe et n'est pas refusée par l'owner. Aucune donnée = vrai état d'erreur réessayable après échec. Un vide confirmé par 200 reste un vide ; les données acquises restent consultables sans bannière réseau si source indisponible. Aucun affaiblissement du refus ou des droits. Test renforcé : requête owner 500, absence de faux vide, erreur et bouton réel, retry 200, vide confirmé et exactement deux requêtes. Base Drift ouverte en setUp hors fake clock ; attente de résultat bornée par frames ; nettoyage explicite en finally.
- **C1/Point** : la stack CI du long reply montre Drift StreamQueryStore.markAsClosed → StreamBuilder.didUpdateWidget → timers pendants. L'appel à watchList/watchDetail/watchSource/watchOutgoing dans build recrée effectivement des streams. Les streams pour liste, détail, sources, invitations et outgoing sont désormais créés au changement du contexte concerné, non à chaque rebuild. Clé du StreamBuilder fondée sur la nouvelle instance, évitant de réutiliser l'ancienne donnée d'un autre scope. Pas de nouvel état métier ni action sans propriétaire.
- **Migration SQLite** : ancien test fabriquait une DB v1 avec la seule table outbox, donc le vrai index de projection existante échouait sur table absente. Fixture comprend désormais table et ligne de projection v1, tout en conservant la vérification de l'outbox v1 et les nouvelles vérifications des deux index du vrai beforeOpen. Aucune modification de la migration runtime, aucun skip, aucun catch. Contrôle indépendant Python sqlite3 du DDL, ajout de colonne, deux index et conservation des deux lignes exécuté et PASS. Ce n'est pas une exécution Drift.
- **Discovery reserve + rotation** : fixtures anciennes sans surface discover_me et acteur profile-a ; le code refuse justement ces observations non qualifiées. Ajout des seules métadonnées du contrat courant (viewer.type, surface, actor) ; assertions de rotation, 50 faits et cursor, non-rebinding, Profile et révocation conservées. Aucun changement des garde-fous.
- **Discovery N2 offline + recherche transverse** : deux attentes d'une phrase/bannière supprimée par le nouveau contrat d'expérience local-first silencieuse. Cadre offline sans owner action et save désactivé restent testés ; recherche conserve résultat Alice et ajoute un faux résultat Bob secret également correspondant pour vérifier son absence. Seule l'exigence de message répétitif devient absence de message.

## Classement des 25 échecs exacts

| N° registre CI | Nature et état |
|---|---|
| 1, 2 | Assertions de prose ancienne incompatibles avec contrat local-first silencieux; corrigées sans diminuer les preuves d'autorité. |
| 3, 14 | Fixtures owner Discovery incomplètes; correction de fixture, runtime inchangé. |
| 5 | Fixture de migration v1 incomplète; preuve DDL indépendante effectuée. |
| 25 | Défaut déterministe de faux vide et fragilité de synchronisation widget; correction runtime + test renforcé. L'observation CI initiale reste loading, la branche faux vide après fin d'acquisition ne prouve pas à elle seule la résolution de l'intermittence. |
| 7, 10, 13 | Point : stack confirmée StreamBuilder recréé/Drift timer puis timeouts à 10 min. Stable streams pour écran de conversation corrigés. Les tests eux-mêmes restent à qualifier. |
| 8, 9, 11, 12, 15 | Journey : timers Drift à dispose, timeout, cascades binding !inTest. Ne pas déclarer 5 défauts métier indépendants, ne pas supprimer les assertions. Démonter widget et drainer timers, préparer DB hors fake clock à reproduire avant correction. Aucun changement Journey dans P34. |
| 24 | Détails conversation : timers Drift à fin de test ; écran de détail secondaire et test ne sont pas modifiés, cause à reproduire séparément. |
| 4 | Document detail pumpAndSettle timeout: attente réelle ou animation persistante à discriminer. |
| 6 | C7 Space connections test demande Tavily/intelligence/connections et une présentation fournisseur en mode offline. Test et intégration conservés; intelligence explicitement hors phase. Pas une raison de réintroduire la dépendance fournisseur. |
| 16 | Notification preferences texte Notifications introuvable; vérifier nouvelle interface et contrôle readonly, non qualifié ici. |
| 17, 18, 19, 20, 21, 22 | Nous : hit test menu offscreen (attend Settings, conserve Trust), largeur 295 vs <260 ancienne preuve, libellé Contexte limité absent, Map<String,dynamic> vs Map<String,String> fixture, No element et grid absent après geste. Investigation UX/fixture à poursuivre, pas de tolérance arbitraire. |
| 23 | Settings privacy handoff : Bad state No element. Vérification contrat owner et fixture requise. |

## Exécution locale et limites

Git clone Flutter exact tag 3.47.3, e8113bf45620cbeb8aff64947ee4c93e16adb4cf ; Dart 3.13.3 téléchargé et installé. Archive complète 1.576 GB non téléchargée. Première extraction /tmp échouée (tmpfs saturée), récupération en workspace. Dépendances Flutter tool téléchargées, mais poursuite du processus bootstrap refusée par auto-review pour risque de consultation metadata cloud. Aucun contournement; ne pas relancer cette méthode. Échec infrastructure, pas preuve applicative. Les sept sources modifiées ont passé dart format --output=none --set-exit-if-changed (7 fichiers, zéro changement, code retour 0), avec warning Flutter lints indisponible avant résolution des packages du projet. Analyse statique complète, génération, compilation et tests Flutter non exécutés ; pas de PASS Flutter revendiqué. Contrôle DDL SQLite indépendant décrit ci-dessus.

Le prochain environnement disposant du SDK configuré doit lancer, sans relance aveugle, les tests conversation_mature_repository sélection C1, conversation_point_ux, migration, discovery_presented_window, discovery_unseen_repository, discovery_stage08_action_boundary et transverse_retrieval_screen, avec concurrency=1 et cadence de timeout bornée. Puis traiter les groupes restants sur les preuves de reproduction. Delta sept fichiers exacts dans freeze/ et manifest.sha256 vérifié. Aucun changement checkout commun.


Référence de départ du candidat P34 : 090a32bc78a6f2312742a85a8e3a9e3806117337 (P33). Registre dans [preuves/palier-34/CI-FAILURES.txt](preuves/palier-34/CI-FAILURES.txt), [manifest SHA256](preuves/palier-34/manifest.sha256).