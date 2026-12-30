# PP01–PP03 — raccordement Flutter des activités personnelles

Base vérifiée : `b735a2caab3e0935b17a50197abd2b4f9236f259` (API owner et A01 réconciliés). Candidat source exact : `b59fa069d1137de1a12b8fc1bc6f01003d34a438`, arbre `9652b24f0aafe17540c262206dfba4c3fe6d49ab`. Aucun changement backend, migration, dépendance, contrat, plateforme, branche principale ou données réelles.

## Relations et périmètre

Voir [qualification backend et Web](PP01-03-ACTIVITES-PERSONNELLES.md), [couverture personnelle](COUVERTURE-PROFIL-PERSONNEL.md), [registre](REGISTRE-ANOMALIES.md), [contrat Moi](../../ux/Makolo_UX_Moi_Identite_Capital_Personnel_Contrat_Consolide_2026-10-08.md). Owner réel : `activities/personal_api.py`, `activities/personal_projection.py`, `activities/services.py`, `activities/api_urls.py`.

| ID | Raccordement Flutter | Limites restantes |
|---|---|---|
| PP01 | Moi > Mes activités > Créer une activité. Titre, résumé, description, visibilité; seul le serveur crée le DRAFT personnel et décide de l'entitlement. Confirmation 201 et représentation cohérente exigées. Retour à la collection et reprise du brouillon confirmé. | Pas de création hors connexion, d'idempotence serveur de création ni de restauration après redémarrage d'un texte non soumis. Recette Samsung requise. |
| PP02 | GET collection owner, recherche par titre, filtre état, page 20 et chargement suivant. « Activité portée » / « Mandat sur l’activité » sont les relations retournées par le serveur. Les bénéficiaires et scopes spécialisés restent dans leur owner. La collection permet d'ouvrir la fiche ordinaire existante. | Pas de qualification bout-en-bout contre serveur démarré, ni toutes les autorités opérationnelles spécialisées. |
| PP03 | Action de modification uniquement si le serveur retourne edit_draft et lien canonique; GET draft à l'ouverture, PATCH strict des quatre champs. Refus 401/403/404 ou annulation de session ne permettent pas de poursuivre une modification. | Images, lieu, verticales, publication/dépublication, archivage et concurrence métier hors de cette tranche. |

## Sécurité et continuité

- L'API collection et GET draft annoncent `private, no-store`. Les projections personnelles de ce nouveau parcours ne sont pas persistées, ni copiées en cache transversal; données en mémoire uniquement, conservées face à une interruption de transport, retirées face à un refus ou contrat invalide. Une première absence de réseau ne représente pas une collection vide. La persistance des brouillons déjà créés reste sous autorité serveur.
- Les nouveaux écrans sont construits dans les routes protégées /me/activities et mis en clé par runtime; aucun basculement automatique vers Space. Écoute du changement d'acteur, retrait du contenu lorsque l'acteur personnel n'est plus applicable, abandon du résultat asynchrone si runtime/session/acteur obsolète. Contrôle du Profile avant et après transport et POST lié à la lignée de session. Le test de changement de Profile couvre la réponse retardée et le prochain envoi refusé; pas une recette exhaustive de changement d'acteur sur appareil.
- Pas de soumission de propriétaire, état, espace, permissions, publication ou données dérivées. L'entrée ne confère pas d'autorité implicite, et tout edit reste vérifié par le serveur. L'identifiant et le lien draft sont validés ensemble (chemin propriétaire exact). Un mandat de consultation ne devient pas un mandat d'édition.
- Pas d'outbox ni de nouvelle mutation après un accusé incertain; la personne doit vérifier la collection avant une nouvelle tentative. Le mécanisme de rafraîchissement d'authentification 401 du client préexistant est distinct d'un rejeu après résultat métier inconnu. Réponse 200 au POST initial non acceptée comme confirmation; une incohérence d'objet ne donne aucun succès.
- La première version avait ajouté l'entrée en tête du hub. Un test original de preview enregistré est devenu rouge (44 PASS, 1 FAIL au passage Me/owner/A01). L'entrée a été déplacée en fin de hub, préservant les destinations et repères existants. L'assertion originale est conservée; un test dédié vérifie la destination réellement actionnée.

## Qualification synthétique

Flutter 3.47.3 / Dart 3.13.3, aucun accès réel, transport Dio fictif. Premier candidat après restauration des repères `0a6d5459` :

```text
flutter test --no-pub --concurrency=1 --timeout=3m test/me_mature_test.dart test/personal_activity_owner_test.dart
```

**42/42 PASS**, 36 tests Moi (dont l'original saved preview et le nouveau point d'entrée), six tests owner transport/widgets. Les six vérifient filtre et corps exact, relation/mutation REST, résultat tardif de l'ancien Profile et interdiction d'emprunter le nouveau, création une fois et actualisation collection, ambiguïté sans bouton de rejeu, révision refusée et contenu retiré, lien non canonique et accusé non conforme rejetés. Aucun test original affaibli. Le passage précédent avant déplacement de l'entrée avait également donné 4/4 runtime replacement A01; l'avertissement de deux stockages mémoire indépendants en debug est celui du banc A01, non supprimé. Les autres résultats historiques de [PP01–03 backend](PP01-03-ACTIVITES-PERSONNELLES.md) sont indépendants; aucune nouvelle qualification PostgreSQL déclarée ici.

Format six fichiers vérifié sans modification, `git diff --check` PASS. L'analyse Flutter des six fichiers a trouvé quatre indications de style `curly_braces_in_flow_control_structures` (aucune erreur ni avertissement), corrigées sans changement fonctionnel. Rejeu des six tests owner sur `b59fa069` : **6/6 PASS** (16 s), les quatre autres fichiers, dont les 36 tests Moi déjà verts, sont identiques. Analyse finale des deux seuls fichiers corrigés : `dart analyze lib/features/me/personal_activities_screen.dart test/personal_activity_owner_test.dart`, **No issues found**. Aucun contrôle global CI ni recette physique déclaré. Pas de push, fusion ou déploiement.