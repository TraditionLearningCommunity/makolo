# LOT 1 — Conversations : coût de liste et autorisation canonique

Date : 30 décembre 2026. Base `539aebb1eccc6d5f0703c82e152c4fe26206de65`, PR #522. Candidat local détaché `00e4c217d8415702b80a4815f18fb1821a5de9cf`, sans déploiement ni fusion. Aucune migration ou donnée réelle modifiée; l'optimisation Attention déjà publiée est préservée.

## Diagnostic mesuré

Fixture réellement créée par les services owner : 30 conversations directes, 90 Points d'échange, 90 messages, 3 Profiles dont un tiers non autorisé. Deux requêtes HTTP authentifiées `/api/v1/conversations/?limit=10` et `limit=30`, assertions statut 200, taille collection, unread, contenu latest, tiers vide. Les références d'envoi sont uniques par acteur et opération. Capture via connection.execute_wrapper : compteur exhaustif, pas de saturation CaptureQueriesContext à 9000.

Sur la référence, à 30 : 180 requêtes User actif, 90 participation, 90 superusers, 90 droits collectifs, 90 reçus, 90 COUNT messages, 90 latest Entry, 60 Context, 60 Mandate, 30 listes points; 880 SQL au total. Constat : lectures d'autorisation répétées et agrégations par Point, pas une propriété intrinsèque de SQLite.

## Correction

1. Entrées : entry_read_scope propriétaire partage exactement les branches existantes de entries_for (all/own/none) après point_visible_to et can_manage. Le résumé d'une page ne charge plus de flux messages ni auteurs complets; requête groupée de count non lus selon watermark individuel, dernière entrée par RowNumber partition conversation, état personnel réutilisé. Tombstones restent sans corps, auteur propre exclu du unread, visibilité de Point et visibilité des réponses restent distinctes.
2. Liste : réutilisation des caches de vérifications déjà existants, confinés à la même requête owner. Points ordinaires ouverts sans action ou réponse ni résolution ne peuvent produire ACTION_REASONS; leur évaluation d'attention est évitée sans toucher au moteur Now/Attention.
3. Autorité : dans conversation_viewer_ids, la participation explicite ACTIVE et la paire DIRECT appartiennent inconditionnellement à l'union des viewers, laquelle filtre ensuite User actif en DB. Deux preuves SQL EXISTS sont ajoutées, et contrôlées pour le même Profile; elles ne sont pas de simples candidats. Tout autre contexte non prouvé invoque le résolveur canonique complet; absence de contexte = refus. Aucun changement de permission de mutation, aucune lecture inter-Profile, aucun cache persistant. La gestion DIRECT de la paire est exactement une branche de _has_scope_permission, réutilisée seulement dans le cache list HTTP. L'ancien budget M9C n'est pas affaibli.

## Mesures exécutées (schéma courant synthétique)

| Moteur / palier | SQL 10 | SQL 30 | Total s 10 / 30 | SQL s 10 / 30 |
|---|---:|---:|---|---|
| SQLite référence | 420 | 880 | 3,328 / 6,169 | 0,497 / 0,578 |
| SQLite tranche 1 | 213 | 403 | 0,736 / 1,527 | 0,065 / 0,125 |
| SQLite tranche 2 | 133 | 193 | 1,180 / 2,245 | 0,107 / 0,198 |
| SQLite tranche 3 | **12** | **12** | 2,222 / 2,265 | 0,191 / 0,219 |
| PostgreSQL 16.2 référence | 420 | 880 | 16,113 / 24,104 | 6,832 / 8,668 |
| PostgreSQL tranche 1 | 213 | 403 | 2,872 / 5,380 | 1,774 / 2,744 |
| PostgreSQL tranche 2 | 133 | 193 | 5,167 / 4,818 | 1,919 / 1,897 |
| PostgreSQL tranche 3 | **12** | **12** | 3,278 / 0,356 | 1,463 / 0,144 |

Tailles réponse identiques 7 793 / 23 213 octets dans les mesures. Pas d'identité byte-à-byte revendiquée entre bases recréées : UUIDs et dates synthétiques sont générés. Requêtes -97,1% à 10 et -98,6% à 30 pour les deux moteurs tranche3; indépendance de la taille de page observée sur ce corpus, pas garantie de coût identique pour tous contextes complexes. Temps wall-clock soumis à charge concurrente de plusieurs chantiers; pas de garantie 500 ms ni extrapolation Grace/Alain réels. Le test versionné impose <50 requêtes et croissance ≤4 entre ces tailles, effectivement passé en PostgreSQL final.

## Vérifications

- SQLite benchmark et oracle d'agrégation (audience réservée, reçu de lecture, unread, tombstone, aucune fuite tiers) : 2/2 PASS.
- SQLite oracle canonical (direct/Activity/Space/Group, owner/viewer/outsider, participation révoquée, Profile désactivé en DB restant actif en mémoire, annotation d'autre Profile, Conversation sans contexte) : 1/1 PASS.
- 16/16 PASS sur M9C, Read Performance et Exchange Continuity avec fonctions seed historiques 0006/0007/0017. M9C garde seuil historique ≤8. Les tests Read Performance vérifient l'équivalence attention canonique et réévaluation audience. 
- PostgreSQL référence, tranche1, tranche2 : chacun benchmark PASS, mêmes résultats/counts. Final PostgreSQL **9/9 PASS** (benchmark, oracles, M9C, Read Performance), budget et croissance exacts.
- 32 tests Attention/Now/performance foundation : premier passage 23 PASS et 9 erreurs de setup fichiers statiques WhiteNoise non collectés. Collectstatic officiel (253 fichiers copiés, 1 207 post-traités) puis même suite : 31 PASS, un échec test_ongoing_non_htmx_response_keeps_full_document, assertion littérale dist/makolo.js alors que document produit dist/makolo.cdb16fbeaec4.js. Rejeu ciblé sur la référence avec même manifeste et test strictement identique (blob 34ce2873680f8bce11ced92889f72bece4e8e4a2) reproduit exactement l'échec. Aucune nouvelle régression attribuable au candidat, aucune assertion enlevée ni changement storage.
- Tests sur schéma courant créé par syncdb, seed réel strictement nécessaire, pas qualification de l'historique des migrations. Deux tentatives longues de migrations complètes arrêtées (une fixture initiale invalide, l'autre ancien candidat devenu obsolète); aucun succès de migration inventé. Aucun fichier migration changé. Les premières tentatives fixture ont échoué parce que client_reference est globalement idempotente par acteur; corrigé dans la fixture, pas dans le service. PG inter-session impossible (namespace réseau isolé), test local dans la même session init/start/run/stop.

## Fichiers et limites

- `conversations/api_views.py` — blob 61a13c8e1c1dacfd9404fb5212c4760449af8b07
- `conversations/audience_services.py` — blob 745e51c89880cc66a2213f1def7d6cdadb54b382
- `conversations/entry_services.py` — blob 8134fb9286ba3e48fd08436c154cc6ccc5338e73
- `conversations/exchange_list_projection.py` — blob f169647ae0f7511783c7dc9278943e0465a636ca
- `conversations/list_presentation.py` — blob 10b2e18700108eefb3fea4608efe65b71543d46b
- `conversations/presentation.py` — blob aa9708da306efc5371e6fdea75f00771d668b193
- `conversations/test_list_projection_performance.py` — blob 065f0378e14447299871da9a6d65161d756a6250

La branche canonique reste intacte jusqu'au montage coordinateur et qualifications nécessaires. Voir preuves/LOT1-CONVERSATIONS-MESURES.txt pour sorties exactes et liste de SHA256. Mesures actualisées des comptes Grace/Alain/Flutter à exécuter après integration avec environnement utilisateur autorisé. Ne pas augmenter timeout HTTP ou remplacer backend. Pour les autres accès dérivés (mandats, groupe, Space non explicitement admis), le canonical fallback reste potentiellement coûteux; qualifier profils divers et N+1 de recherche, résolutions et médias. Aucune donnée réelle, service externe payant ou intelligence ajoutée.
