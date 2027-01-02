# F06 — retrouver un abonnement par référence exacte

Base de travail : `80a448d1cdd0316c1e06759bfa7f6f2eb093d94d`.

## Contrat et constat

Le contrat Platform §213.4 demande une « recherche bornée des abonnements par référence et titulaire autorisé ». La liste Support, déjà paginée et autorisée par le domaine Subscriptions, ne filtrait que le nom, e-mail et slug du titulaire. La référence canonique de l'abonnement (UUID propriétaire) existait dans les destinations mais n'était ni recherchable ni affichée dans les dossiers. Une recherche par titulaire pouvait donc nécessiter une exploration des pages ; le besoin de désambiguïsation était distinct de la recherche de personnes.

## Correction

Le formulaire Support propose deux critères indépendants : référence exacte et titulaire. Le premier accepte l'UUID canonique avec tirets ou sa forme hexadécimale complète (sans distinction de casse), puis filtre par clé primaire. Il s'applique **après** la projection autorisée existante (y compris lorsqu'elle est restreinte à une version d'offre et un état de rattachement) ; les autres filtres demeurent des intersections. Une référence invalide exclut tous les dossiers et un message clair explique le problème ; une référence syntaxiquement correcte mais absente ne crée aucune recherche plus large. Un filtre de référence vide est volontairement absent. La même référence apparaît dans la ligne de liste et le dossier, avec une destination de retour exacte. Pas de référence fabriquée, de nouveau modèle, de modification owner, de droit nouveau, de secret, de transaction ni d'appel externe.

Les autorités Support existantes, la restriction d'usage d'une offre, le refus Grant-only et la protection des réponses privées restent inchangés. Aucun accès global à une identité n'est ajouté.

## Preuves et limites

Sur le nouvel environnement cloud vide (Python 3.12.16, module Django absent, checkout et venv antérieurs indisponibles), compilation Python des deux fichiers candidat réussie, puis exécution réelle de la section AST exacte du prédicat isolée avec une requête factice à périmètre préexistant : 10/10 contrôles (référence vide, canonique, hexadécimal/majuscules, espaces, inconnue, préfixe, suffixe, accolades, longueur excessive et intersection excluant une cible hors du périmètre). Ce test ne prétend pas valider l'ORM, le navigateur ou les permissions.

Quatre tests Django préparés : acquisition de dossiers Profile et Space par référence exacte au-delà de la première page, absence de mutation, intersections avec rattachement/version/état/titulaire, références invalides et inconnues, Support/Grant-only/révocation et titulaire ordinaire. À **exécuter** sur le SHA intégré avec les suites de continuité Support et catalogue :

`python manage.py test operations.test_subscription_reference_lookup operations.test_subscription_catalog_usage operations.test_subscription_support_history operations.test_subscription_transition_decision --noinput`

À compléter par PostgreSQL et recette Web opérateur responsive/accessibilité ; aucune réception physique ni qualification globale revendiquée. Aucune ref déplacée, fusion main ou mise en production. Le retrait d'offre entière et les décisions de politique commerciale restent hors de ce lot : ils nécessitent les règles propriétaire déjà identifiées.
