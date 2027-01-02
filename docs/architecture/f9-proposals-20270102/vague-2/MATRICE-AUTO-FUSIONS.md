# F9 — intersections non conflictuelles

La liste ci-dessous est calculée par intersection exacte des chemins changés depuis c08012ae jusqu'aux deux parents, puis retrait des 23 conflits du merge-tree. Une auto-fusion Git ne signifie pas conformité métier.

| Chemin | Examen / qualification limitée | Reliquat |
|---|---|---|
| accounts/api/views.py | Statut social utilise le request owner, conservant contrôle compte #522. | Parcours login Web/API. |
| docs/architecture/pillow-security-20270102.md | Blob commun identique, pas de modification. | CI de chaque ref. |
| e2e/specs/participant-scanner.spec.mjs | Attend champ image activé avant action et re-scan. | Playwright réel. |
| e2e/specs/subscriptions-v1.spec.mjs | Deux contextes conservés dans intersections, non exécutés ici. | Playwright réel et continuations. |
| frontend/src/scanner.js | Garde activation après installation du décodeur/handler, build régénéré. | Camera réelle et fichier. |
| intelligence/interoperability.py | Projection configuration locale sans secrets, existence credential, labels routes, pas de remote probe ; modules testés. | Parcours activation de services réels. |
| interoperability/presentation.py | Présentation des observations owner et capacités ; modules testés. | Qualification visuelle et intégrations externes. |
| notifications/selectors.py | Agrégats opérateur séparés du selector owner push, aucun compte individuel dans agrégat. | Module d'observation opérateur en sus. |
| notifications/services.py | Cumul non-interruption, consentement différé, endpoint owner ; module 78 tests. | Livraison réelle non testée. |
| operations/subscription_forms.py | Proposition de correction de la réunion de champs billing ; tests draft exécutés. | Parcours opérateur F05-06 exhaustifs. |
| operations/templates/operations/subscription_version.html | Une seule forme owner de revue ; tests draft exécutés. | Accessibilité et UX réelle. |
| payments/services.py | Helper canonique sandbox partagé ; aucun nouveau chemin financier. | Suites Payments intégrales. |
| payments/views.py | Bouton sandbox conditionné au réglage owner ; aucun paiement émis. | Suites Payments Web réelles. |
| presentations/views.py | Source vérifie disponibilité avant upload, statut 409 si revue obsolète. | Suites Presentation propriétaire. |
| recognition/models.py | CreditValuation #522 + gouvernance version #539, migration 0005 ; tests Recognition exécutés. | Suites Recognition et migrations upgrade intégrales. |
| subscriptions/authorization.py | Périmètres Profile/Space et Grant indépendant conservés, test F06. | Suites permissions Subscription intégrales. |
| subscriptions/test_f2_billing.py | Cas règlement obligation autonome conservé ; pas dans campagne 78. | Exécuter test F2. |
| subscriptions/transition_services.py | Échéance owner commune, achèvement self-service, guard annulation financière ; test F06. | Suites S4+F2 et migrations. |
| templates/organizations/console/scanner.html | Champ image initialement désactivé ; rebuild. | Playwright + caméra. |
| templates/scanner/console.html | Même garde ; rebuild. | Playwright + caméra. |
| templates/subscriptions/_preview_content.html | Tarif owner affiché distinct du paiement, pas d'action titulaire en staff_request. | F05-06 checkout + Web/Flutter. |

Les tests indiqués sont une couverture ciblée par module et ne certifient pas individuellement tous les comportements. Aucune assertion d'acceptation métier complète n'est fondée sur cette matrice.
