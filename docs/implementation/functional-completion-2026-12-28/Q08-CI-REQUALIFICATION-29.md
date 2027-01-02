# Q08 — Réexamen ciblé de la qualification du 29 décembre 2026

Base : `11b4aa8677c946fc4bbf24fcf6dbe143f57e26c2`, PR 522, sans modification de main, déploiement ou données réelles. Le palier ne réouvre ni l'intelligence ni le périmètre de conception.

## Résultats historiques comparés

- [CI 52414967420](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52414967420), job Django 162136194913 : 4 481 tests, 50 échecs d'assertion, 19 erreurs ; 66 libellés communs au job du palier 03 (4 418, 57 échecs et 45 erreurs), 36 disparus et 3 nouveaux libellés. La transition Error→Failure sur une même épreuve n'est pas à elle seule une régression.
- Job E2E 162136195050 : 70 premiers échecs, ventilés par le contrôle indépendant : 22 localisateurs de static hachés, 3 fautes réseau volontaires mal distinguées par la fixture, 6 localisateurs ambigus ou masqués, 2 défauts de navigation/positionnement, 3 autres (login, snapshot, arrondi), 34 parcours restant à requalifier. Ni l'absence des 36 anciens libellés ni ce classement ne prouvent la clôture fonctionnelle.
- APK CI de la révision : [artefact](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52414967404/artifacts/18099299553), compilation uniquement. Pas d'appareil Android, ni autorisation de production.

## Corrections

1. En cours : l'ancre « Voir les dates » visait un identifiant inexistant. Ouverture du calendrier actuel, y compris dans un état vide ; la commande reste fonctionnelle avec le même fragment et ferme N2 sur mobile lorsque le calendrier serait masqué. Le lien de carte élargie ouvre désormais le propriétaire réel, comme la carte compacte ; l'action explicite Comprendre conserve le N2 sur place (l'ancien HTMX écrivait dans un panneau masqué).
2. Conversations : les fenêtres mobiles recouvraient physiquement le lanceur. La hauteur du lanceur et l'espace réservé sont cohérents ; le second échange peut être ouvert sans recouvrir le premier compositeur.
3. Tests de parcours : offre d'attente vraie et en attente appartenant au bénéficiaire, au lieu d'une commande confirmée du tiers ; cache privé et no-store explicitement vérifiés avec révocation maintenue ; Moi → Mes appuis → Partenariat et Mes démarches dans Moi conformément au contrat récent. Les tests d'autorité, de parcours réel et d'IDOR ne sont pas affaiblis.
4. Test concurrence adhésion : SQLite exonéré au niveau de la classe avant tout setup/flush ; rôles canoniques réinitialisés pour PostgreSQL comme dans les autres tests de concurrence. Test ajouté à la voie PostgreSQL Commerce existante, jamais supprimé.
5. Les 18 localisateurs d'assets concernés dans cinq specs E2E utilisent le chemin exact du manifeste WhiteNoise (ou le chemin source en l'absence de manifeste). Aucun contournement, pas de modification de la politique de production.

## Exécutions

Préparation isolée Django E2E, SQLite : 253 fichiers statiques, 1207 post-traitements, 11 assets critiques validés par manifeste. Playwright officiel n'a pas pu télécharger Chromium (HTTP 403 sur CDN) ; Chromium 158.0.8127.0 installé depuis le paquet npm hors dépôt, pas de modification du lockfile ni fournisseur payant.

Contrôle réel Chromium par composant isolé : 320/390/768/1440 px, ouverture et réouverture du calendrier, bouton Discussions cliquable ; séparation physique 6 px sur 320 et 390, 18,59 px sur 768 et 1440. Cela isole le mécanisme CSS/JS, pas une recette de bout en bout.

Playwright sur l'application Django réellement démarrée avec fixtures E2E et static manifest : 4/4 succès en 16,2 s (F2 sélection, menu partagé, N2 → calendrier → propriétaire, conversations mobile avec deuxième fenêtre et brouillon). Voir preuves/palier-13.

Première exécution Django : 15 méthodes, 11 réussites, 3 échecs historiques contractuels (Moi/partenaire et propriétaire des Projets/Dossiers), 1 conditionnel SQLite. La fixture d'attente et Stage07 sont déjà réussies. Les assertions obsolètes constatées ont été réalignées sur les parcours actuels documentés ; seconde exécution à considérer séparément.

Deuxième exécution ciblée Django : 14 réussites sur 15, une conditionnelle SQLite. Contrôle distinct de la classe PG seule sur SQLite : un skip avant fixture, aucun échec. La preuve de concurrence PostgreSQL reste séparée.

Suite élargie interactions, 36 tests : 32 réussites, quatre échecs sur anciens points d'entrée/sélecteurs. Une fois le manifeste correct, on a observé les interfaces réelles : Mark dispose du geste de composition « Envoyer votre demande », et non l'ancien « Continuer » ; Mes ressources possède un titre H1 et un titre de barre H2 ; le scanner Space doit être choisi dans la liste d'activités, contrairement à l'ancien scanner global. Les assertions de style, d'état prêt/non prêt, de POST, de taille et d'invisibilité du scan suivant sont préservées, et les vrais parcours propriétaires re-testés. Ces observations ne sont pas une preuve de fonctionnement de la caméra sur appareil.

Index Python vérifié le 29 décembre : Pillow 13.0.0 reste la dernière distribution proposée. Aucun contournement de l'audit de sécurité ni rétrogradation arbitraire.

Les quatre contrôles révisés ont réussi en 20,0 s, y compris la sélection effective du scanner par son activité, les trois familles de ressources et les cibles tactiles. Les 36 scénarios de cette suite ont été satisfaits par exécutions successives (32 + 4), sans prétendre à une exécution unique intégrée sur le patch final. Les 4 tests de navigation/interaction ciblés précédents sont distincts, mais deux recouvrent la suite élargie.

**PostgreSQL réel 16.16 : 1/1 test de concurrence Loyalty réussi (1,741 s de test, migrations et démarrage séparés).** Deux demandes concurrentes produisent une seule souscription PENDING ; deux activations Finance concurrentes aboutissent au même état ACTIVE ; un seul bonus au solde 10 et une unique écriture ledger. Base neuve synthétique, moteur PostgreSQL local et non SQLite. L'instance a été arrêtée après l'essai. Voir preuve de commande dans `preuves/palier-13/postgresql-loyalty.txt`. Aucun achat, paiement réel, fusion de compte ni fournisseur IA.

## Verdict

Palier ciblé vérifié, sans prétendre à la fermeture des 66 libellés historiques ni des 34 parcours E2E à requalifier. Les quatre contrôles de reprises de l'interface et le test PG élargi ne justifient aucune affirmation générale de couverture. Exécuter la CI à partir du SHA publié et exploiter le résultat sans répéter inutilement les tests déjà satisfaits. Q07 et appareil Android restent des réserves autonomes.
