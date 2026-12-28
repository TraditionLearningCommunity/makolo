# Q05 / R04 — Premier partenaire, continuité de création native

Base `f28a5e70582848795b96ca80d8daa4556995f5ac` de la PR #522. Pas de reprise du travail Commerce, C6 Resources ni des autres corrections Q05.

## Écart et correction

Le registre MOB/R04 et le premier lot Q05 avaient établi la lecture native des relations Partners, leurs codes, campagnes, commissions et versements selon autorité. Or dans un Espace sans partenaire actif, Appuis masquait toute la famille et aucun geste mobile d'ajout n'était proposé. Le Web owner disposait déjà de son formulaire. Références : `docs/architecture/partners-affiliation.md` (propriétaire, séparation Marketing/Finance, relations propres du partenaire), `z15-orphan-capabilities-reconciliation.md` et `w7-orphan-capabilities-web-closure.md`, ainsi que le contrat Nous.

Le nouveau chemin **Nous → Nos appuis → Nos partenariats → Ajouter un partenaire** réutilise exactement l'API Partners existante `POST /api/v1/partners/partners/?organization=<id>&scope=space`. Il ne crée aucun propriétaire, modèle, route, migration, comportement de campagne, paiement, consentement ou permission.

- Le bouton apparaît uniquement dans un Espace courant avec la capability Workspace propriétaire `manage_partners` fraîche, après acquisition de la vraie collection Partners. Un financement/mandat Finance donnant uniquement lecture ne suffit pas. Le client accepte seulement le lien local attendu de la collection de ce même Espace et de scope collectif explicite.
- Formulaire contextuel (nom obligatoire, type réel, e-mail et téléphone de contact facultatifs). Aucun rattachement automatique d'un compte, aucune invitation ni communication externe.
- Nouvelle vérification Workspace immédiatement avant l'envoi, identité et contexte actifs inchangés. Le formulaire ouvert ne constitue pas une permission. Le backend revalide son Mandat collectif direct et le propriétaire lors de l'écriture, comme dans le lot Q05 précédent.
- Seule une réponse 201 avec identifiant, Espace, nom et état owner cohérents produit la confirmation et affiche le partenaire réellement enregistré, accessible dans la profondeur existante. La collection est ensuite actualisée par l'owner. Le client ne déduit ni succès ni paiement local.
- En cas de réponse incertaine, aucun deuxième POST automatique, aucune confirmation ; le bouton est retiré et une nouvelle lecture de la collection est nécessaire avant toute tentative.
- L'Espace vide avec autorité de gestion voit la capacité utile au lieu d'une impasse. Le parcours personnel, Finance lecture seule, les états Appuis et les autres owners restent distincts.

## Vérifications exécutées

Django, base SQLite de recette isolée déjà migrée, transport sandbox existant :

`partners.test_api_management organizations.test_w7_orphan_reachability` : **14/14**, dont le nouveau scénario Web Hub Space → formulaire propriétaire → partenaire persisté avec provenance Marketing, sans rattachement d'un utilisateur ; Finance voit le hub mais pas le bouton et reçoit un refus Web/API si tentative directe. Les tests API des permissions directes, Platform, propriété, commissions et payout sandbox restent inchangés.

Flutter SDK et dépendances offline, fichiers générés inchangés copiés du checkout de qualification. `--concurrency=1` :

- `appuis_partner_create_test.dart` : **5/5**. Inventaire Space acquis via le vrai SyncEngine sur transport mock, création confirmée sur Espace vide, contrôle du payload et de l'URL exacts, actualisation et affichage ; refus de l'action Finance, lien vers un autre Espace, capacité retirée pendant le formulaire (aucun POST), échec 503 (un seul POST, aucune confirmation ni réémission).
- `appuis_silent_refresh_test.dart appuis_dashboard_test.dart appuis_credits_use_screen_test.dart` : **30/30**. Régression Appuis personnelle/collective et crédits, pas de nouveau comportement de paiement.
- Total Flutter ciblé **35/35**. Le premier runner du nouveau test avait dépassé le timeout pendant l'acquisition de l'inventaire (opération Drift réelle dans la zone fake async du harness). Correction : acquisition initiale sous `tester.runAsync`; les assertions métier et d'autorité n'ont pas été relâchées. Les journaux d'exécution conservent les deux états.
- Formatage Dart et `git diff --check` réussis.

## Portée

Cette correction ferme un geste natif de création jusqu'à la collection propriétaire, pas l'ensemble des opérations Partners. Les interfaces Web owner existantes ont été testées sans réécriture ; leur espace historique n'est pas un nouveau contrat de permissions collectives. Gestion des campagnes, rattachement d'un compte, édition, versements et autres profondeurs restent à examiner selon les parcours réellement demandés. Tests Flutter widget avec transport simulé, pas une certification sur Android ni sur PostgreSQL ou fournisseur réel. Aucun paiement, donnée réelle, IA ou déploiement.

## Contrôle complémentaire du changement de Profile

La génération de l'acteur seule ne couvre pas le changement du TokenStore avant reconstruction. Le geste retient le Profile de la session du runtime, vérifie le Profile actif à la confirmation, utilise le transport commun `postForProfile` (contrôle à la frontière d'envoi) et ne restitue la réponse qu'au Profile d'origine. Une annulation liée au changement de compte retire l'action de création sans répétition. Les refus et réponses ambiguës conservent le contrat de non-réémission.

Deux tests supplémentaires couvrent la bascule du TokenStore pendant l'autorisation fraîche et pendant le dialogue, sans changement d'acteur ni reconstruction du runtime : aucun POST dans les deux cas. Le scénario positif vérifie aussi l'en-tête de session original. Les sept tests ciblés réussissent et l'analyse Flutter des deux fichiers ne signale aucune anomalie. Le transport est intégré par le lot transversal, sans duplication.
