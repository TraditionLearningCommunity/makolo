# Q07 — Préservation de l'auteur original d'une version documentaire (plan v7)

Base exacte publiée 4447aa634e6e955f8099adeaa51ce99383c1ee5b. Le complément de direction du 30/12 permet les dispositions déductibles de conservation, sans inférer continuité de personne ni modifier les décisions du domaine propriétaire.

## Disposition déterminée

La référence `personal_assets.personalassetversion.created_by` est déjà classée **historical / PROTECT / NO** dans DIRECT-REFERENCES.csv et l'inventaire owner. Le propriétaire `PersonalAssetVersion.save()` refuse toute modification d'une version existante et `delete()` toute suppression directe ; `create_personal_asset_version()` conserve les versions et fixe l'auteur à l'acteur contrôlant selon l'autorité actuelle de bibliothèque. Cette preuve permet de conserver **l'auteur historique exact**, et seulement cet auteur. L'objet controller, sujet Profile ou tiers, usage, contenu, droits futurs, conservation ou transfert des sources nécessitent leurs règles propres : aucun accès ou rattachement déduit.

Le plan interne v7 ajoute cette relation aux originaux immuables, via SELECT borné à 256 + un témoin, filtré par auteur source. Projection interne exclusivement PK version et PK auteur original, disposition retain_original_reference et rewrite_authorized=false ; aucun identifiant asset, hash, titre, nom de fichier, type, dates, contenu, sujet ou contrôleur. L'observation versionnée v7 est HMAC de l'ensemble déjà borné et change si une version nouvelle est observée. Dépassement = scope incomplet explicite sans liste partielle. Le digest n'est ni preuve de même personne, ni consentement final, ni politique de transfert, ni garantie contre une écriture administrative brute.

Les checkpoints v6 et précédents restent historiques, avec leur séquence/digest d'origine. Le premier examen v7 courant est distinct et répété idempotemment sous consentements actuels. La destination seule peut demander l'examen ; l'API de préparation n'expose aucune des références internes. Aucune modification des owners Personal Assets, comptes, fichiers, contrôleur, sujet, version, accès ou autorité. Aucun modèle, migration, exécuteur, transfert, suppression ou réécriture globale.

## Qualification ciblée

Les six chemins existants modifiés ont été comparés par SHA de blob à la base 4447aa6 ; cinq tests historiques n'ont changé que les assertions de version courante 6 → 7, pas les anciennes versions ni les assertions de sécurité.

Nouveaux tests `accounts.test_q07_asset_originals.AssetOriginalPreservationTests` :
- auteur source et sujet tiers, version autre auteur avec sujet source, version de la destination : seule la référence de l'auteur source apparaît ; aucune divulgation payload/provenance/UUID asset. Destination et tiers ne téléchargent pas la version, source conserve son accès. Refus avant consentements, seuls examens destination, API sans référence, zéro mutation de patrimoine ; les gardes de modèle refusent réécriture d'auteur et suppression.
- SELECT exact owner et scope cap, absence de champs sensibles ; cap interdit l'exécution.
- ancien checkpoint v6 intact, nouvel examen v7 répété idempotemment ; création légitime d'une autre version avance l'observation sans affecter l'ancien auteur.

**34/34 SQLite réussis en 14,766 s**, sur copie candidate isolée du code de convergence, dépôt synthetic media et base de test sans connexion externe, semences canoniques du harnais (schéma courant, pas migrations historiques). Suite : accounts.test_q07_asset_originals, accounts.test_q07_financial_originals.FinancialOriginalPreservationTests, accounts.test_q07_funding_originals.FundingOriginalPreservationTests, accounts.test_account_merge_open_to_choices, accounts.test_q07_credential_preservation.CredentialPreservationTests, accounts.test_q07_identity_revision.IdentityRevisionProbe, accounts.test_account_merge_plan, accounts.test_account_merge_preparation. `makemigrations --check --dry-run` normal : No changes detected.

Cette tranche ne qualifie pas PostgreSQL, concurrence, recette complète historique ou Flutter. La préparation n'est pas l'exécution ; identité commune, ensemble des dispositions propriétaires, validation tierce/consentement définitif, verrouillage global, fermeture des références et réconciliation restent ouverts. Aucun déploiement, aucune fusion de comptes réelle.

Qualification complémentaire le 31/12 : **34/34 PostgreSQL 16.2** sur l'archive exacte `78747610be5cf0436ab662989268276dd0a2a674`, mêmes huit modules/classes sélectionnés, 24,293 s, aucune omission, schéma courant synthétique et seeds canoniques ; cluster neuf fermé après tests. Pas de nouvelle qualification de concurrence ou chaîne historique complète sur ce candidat ; aucun compte réel, droit, transfert ou exécuteur activé.
