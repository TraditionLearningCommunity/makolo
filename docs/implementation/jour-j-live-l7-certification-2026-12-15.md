# Jour J / Makolo Live — L7, recette d'intégration du 15 décembre 2026

**Statut : EN VALIDATION / INTÉGRATION BLOQUÉE.** Ce document consigne les preuves consultées et les corrections réellement poussées sur la PR #522, et non une certification fictive. Les lots L1–L6 sont développés ; leurs tests doivent réussir ensemble pour clore L7.

## Branche et cible

- Canonique : `TraditionLearningCommunity/makolo`, PR #522, branche `fix/discover-a-continuation-context-20261014`.
- `main` reste intacte ; ne pas fusionner tant que les tests et revues nécessaires ne sont pas tous vérifiés sur **le même HEAD**.
- Les runs ci-dessous sont des observations liées à leurs **SHAs d'origine**. Toute correction ultérieure nécessite une nouvelle preuve, pas une déduction de réussite.

## Vérifications réellement observées

| Gate | Référence datée | Verdict / conséquence |
| --- | --- | --- |
| API Contract et nombreux sous-domaines | HEAD `4284c26d`, 15/12/2026 | Plusieurs workflows réussis ; succès partiels, pas une certification L7 globale. |
| Sécurité dépendances | HEAD `4284c26d`, run `49584652590` | **Échec :** 9 alertes `pip-audit` pour Django 5.2.17. |
| Correctif sécurité | Commit `c0f11aed`, run `49591478267` | **Security supply chain : succès** après épinglage de Django 5.2.20. |
| Django checks + migrations + assets | HEAD `4284c26d`, job `152685180648` | Étapes checks, migrations et assets réussies ; suite complète **annulée** avant verdict. |
| Flutter format / analyze | HEAD `4284c26d`, job `152685301208` | Étapes format, architecture et analyze réussies ; tests impactés **annulés**. |
| PostgreSQL Operations | HEAD `4284c26d`, job `152685180058` | Échec de deux tests de réinitialisation : fixture non vérifiée ne déclenchait pas l'envoi. Fixture corrigée sur #522 ; nouveau verdict requis. |
| Conversation PostgreSQL | HEAD `4284c26d`, job `152685177824` | Échec du test de continuation Web, écran `all` configuré à 40 contre 25 résultats attendus. Pagination alignée à 25 ; nouvelle exécution nécessaire. |
| Web E2E | HEAD `4284c26d`, job `152685181200` | **143 échecs** de plusieurs familles, incluant `/me/ongoing/`, Conversation temps réel et contrôles Web. Correction locale du lookup de date facultative ajoutée ; pas de succès global revendiqué. |
| Android/Samsung, mode avion réel, visual QA | Aucun appareil interactif ni rapport visuel exécuté depuis cette passe | **Non vérifié** : bloquant pour certifier une expérience mobile. |
| CI HEAD candidat | Dernier commit de L7 | En attente de verdict consolidé ; les runs annulés par des commits successifs ne comptent pas comme des réussites. |

## Corrections faites pendant L7

- `requirements.txt` : `Django==5.2.20`, en réponse directe aux alertes de sécurité.
- `authorization/services.py` : option `include_superuser=False` pour résoudre des **Mandats réels** sans transférer automatiquement l'autorité superutilisateur. Valeurs par défaut historiques inchangées.
- `operations/occurrence_experience.py`, `operations/experience_insights.py`, `operations/experience_insight_api.py` : séparation entre responsabilités de plateforme et propriétaires de données Activity/Space. Le superviseur peut être aussi organisateur **si et seulement si** son mandat propriétaire est établi.
- `activities/services.py`, `core/occurrence_experience_web.py`, `organizations/space_ws5_web.py` : publication optionnelle de Live réservée à un responsable Activity/Space mandaté, quel que soit son statut plateforme.
- `accounts/test_operational_hardening.py` : fixture volontairement `email_verified=True` pour exécuter la branche de réinitialisation réellement autorisée, sans desserrer la sécurité de production.
- `conversations/views.py` : pagination Web alignée sur les 25 Points du contrat de continuation et du test existant.
- `templates/core/_ongoing_unit.html` : choix conditionnel d'une date réellement fournie plutôt qu'une résolution obligée de `fact.date`.
- `mobile/lib/features/occurrence/occurrence_experience_content.dart` et les trois écrans Jour J/Live : suppression de la bannière réseau lourde ; indice local discret uniquement lorsqu'une action ou la fraîcheur Live est affectée, sans permission simulée.

## Matrice de certification fonctionnelle L7

| Profil/scénario | Tests/contrats engagés | Verdict L7 |
| --- | --- | --- |
| Participant, seul et sans Live activé | `operations/test_occurrence_experience_live_optin.py`, `e2e/specs/jour-j-live-l7.spec.mjs` | À exécuter sur HEAD final |
| Organisateur, acteur Profil et Space | `operations/test_experience_continuity_l6.py`, `operations/test_experience_depths_l5.py` | À exécuter |
| Participant + organisateur et 3 Mandats simultanés | `operations/test_experience_certification_l7.py` | À exécuter |
| Révocation successive Finance, Scanner, Operations | Même matrice L7, `mobile/test/occurrence_sync_revocation_l6_test.dart` | À exécuter |
| Superutilisateur plateforme sans Mandat owner / avec Mandat owner | `operations/test_experience_depths_l5.py`, `operations/test_occurrence_experience_live_optin.py` | À exécuter |
| Space bénéficiaire chez un fournisseur tiers, sans Dossier | `journeys/test_space_beneficiary.py` | À exécuter |
| Scanner hors Event / AccessUse idempotent / checkpoint / révocation | `scanner/test_occurrence_control_l5.py` | À exécuter |
| Mauvais Profil/Space, cache falsifié, réponse tardive et 403/404 | `mobile/test/occurrence_scope_parser_l6_test.dart` et `mobile/test/occurrence_sync_revocation_l6_test.dart` | À exécuter |
| Fin Live mais Jour J encore utilisable | Tests Django et Flutter L4/L6 | À exécuter |
| Compact/Medium/Wide, gros caractères, plusieurs CTA | `mobile/test/occurrence_continuity_l6_test.dart` + E2E Compact L7 | À exécuter et à observer visuellement |
| Reprise Android/Samsung, brouillons, mode avion et reconnexion | Recette manuelle sur appareils | Non exécutée |

## Conditions obligatoires pour fermer L7

1. Fixer le **HEAD candidat unique** de #522 ; attendre la conclusion des workflows correspondants, puis corriger les causes des erreurs sans affaiblir les tests.
2. Exécuter les tests Django ciblés Jour J/Live/Scanner/Space, `manage.py check`, `makemigrations --check --dry-run` et vérification des migrations non destructives sur PostgreSQL.
3. Exécuter `mobile/tool/dart_format.sh`, `flutter analyze`, les tests Widget/Sync L4–L7 et le build Android de validation.
4. Recetter l'Occurrence sans Live, l'Occurrence Live volontaire, les responsabilités simultanées et le refus/révocation ; reproduire mode avion, cold start et changement Profile/Space.
5. Contrôler réellement Compact, Medium et Wide ainsi que Web E2E (clavier, focus, lecteur d'écran, débordements, double CTA et accès privé).
6. Obtenir les gates pertinentes **vertes sur le même HEAD**, contrôle de périmètre/sécurité, puis revue d'intégration. **Aucun merge implicite.**

### Décision d'intégration

**NO GO au 15 décembre 2026 :** la sécurité possède une preuve de correction sur un commit intermédiaire, mais les échecs E2E et les validations runtime encore manquantes interdisent de qualifier L7 de terminé. Ne pas déplacer la vérité métier, ni relâcher les tests/permissions pour forcer un verdict vert.
