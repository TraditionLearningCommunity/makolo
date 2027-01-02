# Q04 — Requalification des réserves Discovery et lecture des ressources

Base intégrée : 398cf5aa75a6cc1cdc4fe300b439c371a30aaac8 (PR #522). Les capacités déterministes propriétaires et les exclusions d'intelligence de Q04 sont conservées.

## Contrôles repris

| Contrôle historique en échec | Cause démontrée | Correction / preuve |
|---|---|---|
| Heure spatiale compacte | Même instant UTC et +02:00 | Comparaison de dates ISO converties en datetimes avec fuseau, conserve l'égalité de l'instant exact |
| Action événement | Fixture ne crée aucun billet public ; le serveur ne doit pas conduire vers une offre inexistante | Trois vérifications : sans billet, billet uniquement privé, billet public réel. Détails sans billet, véritable route owner billets seulement si un billet public existe ; aucune Journey créée |
| Ressources publiques sans limite de six | Libellé ancien, mais également lecteur iframe impossible sous CSP et X-Frame-Options | Compteur fidèle dans l'accordéon, toutes les huit ressources incluses. Extrait borné fourni par Preparation et lecture complète par lien propriétaire ; refus privé, pas d'assouplissement de CSP |
| Identité de carte | revision est désormais une clé obligatoire nullable de projection canonique | Égalité intégrale de l'identité N1 et Map, plus null explicite quand aucune révision |
| Action Web/Native Service anonyme | Ancien test exigeait owner_contract, alors que le contrat récent start_after_auth distingue navigation et autorité | Action owner de continuation, absence de start, disabled avant auth, requires_auth=true, POST anonyme à l'owner refusé et aucune Journey ajoutée |
| Comptage Journey N3 et proximité | Copie historique comportant 12 Journeys et 18 Occurrences déjà seedés | Tests inchangés passés après isolement ; ne pas maquiller les assertions ni les données |

## Correction Web réelle

La lecture de texte et PDF utilisait des iframes, alors que Makolo refuse les frames (frame-src 'none', frame-ancestors 'none', X-Frame-Options: DENY). Une réponse HTTP 200 ne suffisait donc pas à rendre le document visible. La carte et N2 utilisent désormais l'extrait texte borné déjà fourni par le propriétaire, sans inventer un contenu. Lorsqu'il est incomplet ou absent (budget global d'extrait), le lien d'accès au texte intégral ouvre la route Preparation en nouvel onglet, avec noopener. Le PDF a un lien propriétaire dédié de consultation et un lien de téléchargement. Le CSV est un téléchargement, non une fausse prévisualisation encadrée. Les images, vidéo et audio déjà pris en charge restent consommables selon leurs types. Aucun changement de politique de sécurité, de route de lecture, de permission, de serveur, de stockage, de domaine Space ou Flutter ; aucun endpoint ne gagne d'autorité nouvelle.

## Qualification effectivement exécutée

- **96/96 tests Django réussis** (24,914 s de tests) sur copie SQLite de schéma synthétique déjà migrée (272 migrations appliquées), nettoyée de toutes données applicatives en conservant le catalogue système des rôles et permissions et les métadonnées Django ; PRAGMA foreign_key_check sans anomalie, 0 User, Activity et Journey avant tests. Anciennes 77 méthodes réexécutées et enrichies de 1 test de lecteur, 7 tests d'aperçus documentaires, 5 contrôles frontend sécurité et 6 tests Opportunity Q04. Labels : discovery.api.test_mature_discovery, discovery.api.test_contextual_detail, discovery.test_task26_findability, discovery.api.test_resource_previews, discovery.test_m5_recommendations, discovery.test_n2_presentation, discovery.test_unified_discovery, core.test_frontend_security, discovery.api.test_opportunity_completion.
- La nouvelle méthode owner vérifie N1 et N2, PDF reçu à l'octet près, texte complet, no-store et nosniff, et 404 à la lecture directe d'une ressource restreinte. Aucune donnée privée dans le HTML.
- **Deux parcours Chromium Playwright headless réels**, viewport 390×900 et 1440×900 : ouverture de Ressources (1), développement de l'extrait texte, clic sur "Lire le texte intégral" (nouvel onglet), 2 812 caractères identiques, liste conservée, texte restreint 404, politique CSP stricte et zéro overflow horizontal. Fixture et navigateur entièrement locaux, réseau navigateur filtré à localhost. Pas de validation graphique exhaustive, ni PDF matériel certifié (livraison HTTP validée).
- Historique des contrôles : le premier essai sur une copie nettoyée par flush a retiré aussi les rôles de référence nécessaires aux fixtures ; 28 erreurs, non revendiqué vert. Une relance de 86 tests avec catalogue système préservé a réussi les tests Discovery et frontend, mais 11 méthodes Preparation ont échoué sur connexion SQLite fichier fermée après un test de streaming dans la suite (aucune modification de ce domaine). Le lot ciblé 96 tests distinct, incluant la nouvelle livraison PDF, réussit. La construction fraîche indépendante du schéma a été lancée mais n'a pas encore livré un résultat ; le test ciblé s'appuie sur un schéma déjà migré. PostgreSQL et Android ne sont pas requalifiés par ce complément.

Aucun commit sur main, push ou déploiement effectué par le lot. Aucune intégration IA. Les contrôles de lecture et les décisions métier restent détenus par les owners existants.
