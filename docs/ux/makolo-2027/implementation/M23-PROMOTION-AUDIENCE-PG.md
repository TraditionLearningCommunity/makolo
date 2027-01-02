# R1 / M23–M24 — concurrence d'édition et confidentialité Promotion (réserve P44)

**Périmètre borné :** Q05/R05, [P44](../../../implementation/functional-completion-2026-12-28/Q05-PROMOTION-AUDIENCE-PALIER44.md), [registre](../../../implementation/functional-completion-2026-12-28/MATRICE-EXECUTION.md), portes [M23/M24 du plan directeur](README.md), notamment P2D04 (audience/autorité), D07 et P2D05 (validité de la décision owner sous concurrence ; ce test ne qualifie pas à lui seul le Vault, les paiements ni les accès).

PR522 référence `81b747d6535cb51a33ec955d71ac184334cd84c5`, main `c08012ae7684350d9a1e5dec42bd58ffba17f9fc`. Le checkout Linux préexistant est à `59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0` ; comparaison GitHub de P48 indique uniquement 5 tests Flutter et 8 documents/preuves, aucun Python applicatif changé. Les blobs des quatre propriétaires et de l'ancien test de handoff ont été relus au HEAD P48 et comparés identiques :

| Chemin | SHA blob |
|---|---|
| `promotions/forms.py` | `67a9df456435c6523a1efc1267bb8999752d2511` |
| `promotions/views.py` | `af2aba1c31bd4525c6b9f85c67f59a0c3973ecc1` |
| `promotions/canonical_services.py` | `f4a86e23525e35a447415891e02cf54e062ef7a4` |
| `promotions/services.py` | `5b9012e911c20fd3d7a67948abc4d64876bdcbff` |
| `promotions/test_activity_target_handoff.py` | `6287dff1fd66915204a50aa51645359fbce04060` |

## Reliquat et épreuve discriminante

P44 a déjà démontré sur SQLite qu'une édition legacy omettant la clé audience ne doit pas ouvrir une restriction au public ; 11 tests positifs, original défaut rouge documenté. La suite P12 a vérifié la concurrence du quota unique PostgreSQL via `CommercePromotionConcurrencyTests.test_quota_one_allows_only_one_concurrent_commerce_order`, mais ce n'est pas l'épreuve de concurrence de ciblage d'Audience. Recherche dans tests/registre/proofs : aucun test concurrent Audience P44 exécuté, réserve explicitement maintenue. Aucun motif de réimplémentation du produit.

L'épreuve ajoutée dans `promotions/test_concurrency.py` (`PromotionAudienceConcurrencyTests.test_legacy_omission_preserves_latest_restricted_audience_after_concurrent_owner_edit`) confronte deux requêtes Web de l'acteur mandaté, chacune avec son client/session et sa connexion :

1. Promotion synthétique initiale ciblée A, avec A autorisée et B/tiers refusés lors de la cotation owner.
2. La transaction du client qui choisira B tient le verrou Promotion.
3. Un second client, ancien formulaire sans clé audience, commence et arrive à son vrai `SELECT FOR UPDATE` après construction/validation du formulaire antérieur. Le wrapper SQL signale la requête sans remplacer le service, la vue ou le verrou.
4. `pg_backend_pid()` et `pg_blocking_pids(pid_legacy)` vérifient l'attente de la ligne réellement verrouillée par l'autre client ; pas d'ordre déduit d'une temporisation fixe. Attente bornée et `lock_timeout` pour éviter une course ou un blocage invisible.
5. Le premier client choisit explicitement B dans la vue Web existante, puis commit. Le client legacy reprend ensuite le véritable verrou existant, sauvegarde sa description, et doit relire **B**, non l'ancien état A, ni None/public.
6. Après commit des deux, cible Activity inchangée, Audience B exacte ; A et tiers sont refusés par le calcul propriétaire de cotation ; B obtient 15 USD de remise ; zéro rédemption créée par cette cotation. Pas de paiement réel ou de commande réelle.

Le mandat du client est explicite, de portée Space, avec les deux permissions requises (PROMOTIONS_MANAGE/VIEW) ; aucune élévation superuser ou permission venue de l'Audience. Cette fixture ne dépend pas des rôles de migration potentiellement vidés par un `TransactionTestCase` précédent. Le test existant P44 séquentiel dans la même qualification vérifie aussi refus HTTP 403 d'un tiers tentant un choix public, choix vide explicite d'un propriétaire conservant sa sémantique, absence de cotation pour une Activity différente.

## Exécution et limites

Base PostgreSQL isolée sur loopback, moteur 16.16 officiel Debian, DB de qualification synthétique nouvelle, migrations réelles à la création de la base de test, aucun accès production ; Python 3.12.16 et seulement le profil `requirements.txt`, sans worker/fournisseur. Test exécuté par le point d'entrée Django :

~~~sh
# DJANGO_ENV=test, moteur PostgreSQL et base/connexion locale de qualification explicites
python manage.py test promotions.test_activity_target_handoff promotions.test_concurrency --verbosity 2
~~~

Le test PostgreSQL est conditionnel sur son moteur, comme le test quota historique ; ne jamais interpréter un skip SQLite comme une validation de verrouillage. Il appartient déjà au périmètre du workflow CI existant (`promotions.test_concurrency` du shard opérationnel produit) : aucun workflow supplémentaire. Le seul fichier de test modifié est `promotions/test_concurrency.py`; le verdict et l'extrait de preuve suivent.

**Résultat : 7/7 PASS, zéro échec/erreur/skip, en une seule exécution PostgreSQL 16.16.** Les 273 opérations d'application de migration ont été observées ; Django a détruit la base de test, la base synthétique de ce lot a été supprimée et l'instance PG1 arrêtée. Le PG2 indépendant n'a pas été touché. Durée des méthodes rapportée : 8,944 s (ne comprend pas la création/migration de base).

- Les cinq tests exacts du handoff P44 (Web/API owner, Activity canonique, audience omise et tiers HTTP 403, choix public explicite) sont verts.
- L'ancien test quota concurrent PostgreSQL est vert dans la même série.
- Le **nouveau test de concurrence Audience** est vert : preuve de blocage PG effective (assertion `pg_blocking_pids`), deux HTTP 302, description du legacy persistée, B conservée, A/tiers refusés, cotation B 15 USD et aucune rédemption créée.
- Voir [preuve synthétique](M23-PROMOTION-AUDIENCE-PG-PREUVES.txt). Contrôle syntaxe et `git diff --check` réussis ; les quatre blobs propriétaires sont préservés. **Aucun écart runtime observé : aucune correction applicative justifiée.**

La réserve précise P44 concernant la concurrence de ciblage Audience PostgreSQL est levée ; la qualification globale R1, M23/M24, les autres contrats financiers, la CI exacte après intégration et les appareils réels restent distincts. Ce lot ne rouvre pas Q07 et ne change ni politique commerciale, ni migration, ni confirmation métier. Aucun merge main, déploiement, base réelle, paiement ou envoi externe.
