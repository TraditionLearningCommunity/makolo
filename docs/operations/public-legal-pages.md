# Pages publiques — confidentialité, conditions, suppression

Les URL stables /privacy/, /terms/ et /account/deletion/ sont publiques, dans le shell Makolo et reliées à l’accueil, aux écrans d’authentification et au compte Web. La dernière mène à la mutation existante /account/delete/ ; elle ne crée aucun deuxième service de suppression.

Sources métier : blueprint, accounts-rbac, Z11, accounts/services.py, configuration allauth, contrats mobile local-first. Les textes décrivent le réseau d’action et ses responsabilités sans déclarer les capacités futures comme livrées.

## Avant publication officielle

- Faire valider par l’exploitant réel l’identité juridique, l’adresse, la juridiction applicable, les modalités d’exercice des droits, le contact surveillé, la politique de conservation par domaine, les prestataires/transferts et la rédaction. Configurer MAKOLO_LEGAL_OPERATOR et MAKOLO_PRIVACY_CONTACT_EMAIL dans chaque environnement public ; ne pas utiliser une adresse fictive ni un expéditeur noreply. Le contact configuré doit effectivement traiter les demandes et vérifier l’identité.
- Confirmer les usages Google, les données reçues et conservées, les destinataires, la politique de non-vente et de non-utilisation publicitaire ; revoir ces pages si les usages changent. Google exige des liens publics cohérents avec le domaine vérifié : https://support.google.com/cloud/answer/15549049.
- Le service actuel de suppression désactive et anonymise une partie des données ; il ne traite pas exhaustivement les propriétaires canoniques récents, le SocialAccount Google, les fichiers privés et les copies mobiles. Auditer et compléter les suppressions / conservations justifiées par domaine ; prévoir la réauthentification Google sans mot de passe local et la récupération d’accès. Ne pas annoncer la conformité Google Play tant que ces écarts ne sont pas fermés : https://support.google.com/googleplay/android-developer/answer/10144311.
- Relier les pages depuis les réglages et parcours d’authentification natifs lorsque le lot Google Flutter est intégré ; vérifier la disponibilité sans connexion préalable au compte et sans fuite de données. Pas de nouveau consentement ni case obligatoire simulée par ce lot.
- Tester les routes sur le domaine effectivement déployé avant de les renseigner dans Google Auth Platform ; la propriété de ce domaine reste à établir pour la vérification.
