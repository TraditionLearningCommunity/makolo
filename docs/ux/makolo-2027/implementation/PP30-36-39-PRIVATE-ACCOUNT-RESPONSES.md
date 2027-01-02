# PP30/36/39 — Protection cohérente des réponses privées d'identité/session

SHA base `5f9098c01b16fba9f6e326faf8e11b8135e1efde`. Contrat [mobile API](../../../architecture/mobile-api-contract.md) : les réponses privées du shell (identité, préférences, notifications, conversations, projections personnelles) sont private/no-store ; credentials JWT restent secure-storage. [Handoff M10](../../../architecture/m10-final-production-mobile-handoff.md) distingue données privées et ressources sensibles. Liens au registre de recette PP30/36/39, CPT-06 et contraintes d'isolation des comptes : ce correctif concerne les réponses HTTP, non le stockage local Flutter ou la révocation des permissions.

## Écart vérifié statiquement

`accounts/api/views.py` possède déjà PrivateNoStoreMixin pour Me, UpdateProfile, MakoloIdentifier et préférences ; le même mécanisme est déjà utilisé pour Google Native, email et merge. Cependant RegisterAPIView renvoie UserDetailSerializer (dont téléphone, date de naissance et autres champs privés), UserViewSet renvoie projections privées au propriétaire ou au staff autorisé, Login renvoie access/refresh, et la route refresh utilisait directement TokenRefreshView. Ces quatre chemins ne portaient pas le mixin. Aucun middleware global de cache-control n'est configuré dans config/base_settings.py ; FrontendSecurityHeadersMiddleware ne définit pas Cache-Control. Il s'agit d'une incohérence de garde HTTP de réponse, pas d'une preuve d'incident, de fuite réelle ou de mauvaise configuration d'un cache intermédiaire.

## Correction bornée

Réutiliser le mixin owner existant sur Register, Login, UserViewSet, et une sous-classe mince de TokenRefreshView (même url, même nom de route, serializer/rotation/blacklist inchangés). Pas de nouvelle règle de permission ; pas d'exposition de contenu ou de modification de données ni global middleware. Les routes publiques non privées (ex. status fournisseur) sont inchangées. Aucun fournisseur ou service réel. Les autres réponses génériques de récupération ou session ne sont pas requalifiées par cette tranche.

Tests synthétiques ciblés : inscription, login, rotation et refus de refresh réutilisé, projections privées personnelles et staff autorisé, refus de lecture/autre compte et liste non autorisée. Les assertions statuts, identité et rotation conservent les règles d'autorité existantes. Aucun token, secret ou contenu réel enregistré. Exécuter sur DB de test jetable :

```sh
python manage.py test accounts.test_private_account_responses
python manage.py test core.test_mobile_api_contract.MobileMVPAPIContractTests.test_jwt_refresh_logout_and_password_change_invalidate_old_credentials
```

RED ciblé sur parent avec le seul nouveau fichier de test, puis GREEN sur ce candidat. Le défaut de déclaration est établi par le code ; l'absence effective de header sur le runtime et le résultat des nouveaux tests doivent être vérifiés. Aucun résultat runtime revendiqué par l'agent. Aucune modification du fonctionnement auth, de l'UI, de Now/Découvrir/Métier/Mark, ni données réelles, ref ou déploiement.
