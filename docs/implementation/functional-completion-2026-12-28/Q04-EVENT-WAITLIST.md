# Q04 — Événement, séance et liste d'attente

Base : `e773268eac85e810899931dae7d1eb3fedf95697` (palier 07).
Contrats : Découvrir N2, Event/Occurrence, Access/Capacity, `waitlist-transfers.md`, `commerce-capacity.md`.
Aucune intelligence avancée, nouvelle politique de paiement ou nouveau Journey.

## Corrections

- Le client Flutter attendait deux champs absents de la projection publique des billets (`is_active`, `is_public`), empêchant le geste d'inscription à la liste d'attente. Le propriétaire expose désormais l'état réel (`available`, `unavailable`, `waiting`, `offered`). La disponibilité tient compte de la fenêtre, du statut de la séance, du stock et de l'ouverture de l'événement. L'état personnel provient exclusivement de l'entrée du Profile. Les dates/heures et le fuseau de la séance associée à chaque offre sont fournis sans inventer d'heure manquante. Le client affiche la séance et le minimum requis avant inscription, identifie exactement le billet retourné, relit l'état après succès, authentifie les lectures du Profile, et lie le POST d'attente à ce Profile. Une place proposée n'est pas un accès ni un billet acquis. La poursuite ultérieure utilise les capacités Now/En cours existantes (hors vérification de cette tranche).
- Le détail Web d'une séance complète n'offrait pas nécessairement de continuation. Il donne maintenant accès au propriétaire des billets lorsqu'une liste d'attente est effectivement disponible. La commande précise la date/heure, conserve la séance choisie et le retour exact. Le geste d'attente existant est réutilisé, pas de nouvel écran de billetterie.
- Le filtre Group déjà imposé par Discovery ne s'étendait pas aux entrées propriétaire Event/Offres, au checkout Web ou à la création de l'attente. Les sélecteurs publics et le service d'inscription appliquent désormais les mêmes règles. Les autorisations de gestion et l'historique personnel restent distincts. La commande vérifie le Groupe avant création; une entrée dont le membre n'est plus admissible n'obtient pas de nouvelle offre, sans interrompre le traitement des membres admissibles. Aucun accès ou paiement n'est attribué à la simple demande d'attente.
- Les offres publiques d'événements non accessibles, annulés, terminés ou hors fenêtre ne peuvent être acquises via ces gestes. Le calcul de vente du modèle et le service partagent le même contrat. Aucun schéma modifié.

## Preuves réalisées

- 30/30 tests Django sur SQLite synthétique isolé (trois nouveaux + suites existantes Tickets, Waitlist/Transfer et handoff Event Discovery). Vérifications : séance pleine → demande de 2 places → replay identique via API, zéro commande ajoutée; groupe interdit/anonyme puis membre et révocation, refus à l'entrée et au POST; deux séances homonymes et refus de la séance annulée.
- Chromium headless local, 390×840 : N2 public → détail Event → contrôle de la liste d'attente → authentification → même occurrence → réelle inscription de 2 places via Web, état persistant confirmé et aucune nouvelle commande. Le script de contrôle n'a effectué aucun paiement.
- Test widget Flutter exécuté sur propriétaire API simulé : en-tête d'authentification, date/heure, geste minimum 2, POST exact, relecture de l'état `waiting`, bouton retiré après confirmation, aucune action sur offre terminée. Cette épreuve ne constitue pas une certification Android réelle.

Restent hors vérification : concurrence PostgreSQL de cette tranche, appareils Android, recette physique d'accès, test des évolutions ultérieures de la file dans Now/En cours. Pas de connexion production, migration ni déploiement.
