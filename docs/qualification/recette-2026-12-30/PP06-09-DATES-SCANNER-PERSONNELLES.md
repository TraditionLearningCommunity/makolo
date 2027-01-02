# Couverture personnelle — PP06 / PP09, retrouver les dates à contrôler

Base exacte `9a932d07bd0c4b0de342aaf44869e86cb4a2ac57`. Cinq fichiers préexistants confrontés à leurs blobs GitHub exacts. Cette tranche prolonge [PP01–03](PP01-03-ACTIVITES-PERSONNELLES.md) et [PP04–05](PP04-05-DATES-JOUR-J-PERSONNELS.md). Elle ne remplace ni Scanner, ni Event, ni Accès, ni Journey, ni les modèles de responsabilités.

## Problème et raccordement effectif

Une personne avec un Mandate ACTIVITY_ACCESS_SCAN peut utiliser le Scanner canonique d'une Occurrence personnelle hors Event. Elle ne reçoit pas pour autant ACTIVITY_VIEW. Le catalogue général Mes activités (PP02) ne doit donc pas lui révéler les fiches privées générales. L'ancien endpoint Scanner assignments/current est centré sur les affectations et ne constitue pas un catalogue des mandats directs actifs sans Assignment. Les anciennes surfaces Event restent intactes.

- Nouvelle collection distincte « Dates à contrôler », accessible depuis Mes activités lorsque des Occurrences **planifiées** de porteur personnel sont effectivement dans le scope du mandat direct ACTIVITY_ACCESS_SCAN. Pas d'extension aux Space ou à une autorité plateforme globale; les dates DRAFT, annulées et autres états ne sont pas incluses dans cette collection opérationnelle ciblée. Cette sélection n'introduit pas une nouvelle politique de validation de scan ou d'usage historique.
- Le sélecteur d'autorité direct existant `activity_ids_with_direct_permission` conserve sa logique et le propriétaire `build_scanner_context` est réévalué pour chaque date présentée. Les faits restitués se limitent à l'identité, titre, état/date, horaire et fuseau de la date, responsabilité Assignment de l'acteur si elle existe, et handoff Scanner. Aucun contenu de document, credential, QR, fait opérateur tiers ou nouveau droit. Assignment seul, propriété seule et bénéficiaire seul ne confèrent pas l'autorité Scanner.
- `GET /api/v1/activities/personal/` ajoute conditionnellement `data.links.scanner_occurrences`, distinct de ses items d'Activity générale. `GET /api/v1/scanner/personal-occurrences/?offset=0&limit=20` renvoie une enveloppe `personal.scanner.occurrences`, items et page offset/limit/has_more; limit borné 1–50. Le handoff `links.context` est l'endpoint canonique Scanner Occurrence déjà présent. Les pages Web sont paginées; chaque lien ouvre la vue `core:participant-occurrence-scanner` existante (pas un second Scanner).
- Aucun POST Scanner créé, aucune politique d'accès ou d'utilisation modifiée. Les endpoints de contrôle et de contexte réévaluent l'autorité existante indépendamment de la collection, y compris si un mandat a été révoqué entre lecture et action. Une révocation simultanée à la lecture peut réduire la liste courante; aucune ligne n'est rendue lorsque le resolver refuse à son tour.

## Tests réels exécutés

Deux nouveaux tests avec Profiles et mandats synthétiques réels, droits contrôlés sans mock :
- Agent scanner-only : catalogue général vide, ACTIVITY_VIEW absent, Activity privée générale refusée; collection distincte et passage Web/API vers le véritable Scanner réussissent; Occurrence étrangère, annulée, DRAFT et Space exclues. Mandat seul sans Assignment suffit pour retrouver la date, Assignment propre enrichit le contexte sans conférer de droit. L'affectation d'un autre agent n'apparaît pas. Après révocation du mandat, entrée et item disparaissent; anciens liens Scanner API et Web refusent. Aucun Access, AccessCredential ou AccessUse créé.
- Assignment seul sans mandat : collection vide, absence de lien, route contexte refusée; même propriété personnelle sans mandat ne donne pas Scanner.

Non-régression des six tests PP01/PP04 existants (API, Web, révocation, parcours cumulatif Q06), soit **8/8 SQLite** (23.052 s) et **8/8 PostgreSQL 16.2** (41.600 s). Serveur synthétique arrêté. Banc de schéma ORM courant et seeds historiques auth/subscription réutilisé de PP01–03; pas de certification générale des migrations historiques. L'interface a été testée par Django Client, pas par Chromium ni appareil Flutter. Aucun scan, QR, credential, paiement, service extérieur, donnée réelle ou déploiement.

```text
python manage.py test scanner.test_personal_contexts activities.test_personal_activity activities.test_personal_occurrence
```

## Suivi PP06–10

| ID | Acquisition vérifiée | Reste exact |
|---|---|---|
| PP06 | Responsabilité Scanner repérable sans mandat Activity-view; Assignment et Mandate séparés; révocation réelle et contrôle au handoff | Invitation/acceptation/transfert de responsabilité, autres permissions opérationnelles et scopes |
| PP07 | Aucun parcours participants nouveau | Gestion/invitation/décision/retrait à qualifier sur owner |
| PP08 | Aucune action Access/Credential/Use produite | Délivrance/révocation et interactions capacité/paiement réels à qualifier |
| PP09 | Entrée Scanner personnelle distincte, mandat seul, date annulée exclue, contrôle de contexte et écran existant atteints puis refusés après révocation | Raccordement Flutter, caméra et cycles AccessUse sur appareil; les contrôles historiques Q06 ne sont pas revendiqués comme rejoués |
| PP10 | Non traité | Capacité/placement/concurrence et entrée owner |

La collection ne remplace pas un parcours d'autorité opérationnelle général. Les états et coûts non mesurés restent ouverts.
