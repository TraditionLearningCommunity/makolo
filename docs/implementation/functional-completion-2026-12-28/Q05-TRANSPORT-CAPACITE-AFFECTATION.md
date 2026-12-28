# Q05/R08 — Affecter un véhicule et restituer les places disponibles

Base locale ebe8c9e, après P09. Cette clôture ponctuelle ne crée pas de MT9. La construction MT1–MT8 demeure la référence et a déjà reçu une première qualification dans Q05-ESPACES-ECONOMIE.md (MT2–MT7, exécution des tests propriétaires, reprise des échecs de fixture).

| Archétypes | Propriétaires et gestes existants constatés dans MT3–MT6 | Preuve / suite |
|---|---|---|
| Activités et Initiatives | Activity, Occurrence, Journey ; création de brouillon, demandes, continuités Resources/Funding selon autorité | MT3 et MT3 native create ; pas de reproduction de ces gestes ici |
| Programmes et Prestations | Activity, sessions, Journey, ServiceCase, Requirement ; décisions et suivi propriétaire | MT4 et groupe 2 ; non exhaustifs sur appareil |
| Commerce | Offer, Order et Payment séparés ; création/édition Offre | MT5, Q05-COMMERCE-PREPARATION ; ne pas dupliquer l'éditeur déjà raccordé |
| Transport | Route, Vehicle, TransportDeparture, CapacityPool, opérations affectation/reprogrammation/annulation | MT5 opérations, correction et preuves locales ci-dessous |
| Créations et Productions | Activity durable, Occurrence de présentation/édition ; création de brouillon via service Activity (N1), N2 distincts, Resources/Presentation propriétaires | MT6, groupe 4 ; ne pas créer d'entité Œuvre, Production, Feed ou CMS concurrent ; profondeur native de gestion non intégralement certifiée |

## Défauts observés et correction

1. Le N3 Flutter « Exploiter ce départ » lisait `capacity.available/unlimited`, alors que le propriétaire Transport fournit précisément `total/consumed/remaining/sold_out`. Même un résultat établi apparaissait « Disponibilité à vérifier ». Le même snapshot est rendu désormais sur Web (N3) et Flutter, distinct des places physiques ; pas de calcul ou de décompte inventé côté interface.
2. L'affectation du véhicule et la diminution de la capacité vendable ne prenaient pas le verrou CapacityPool de la réservation. Un hold pouvait être conclu entre la somme et la réduction. Le service Transport verrouille maintenant d'abord le départ puis le pool propriétaire, recalcule la consommation sous verrou, refuse un véhicule trop petit et maintient une limite vendable déjà inférieure à la capacité physique. Le premier véhicule d'un pool sans limite établit le plafond physique comme le fait déjà la création de départ avec véhicule. Aucun agrandissement implicite du stock, paiement, accès ou remboursement. Cette vérification concerne l'admission concurrente d'un hold ; elle ne certifie pas toutes les courses possibles entre expiration, engagement, annulation ou changements d'autres propriétaires.
3. Le N3 natif associait le geste au seul acteur Space, non à la session Profile avant/pendant la confirmation. Lecture, confirmation et POST sont maintenant liés au Profil exact avec le transport existant `postForProfile`. Le geste est figé avant confirmation, aucune action native ne part si Profil/acteur/époque de lecture a changé. Le retour d'affectation doit porter l'identifiant choisi, puis le propriétaire est relu. Pas de mutation optimiste ni de répétition automatique.

## Preuves et frontières

- Django : 33/33 tests MT5 opérations, Transport et Capacity sur SQLite. Tests nouveaux : refus d'un véhicule 3 places pour 4 réservées, affectation 6 places, disponibilité 2/6 en API/Web, passage à véhicule 20 sans accroissement des ventes, plafond 20 du pool initialement sans limite. Les anciens tests de mandats, révocation, véhicule étranger, annulation et reprogrammation restent intacts.
- Tests concurrents PostgreSQL distincts `transport.test_assignment_concurrency` : imposent les deux ordres d'acquisition et observent une attente réelle de verrou PostgreSQL avant le commit. Préparés pour qualification intégrée ; pas d'exécution PG revendiquée ici.
- Flutter : 8/8 tests réussis (trois nouveaux sur la surface N3 réelle avec transport synthétique : affectation et relecture 8/12→2/6, changement de Profil avant POST sans écriture, lecture sans autorité flotte ; cinq anciens MT5 G3). Analyse ciblée sans anomalie, formatage exécuté. Android réel, recette graphique et transport physique non certifiés.
- Aucun nouveau modèle/migration, ni déploiement, données de production, paiement réel ou IA.
