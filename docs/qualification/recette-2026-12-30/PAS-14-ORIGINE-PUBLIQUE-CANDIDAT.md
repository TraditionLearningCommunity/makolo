# PAS-14 — Origine publique des liens de Passeport

Le contrat de partage distingue l'origine publique configurée MAKOLO_PUBLIC_BASE_URL de l'origine API. Les versions datées utilisaient déjà l'origine publique; le partage de lien public personnel et collectif reconstruisait le chemin owner avec api.baseUri, ce qui ne convient pas aux environnements dissociés. Le propriétaire projette maintenant une URL absolue seulement pour le chemin public admis, à partir de l'origine configurée. Les chemins historiques restent compatibles; l'application ne fabrique plus un lien externe à partir de son origine API, et refuse une URL absente ou discordante. Avant partage, nouvelle lecture owner et vérification du contexte; un retrait de publication bloque le partage. Une URL locale explicitement configurée en recette reste locale, non promesse d'accès depuis un téléphone externe. Pas de modification des liens datés, QR, droits, données ou configuration réelle.

Tests préparés : API Profile/Space avec hôte API distinct et publication retirée, validation Flutter commune, nouvelle lecture collective et retrait de publication pendant modale. Pas de runtime ni de recette réelle agent; tests, format/analyse et pratique réelle restent à qualifier.

## Qualification réelle ciblée, 1er janvier 2027

Source convergente `42d10cb186db3b225767070b6a4673d508ffe50b`, arbre `87b53a19f770c71b7247966dff34671367f49557`. Les cinq fichiers Dart sont formatés et les règles de style corrigées ; le GET de relecture Space est attaché à la lignée de session via getForSession, sans casser la signature get historique.

- Django SQLite isolée : 25/25 en 7,019 s (sharing.test_passport_public_urls, organizations.test_space_passport_api, core.test_z8_secondary_surfaces_api). Journal SHA256 `0119741eea96845642f1519d6bd4eac6ff538afc3f000b2ead5e70b11f93c0d2`.
- Flutter 35/35 huit suites Passport personnelles/collectives, URL canonique, ordre historique et confidentialité offline. Journal SHA256 `c717de51ba9a0789b0e9357545d9e3649bcf46c54b2c5831fd310988d981a41f`. Analyse mobile complète sans problème.
- Ne modifie aucune configuration publique réelle et n'atteste pas de disponibilité externe. La recette avec publication valide puis retrait, différences des origines en développement/production autorisée et ouverture du vrai lien depuis Samsung reste requise ; PostgreSQL et navigateur n'ont pas été qualifiés ici.
