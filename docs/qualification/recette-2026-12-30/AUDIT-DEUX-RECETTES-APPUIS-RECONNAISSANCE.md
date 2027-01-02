# M26 — Appuis : reflow du header Reconnaissance

Référence : [3b97b11903d268158543d9c1e28bee90af9ca70e](https://github.com/TraditionLearningCommunity/makolo/commit/3b97b11903d268158543d9c1e28bee90af9ca70e) + correctif de thème [637af4a97382c5437692488b91a2e213d763189b](https://github.com/TraditionLearningCommunity/makolo/commit/637af4a97382c5437692488b91a2e213d763189b). Fichier Appuis initial `mobile/lib/features/me/appuis_dashboard.dart`, blob `3b200caab51d96f958f62b7c92db395047aaf61b`. [Registre 01](REGISTRE-ANOMALIES.md) : accessibilité transversale ; [registre 02](REGISTRE-ANOMALIES-02.md) : SP-APP-02, TR-R03. Ce débordement de géométrie a été identifié distinctement pendant les [tests de contraste M26](AUDIT-DEUX-RECETTES-CONTRASTE-ACTIONS.md). Ce n'est pas une nouvelle numérotation artificielle des anomalies du terrain.

## RED et cause

Sur le parent non modifié côté Appuis, les quatre tests de la vue réelle `AppuisDashboard` échouent tous à cause d'un Row du header Reconnaissance : icône et texte sans contrainte de largeur pour le libellé. Référence reproduite à 360 × 800, et au texte agrandi.

| Conditions de la fixture synthétique | Overflow horizontal RED |
|---|---:|
| Space, 360 × 800, thème sombre, texte ×1, solde 0 | 55 px |
| Space, 360 × 800, thème sombre, texte ×1, solde positif et action admise | 55 px |
| Profile, 360 × 800, thème clair, texte ×2 | 292 px |
| Space, 320 × 640, thème clair, texte ×2, solde positif sans capacité de dépense | 435 px |

Ces observations sont celles du moteur Flutter widget, non des mesures de l'appareil Samsung du concepteur.

## Correction

Le libellé contextualisé « Notre reconnaissance » ou « Ma reconnaissance » utilise la largeur restante du Row avec Expanded, et passe naturellement sur plusieurs lignes si nécessaire. Taille et style de texte, couleur, icône, ordre, fond de marque et valeur des données restent inchangés. Ni troncature ni réduction du texte pour rentrer artificiellement dans la carte. Ne pas modifier le calcul de visibilité du bouton de crédits, les règles de permission, actions, historique, ni les propriétaires Recognition/Loyalty/Partner.

## GREEN et limites

Le vrai header est rendu sans overflow visible, le paragraphe n'excède pas son nombre de lignes, sa géométrie reste dans le viewport. Les quatre scénarios ci-dessus passent 4/4, valeurs de crédit et crédits en attente conservées ; zéro crédit non ajouté comme valeur fictive ; commande Tout voir toujours accessible ; commande de crédits disponible seulement dans les cas admis par le comportement existant.

Pour le scénario Space autorisé à 360 × 800 : ouverture réelle de l'écran de crédits via son bouton, un rafraîchissement simulé, retour à Appuis et solde conservé. Aucune mutation simulée de récompense, crédit ou reconnaissance. Pour Profile ×2 et Space sans capacité ×2 : accessibilité de la commande existante ou absence maintenue, sans prétendre avoir recertifié la profondeur de dépenses à texte agrandi.

Qualification Flutter 3.47.3/Dart 3.13.3, dépendances et code généré existants : **60/60** sur huit suites (nouvelle `appuis_recognition_layout_test`, `appuis_dashboard_test`, `appuis_credits_use_screen_test`, `appuis_recognition_gift_test`, `appuis_silent_refresh_test`, `appuis_loyalty_create_test`, `appuis_partner_create_test`, `makolo_action_contrast_test`). Aucun ignoré ; analyse ciblée de deux fichiers Dart sans anomalie ; format 724 fichiers, zéro changement. Avertissement debug Drift conservé : le test existant de rafraîchissement lors du changement de Profile crée deux bases synthétiques en mémoire ; ce n'est pas une preuve d'un fichier de production partagé. Aucun test affaibli.

Le correctif qualifie exclusivement le header et les scénarios décrits. SP-APP-02 : correction de contraste issue du parent conservée ; autres actions directes colorées et les parcours Appuis complets ne sont pas certifiés. La validation tactile/visuelle Samsung, texte réel/lecteur d'écran et recettes métier restent distinctes. Aucun déploiement, aucune donnée réelle et aucune mise à jour de branche.
