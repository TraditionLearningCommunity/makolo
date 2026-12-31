# Now Profile et Space — acquisition, couverture et performance

## Référence et constat

Branche de convergence #522 : `fix/discover-a-continuation-context-20261014`.
Base effectivement examinée : `b821f1ae7e52d0dfd944b767f5529895d76f4c4f`.
La recette Windows/Samsung de Gilbert (9 situations, 5 étapes et 4 réceptions,
source Dossier incomplète ; 27 dossiers examinés après extension temporaire
et toujours 9 situations) est un constat déclaré par le propriétaire de
la recette, non une nouvelle mesure effectuée par les agents sur ses données.
Les anciennes limites étaient des limites de candidats et non des frontières
du champ d'attention. Cette intervention conserve les corrections de faux
calme et la modernisation du 31 décembre.

## Réalisation et traçabilité

| Lot | Solution et preuve |
|---|---|
| A | [Producteurs métier et matrice de couverture](NOW-A-PRODUCTEURS-METIER.md), candidat `52e93b2892f38fc83fbfaccc05bc36af87539d9a`. Jour J/Operations et Access autonome, obligation personnelle arrivée à échéance, consentement de l'Espace à un bénéfice Recognition. Les faits et les sorties demeurent chez les propriétaires. |
| B | [Acquisition progressive et mesures](NOW-LOT-B-ACQUISITION.md), candidat `2583b35f500ffa64a019a2b0cb4d3b7703bb26c2`. Fenêtres propriétaires, frontières stables, jeton opaque lié à l'acteur/vue/mandat, progression réelle même à vide et compactage borné de la fenêtre active. Les changements d'autorité invalidés à la continuation nécessitent une nouvelle racine ; aucun résultat ancien n'est transformé en autorisation. |
| C/E Flutter | [Continuité et présentation](NOW-ACQUISITION-FLUTTER.md), candidat initial final de l'agent `3ee894780f27c6e7b9e83ffca0d19517f18394d0`, suivi du formatage et des corrections de convergence. Restauration cloisonnée, contrôle du viewer, révocation et invalidation du curseur, reprise explicite, fin reconnue seulement sur la traversée attestée. |
| D | [Corpus de recette, preuves et commandes PowerShell](NOW-D-CORPUS-RECETTE.md), candidat `bf19140335aae7a8572f0117220beb6f8321968d`. Enrichissement ciblé idempotent/non destructif, aucune transaction de paiement réelle, aucune réinitialisation de données. |
| E Web | Continuation et recherche communes, fragment propriétaire contextuel, acteur et responsabilité Space maintenus, page vide partielle non assimilée à la fin. Une action simple reste directe ; les détails ne sont proposés que lorsqu'ils offrent une profondeur, notamment une attente avec accès au dossier. Les médias restent distincts. |
| F | Convergence des candidats ci-dessus, contrôles détaillés ci-dessous. |

## Mesures et corpus réellement observés

| Situation synthétique | Première acquisition | Acquisition suivante |
|---|---|---|
| 10 situations | 32 SQL ; 10 candidats Journey ; 20 171 octets | fin si sources épuisées |
| 50 situations | 32 SQL ; 21 candidats ; 24 822 octets | 24 SQL ; 21 candidats ; 16 722 octets |
| 100 situations | 32 SQL ; 21 candidats ; 24 822 octets | 24 SQL ; 21 candidats ; 16 722 octets |

Mesures SQLite au schéma courant, environnement cloud non dédié, donc temps
mur variables ; le rapport B donne les relevés de base et candidat, pas de
promesse de latence de production. Avant intervention le chargement borné
s'arrêtait à une fenêtre partielle malgré d'autres possibilités. 105 démarches
silencieuses ont été parcourues en six acquisitions, la démarche importante
plus ancienne ressort, sans faux calme ni scan intégral à l'ouverture.
61 situations Profile, 61 incidents Space et 90 étapes d'une même démarche
retrouvés sans doublons ; dans le dernier cas, jeton maximum 1 976 octets,
changement dans une fenêtre déjà compactée invalide la continuation (400).

Corpus réel via services propriétaires, données de test : 78 situations
Profile en huit pages (complète/fin sur la traversée), 58 Space en six pages
(partielle/fin des sources raccordées). Trois médias autorisés, quatre
situations Jour J/Live établies dans les fixtures ; aucune situation de
recette ni donnée personnelle réelle modifiée. Le test exige au moins 50
des deux côtés. Les quantités ne constituent pas des quotas de production.

## Preuves et états de qualification

- Première convergence A/B + Web : 84/84 tests SQLite au schéma courant.
- Rejeu avec A Access, B optimisation + invalidation d'autorité et D :
  **93/93 réussis**, 111,776 s, aucun ignoré ou échec. Fixtures synthétiques
  et catalogue d'autorisation issu des fonctions de migrations canoniques ;
  cela ne certifie pas les migrations historiques ni PostgreSQL.
- Lot B compact final : campagne de 90 actions et invalidation après
  modification, tests de performance et de présentation ; le rapport du lot
  distingue ses références de qualification.
- Le CI précédent b821f1a avait un seul échec Django sur 4 673 tests
  (101 ignorés), média autorisé absent de N2. L'association en profondeur
  a été restaurée sans répliquer le lecteur : le contrat Golden N2 et la
  suite ciblée de 32 tests de présentation sont passés.
- Chromium 158 : trois scénarios contrôlés de continuation (fixtures côté
  transport, explicitement distincts des permissions serveur), et recette
  de vrais GET Django rendus en Chromium aux dimensions 1366×768 et 390×844
  pour Profile et Space avec interactions de recherche, média, profondeur.
  Les premiers essais ont révélé un test de profondeur supposant à tort
  que toute situation a un bouton ; la fixture a été enrichie avec une
  attente et un consentement Recognition réels, sans imposer une
  profondeur redondante. Aucun accès à la production.
- Les tests Flutter et leur formatage/analyse ont leur résultat séparé
  ci-dessous ; aucune recette physique Samsung n'est revendiquée.
- `npm run build` : sources synchronisées avec les artefacts versionnés,
  sans changement de dépendances. Les nouvelles CI doivent vérifier
  l'assemblage sur son propre SHA.

## Suite et limites

La couverture technique d'une traversée est une observation bornée, datée ;
elle n'atteste pas que le monde n'a pas changé après acquisition. Une
actualisation réexamine les faits devenus admissibles derrière une frontière
déjà parcourue. L'autorisation est revalidée pour chaque demande et action.
La couverture Space reste volontairement partielle tant que la totalité des
producteurs admissibles n'est pas établie. La matrice A identifie précisément
les réserves : notamment attention collective de Conversations représentées
par l'Espace, Dossier collectif, Requirements hors des parcours déjà
raccordés et opérations/mandats sans fait owner d'attention autorisé.
Aucun de ces objets n'est admis mécaniquement et aucun droit n'est déduit
par la présentation. Une fin partielle ne montre jamais « Vous avez tout vu ».

Il reste la qualification CI Django/PostgreSQL, sécurité Pillow et la
recette Samsung réelle. Le corpus s'enrichit via la commande documentée au
lot D uniquement après récupération du SHA consolidé et vérification du
chemin SQLite de recette. Ne pas toucher la base de Gilbert sans qu'il
n'exécute volontairement cette commande. Aucun déploiement ni fusion dans
main ni nouvelles dépendances applicatives.

### Flutter — résultat de convergence

Flutter 3.47.3 / Dart 3.13.3, archive officielle vérifiée ; pub get avec
lockfile, build_runner exécuté. Le script canonique de formatage a été
exécuté ; sept remarques de style résiduelles corrigées puis analyse
intégrale **sans anomalie**. **124/124 tests Flutter ciblés réussis** sur le
code convergé (101 s), incluant les nouvelles continuations vide/partielle,
rejet de curseur, réconciliation et restauration, et la galerie aux tailles
de texte accrues. Ces rendus widgets ne remplacent pas Samsung.

### Web — résultat final

**17/17 tests réussis** en 34,261 s (SQLite schéma courant), incluant
les parcours WS2, le contrat Golden N2, l'exhaustivité visuelle et la
recette navigateur avec des faits Waiting et Recognition légitimes.
La duplication des avertissements a été retirée : le test WS2 vérifie
désormais un seul message compréhensible, une couverture non complète et
l'absence de faux calme, au lieu d'exiger deux formulations équivalentes.
Les contrôles de performance/compactage ont fait l'objet d'un rejeu
distinct 10/10 (dont scénario Web antérieur) ; voir aussi lot B. Ces suites
se recouvrent, ne pas additionner.

[Résultats machine des quatre rendus](now-modernisation/web/acquisition-final/resultats.json) ;
[Profile desktop](now-modernisation/web/acquisition-final/profile-desktop.png) ;
[Profile mobile](now-modernisation/web/acquisition-final/profile-mobile.png) ;
[Space desktop](now-modernisation/web/acquisition-final/space-desktop.png) ;
[Space mobile](now-modernisation/web/acquisition-final/space-mobile.png) ;
[profondeur Profile](now-modernisation/web/acquisition-final/profile-mobile-depth.png) ;
[média Profile](now-modernisation/web/acquisition-final/profile-mobile-image.png) ;
[profondeur Space](now-modernisation/web/acquisition-final/space-desktop-depth.png).
Les scripts de recette sont disponibles dans [web/](now-modernisation/web/).
Captures issues de données synthétiques propriétaires, examinées ; pas des
captures du Samsung de Gilbert. Zéro erreur de page. En Flutter, contrôle
final du formatage : 711 fichiers, zéro changement.
