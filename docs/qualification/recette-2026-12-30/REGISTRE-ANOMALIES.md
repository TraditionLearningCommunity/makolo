# Makolo — Registre consolidé des anomalies et révisions de fond

**Recette du 30 décembre 2026 — Mobile Flutter / API Django locale**  
**Statut : collecte, aucune correction autorisée par ce document.**

## 1. Objet et méthode

Conserver les observations de la recette avant d'entreprendre des révisions du fond en comble. Regrouper les symptômes par nature, portée et propriétaires métier, et non corriger chaque capture isolément. Le registre n'est ni un nouveau contrat gelé ni une certification du runtime.

Sources : captures de la conversation (thèmes clair et sombre, plusieurs comptes de test), observations utilisateur, journal Django `Texte collé.txt` et références aux contrats existants. Les références REV-034 à REV-043 sont conservées ; les observations antérieures sont regroupées sous des identifiants provisoires A-* afin de ne pas inventer leur numérotation historique. Les échanges intermédiaires non visibles ne sont pas réputés intégralement récupérés. Les références provisoires devront être rapprochées du registre déjà présent dans le dépôt, s'il existe.

Légende : **O** = observation ; **H** = hypothèse à vérifier ; **P** = piste de révision, non décision d'implémentation. Tous les points restent ouverts. Priorités proposées : P0 blocage/sécurité à qualifier, P1 fonctionnement ou continuité majeure, P2 ergonomie/cohérence. Une priorité de sécurité ne signifie pas qu'une fuite a été constatée.

## 2. Invariants à ne pas perdre

- Makolo marche pour vous ; pas le plaisir de rester, le plaisir d'avancer. Réseau d'action, ni réseau social ni billetterie.
- Activity est le noyau ; Occurrence représente une réalisation particulière ; Journey représente l'engagement. Event n'est qu'une verticale. Respecter les types et catégories existants.
- Django possède les faits, permissions, transitions, accès, paiements, capacité, préparation ; Flutter compose les projections locales. Ne pas inventer de vérité métier ni de bouton sans action réelle.
- Local-first silencieux : contenu local immédiatement utilisable, rafraîchissement discret, intention/outbox seulement si autorisée, décision et réconciliation serveur. Pas de succès fictif, pas de vide affirmé sur un store incomplet, pas de cascade de messages réseau.
- Profile = personne, Space = identité collective ; Assignment = responsabilité, Mandate/Permission = autorité. Team/Group ne confèrent pas implicitement de droits. Une composition ne transfère ni autorité ni données privées.
- Resource, Requirement, Form, Proof, Readiness et AccessCredential sont distincts ; Access = droit, AccessUse = utilisation. Ne pas confondre document possédé et condition satisfaite.
- Langage métier naturel : « opportunité » plutôt que « possibilité » dans Découvrir, indépendamment du modèle Django. « Moi » pour soi en contexte personnel, « Nous » pour soi en contexte collectif, sans effacer l'identité réelle lorsqu'elle est nécessaire.
- Interface adulte, moderne, accessible, sans imitation des réseaux sociaux ou de Google Maps, ni décoration infantile. Réutiliser les composants et services existants là où ils conviennent. Conserver le Mark officiel.

## 3. Famille A — Navigation, session et stabilité Flutter

| ID | Observation / sujet | Révision à instruire | Priorité |
|---|---|---|---|
| A-01 | Visiteur de Découvrir : Commencer → connexion → Now au lieu de l'activité choisie. | Reprise de l'intention et du contexte après authentification ; vérifier permissions, occurrence, retour et annulation. | P1 |
| A-02 | Appui sur l'action de Découvrir : impression de trois transitions avant destination. | Tracer routes, redirections, modales, reconstructions et chargements ; éviter les étapes sans valeur. | P1 |
| A-03 | Écran rouge `navigator.dart` ligne 4096 : `!keyReservation.contains(key)`. | Examiner identité des pages/clés, pile de navigation et transitions concurrentes ; récupérer stack trace et version Flutter. | P0 |
| REV-042.01–02 | Écran rouge `framework.dart` ligne 6281 : `_dependents.isEmpty`. | Examiner cycle de vie widgets, providers, formulaires, contextes et opérations asynchrones. Proximité avec les veilles, causalité inconnue. | P0 |
| A-04 | Deux en-têtes sur certaines pages de Moi, un seul sur Mes accès ; shell parfois encombrant. | Revoir la profondeur et la cohérence des routes, barres, retours, clavier et zones sûres. | P2 |
| A-05 | Recherche avec clavier : `BOTTOM OVERFLOWED BY 226 PIXELS` pendant skeleton. | Vérifier contraintes de hauteur, scroll, insets, petits écrans, taille de texte, chargements et formulaires. | P1 |
| REV-042.07 | Risque de régression lors des navigations et formulaires. | Tests navigation rapide, fermeture durant requête, changement de Profile/Space, reprise et thèmes clair/sombre. | P1 |

Les deux assertions sont des symptômes Flutter distincts ; ne pas présumer qu'elles partagent une cause. Ne pas masquer l'écran rouge en release comme solution.

## 4. Famille B — API, synchronisation, performance, reprise

| ID | Observation / sujet | Révision à instruire | Priorité |
|---|---|---|---|
| A-06 | Now : « Impossible d'afficher votre situation actuelle ». | Examiner projection Now, session, retry et store local ; ne pas inventer une situation calme. | P1 |
| REV-042.03–06 | Découvrir : écran entièrement indisponible ; résultats des veilles également en échec. | Tracer la chaîne complète, préserver les données locales autorisées, reprendre discrètement ; rechercher cause commune sans la présumer. | P1 |
| REV-043.01 | Nombreux `Broken pipe`. | Mesurer annulations, timeouts, transport local/ADB si utilisé, traitement serveur ; ne pas simplement allonger les délais. | P1 |
| REV-043.02 | Requêtes Moi, En cours, interopérabilité et présence des notifications répétées. | Vérifier invalidations, polling, navigation, prefetch, concurrence et mutualisation existante dans Sync Kernel. | P1 |
| REV-043.03 | Première page Découvrir avec index spatial compact ~841 Ko. | Mesurer contribution de l'index spatial, projection, pagination, compression, coût SQL ; ne pas retirer de données utiles arbitrairement. | P1 |
| REV-043.04 | Vagues de 401 suivies de refresh réussi. | Vérifier renouvellement coordonné, attente des requêtes, reprise autorisée et absence de boucles ; ne pas affaiblir l'authentification. | P1 |
| REV-043.05–06 | Push : 400 après changement de compte. | Examiner validation, association installation/token/compte, révocation et isolation ; aucune fuite constatée. | P0/P1 |
| REV-043.07 | Transcription Mark : POST 503 malgré GET 200. | Examiner corps d'erreur, configuration et fournisseur ; préserver audio/brouillon. | P1 |
| REV-043.08–09 | Avatars lourds, médias répétés, avatar 404. | Variantes, cache, références et fichiers physiques, conservation lors des transferts de données. | P2/P1 |
| REV-043.10 | Veille créée mais résultats non observés dans le journal. | Voir famille H ; vérifier raccordement réel de la consultation. | P1 |
| REV-043.11 | Pas de durée/SQL ni horodatages détaillés dans l'extrait. | Instrumenter corrélation requête/action, durée, volume, SQL, annulation, cache, retries sans secrets. | P1 |
| REV-043.12 | Plusieurs comptes utilisés sur un téléphone. | Vérifier isolation des stores, médias, outbox, notifications, requêtes tardives et brouillons. | P1 |

### Preuves quantitatives du journal transmis

Comptage refait directement sur le fichier : 539 réponses HTTP (505 × 200, 1 × 201, 9 × 304, 16 × 401, 4 × 400, 3 × 404, 1 × 503, 0 × 500), et 215 mentions `Broken pipe` distinctes. Les interruptions ne sont pas assimilables à 215 incidents métier. Absence de 500 ne prouve pas l'absence de défaut serveur.

| Route (sans paramètres) | Réponses |
|---|---:|
| `/api/v1/me/` | 92 |
| `/api/v1/me/ongoing/` | 88 |
| `/api/v1/me/interoperability/` | 84 |
| `/api/v1/notifications/unread-presence/` | 78 |
| `/api/v1/discovery/items/` | 10 |

Les quatre premières totalisent 342 réponses (63,5 %). Pas de fréquence par minute déductible. Tailles observées : première page Découvrir 839 642 à 840 985 octets avec index spatial, page 2 158 401, En cours 97 787 pour un compte et 9 878 pour un autre, avatar 1 019 334, 404 média 36 528. Les tailles ne sont pas des mesures de trafic compressé. Des GET identiques retournent souvent des tailles identiques : cela suggère une piste de mesure, pas une preuve de contenu identique.

Éléments positifs : login et refresh 200 ; sauvegarde Découvrir PUT 200 ; Mark texte POST 200 ; intérêts PUT 200 ; veille POST 201 et liste GET 200 ; plusieurs détails Journey/Activity et ressources 200 ; préférences notifications GET 200. Ces réponses établissent l'acceptation HTTP, pas la correction de toutes les sémantiques. Le journal n'établit pas la cause des échecs Flutter, ni une panne générale Django.

## 5. Famille C — Découvrir, action métier et profondeur Activity/Occurrence

| ID | Observation / sujet | Révision à instruire | Priorité |
|---|---|---|---|
| A-07 | « Explorez les possibilités », « Rechercher une possibilité ». | Harmoniser vocabulaire opportunité sans renommer les modèles techniques. | P2 |
| A-08 | Enregistrer prend du temps, indicateur d'attente. | Réaction immédiate selon contrat local-first, intention persistée si autorisée, réconciliation ; pas de faux succès. | P1 |
| A-09 | Bouton d'action central générique (flèche/play) mène à un formulaire de nouvelle démarche avec objectif libre. | Vérifier dispatch métier existant, action réellement disponible, libellé conjugué + icône ; exemples acheter, réserver, commencer, s'inscrire, payer, non nouveaux verbes à fabriquer. | P1 |
| A-10 | Une opportunité visible ne doit pas imposer un Journey générique détaché de l'activité. | Découvrir est une porte majeure vers l'engagement réel ; réserver un concert ou un voyage déclenche la continuité prévue par le métier, pas systématiquement un formulaire libre. | P1 |
| A-11 | Fiche opportunité puis « Voir l'activité » répétant titre/description, peu de profondeur. | Clarifier les rôles des projections : aperçu, occurrence, activité, choix de réalisation et engagement. | P1 |
| A-12 | « Ce qui est établi » puis « Informations non établies », disponibilité à confirmer ; ailleurs activité « Disponible ». | Vérifier sens exact des statuts, portée Activity vs Occurrence, disponibilité/capacité et fraîcheur. Ne pas déclarer contradiction certaine sans données. | P1 |
| A-13 | Icônes de connectivité près de l'auteur, actualisation systématique. | Vérifier sens réel et nécessité ; éviter les marqueurs techniques répétitifs. | P2 |
| A-14 | Titres/descriptions répétitifs, cards et boutons très volumineux. | Hiérarchiser contenu, médias et actions par catégorie ; inspiration éditoriale des références externes sans likes/commentaires/feed social inventés. | P2 |

### Intention métier explicitement formulée

Exemple Mulykap : l'utilisateur découvre un départ Lubumbashi–Kolwezi lundi à 16h, lié à l'activité récurrente de transport. Il doit pouvoir comprendre l'offre et choisir une autre occurrence, par exemple 18h après avoir vu 15h, avant tout engagement. Une occurrence consultée n'est pas encore « mon voyage ». La sélection doit conserver identité, horaire, lieu, conditions et disponibilité applicables ; aucune réservation implicite. Vérifier les contrats et composants existants plutôt que fabriquer un deuxième moteur de sélection. Ne pas imposer cette structure aux activités sans occurrence applicable.

## 6. Famille D — Recherche, carte, géographie et partage

| ID | Observation / sujet | Révision à instruire | Priorité |
|---|---|---|---|
| A-15 | Recherche « ap » : skeleton, overflow, puis « Recherche momentanément indisponible ». | Distinguer recherche locale/interne, sources externes, erreur et résultat vide ; vérifier debounce, annulation, pagination et critères. | P1 |
| A-16 | « Affiner la recherche », « Explorer d'autres sources », frais possibles et toast indisponible. | Clarifier portée, disponibilité et coûts réels ; ne pas laisser une source externe bloquer la recherche interne ; consentement avant coûts. | P1 |
| A-17 | Carte commence à l'échelle mondiale alors que position utilisateur connue. | Prioriser zone pertinente, position autorisée ou contexte choisi ; repli si indisponible ; ne pas recentrer abusivement après geste utilisateur. | P1 |
| A-18 | Clusters, listes de 32 opportunités et fiches flottantes peu élégantes ; plusieurs opportunités au même lieu. | Revoir sélection spatiale, regroupements, zoom, précision réelle, feuille de résultats et fiche contextuelle ; distinguer lieu/activité/occurrence. | P2 |
| A-19 | Carte : itinéraire et références Google Maps. | Makolo montre les opportunités dans l'espace ; réutiliser un service cartographique/itinéraire là où nécessaire sans reproduire Google Maps ni inventer des coordonnées. | P2 |
| A-20 | Menu de partage rectangulaire austère dans Découvrir et En cours. | Moderniser composant partagé, gestes, icônes, accessibilité ; préserver options réellement autorisées (Dans Makolo, partager avec, copier lien, QR). | P2 |
| A-21 | Partager une démarche personnelle n'est pas partager l'opportunité publique. | Vérifier cible et audience du partage, invitation et droits ; un lien/QR ne doit pas transférer de droit ou exposer un dossier privé. | P0/P1 |

## 7. Famille E — Makolo Mark, intention et continuité de résolution

| ID | Observation / sujet | Révision à instruire | Priorité |
|---|---|---|---|
| A-22 | Transcription de 7 secondes indisponible, alors qu'elle fonctionnait auparavant selon utilisateur. | Régression à rapprocher du POST 503 (REV-043.07) ; audio récupérable et retry utile. | P1 |
| A-23 | Audio et plusieurs images, aperçu tronqué, état « À confirmer » et retry. | Vérifier état de chaque pièce, conservation brouillon/audio, envoi autorisé, reprise idempotente ; clarifier conséquence réelle sans langage technique. | P1 |
| A-24 | Plusieurs flèches d'envoi et actions audio, contraste en mode sombre. | Rendre les actions distinctes, accessibles et cohérentes ; vérifier état désactivé et lecture/écoute existante. | P2 |
| A-25 | « salut » → précision nécessaire et même phrase répétée deux fois. | Vérifier résolution des intentions non actionnables et duplication des projections/textes ; ne pas transformer Mark en chatbot social par défaut. | P2 |
| A-26 | « Retrouve mes démarches » → choix forcé d'une seule ; cinq suggestions. | Distinguer intention de consulter une collection et intention de poursuivre un élément ; vérifier mécanisme existant et portée personnelle. | P1 |
| A-27 | « Mes projets encours » → demande de choisir un seul projet. | Même famille que A-26 ; vérifier pluriel, orthographe, filtres et résolution vers collection lorsque pertinente. | P1 |
| A-28 | Après sélection : « Élément sélectionné pour cette demande », clavier revient, puis « Ouvrir la suite ». | Afficher contexte identifiable, vérifier étapes intermédiaires, focus clavier et accès à la bonne destination ; ne pas supprimer une confirmation utile. | P2 |

## 8. Famille F — En cours, Démarche et temps

### REV-034 — En cours

- **O** : bouton pleine largeur portant seulement une icône Journey ; autres cartes présentent Mark/action/partage. Le sens de l'action n'est pas lisible.
- **P** : réutiliser les actions métier existantes, avec libellés contextuels et icônes. « Je décide », « Je valide » étaient des exemples seulement, pas des actions à créer. En absence d'action attendue, ne pas en inventer.
- **O** : « De votre côté » + « Une action de votre part permet d'avancer » sans préciser laquelle ; « Cette démarche continue » redondant.
- **O** : images de démonstration volumineuses, ressources occupant beaucoup de place, titres parfois identiques.
- **P** : hiérarchiser selon ce qui aide à avancer ; ne pas recopier Découvrir ; vérifier sens de Mark sur engagement et partage (A-21).

### REV-035 — Approfondissement d'une continuité

- **O** : carte → carte développée → Démarche, informations répétées ; bouton « Reprendre la démarche » parfois tout en bas.
- **O** : « Mon objectif », « Votre demande » répétant titre, description « engagé. » isolée, statut générique « En cours » ; en-tête volumineux, défilement partiellement masqué.
- **O** : « 1 point vérifié » explicité par « L'état de la démarche permet de continuer ». Vérifier qu'il ne s'agit pas d'un faux Requirement satisfait.
- **O** : dates octobre/décembre passées encore « à venir » ou « En cours » ; un engagement peut rester actif après une occurrence, donc vérifier contexte avant conclure.
- **O** : ressources en liste/carrousel, doublons apparents « Informations pratiques », historique Soumise/Confirmée au même instant, refresh systématique.
- **P** : continuité adaptée au métier (voyage, achat, location, formation, administration, prestation…), rattachement Activity/Occurrence sans perdre Journey ; conditions, pièces, ressources, conversations, accès, paiement et historique seulement si applicables. Distinguer étapes et checkpoints. Vérifier ressources distinctes par identifiant, pas par titre seul.

### REV-036 — Calendrier

- **O** : « Prochaines dates » affiche des dates passées en ordre décroissant ; entrées génériques « Début », répétition « Vérifier la prochaine étape — [titre] », colonnes dates compressant les titres.
- **O** : menus tri/filtre visuellement proches, calendrier visible surtout pour sélectionner une période ; présentation et sélection d'heures/dates à moderniser.
- **P** : revenir au contrat des faits temporels significatifs (`TEMPORAL_FACTS`) : « Quand les réalités déjà engagées vont-elles rencontrer mon temps ? ». Un fait peut servir plusieurs continuités ; un timestamp technique n'est pas un rendez-vous.
- **P** : représentation adaptée aux besoins réels (agenda, jour/semaine/mois à étudier, périodes, chevauchements, rendez-vous, échéances), ouverture pertinente autour du présent, fuseaux, navigation vers continuité, filtres lisibles et composants mutualisés. Pas de vue mensuelle imposée ni de nouveau propriétaire des événements. Calendrier natif à examiner seulement selon contrat et consentement.

Priorité proposée F : P1 pour sémantique des actions, préparation et dates ; P2 pour présentation. Les dates de démonstration doivent être distinguées des erreurs de projection ou de calcul.

## 9. Famille G — Moi, identité, capital personnel, autorités et confidentialité

### REV-037 — Surface Moi

- **O** : identifiant et photo du shell, photo et identité personnelle, profession/pays, biographie tronquée et gestes de modification ; vérifier lisibilité et distinction contexte actif/identité.
- **O** : « Passeport Makolo » puis « Mon passeport » ; carte volumineuse. Moderniser sans dévaloriser le passeport ni créer une carte publicitaire.
- **O** : « Mes démarches » donne accès à projets, dossiers et démarches. Préserver la distinction avec En cours, ne pas fusionner les deux surfaces sans analyse.
- **O** : modes liste/grille ; grandes cartes, aperçus répétitifs, compteurs et icônes variant selon les données. Conserver le choix de représentation et vérifier densité, pertinence des aperçus, fiabilité des compteurs, accessibilité et persistance du choix.
- **P** : conserver les rubriques jusqu'à revue de leurs profondeurs : accès, intérêts/ouvertures, veilles, enregistrements, suivis, collectifs, ressources, historique. Respecter leur nature distincte. Moi est le capital personnel mobilisable selon les permissions, pas un profil social.

### A-29 — Dossier, personnes et responsabilités

- **O** : lors de la création d'un dossier personnel, l'auteur se retrouve proposé comme responsable de coordination ; la page présente « Dossier personnel » comme porteur et le nom de la personne pour coordination et mandat lecteur.
- **Attente utilisateur** : l'auteur/porteur doit disposer dès création des droits maximaux que le contrat de propriété prévoit sur son propre dossier, sans devoir s'ajouter lui-même pour en assurer la gestion. Vérifier la règle existante, la portée du rôle et le contexte personnel/collectif ; ne pas généraliser à tous les créateurs d'objets collectifs.
- **H** : redondance de projection ou confusion entre identité du porteur, responsabilité et autorisation ; un mandat lecteur affiché ne prouve pas que les droits effectifs sont limités.
- **P** : distinguer porteur, coordination, accès, mandats et responsabilités ; filtrer les propositions selon leur pertinence et autorité réelle ; afficher Moi/Nous pour soi lorsque pertinent, identité nominative lorsque nécessaire pour gouvernance ou audit. Ne pas créer de mandat automatique superflu, ni transférer une autorité par simple relation.
- Priorité P1, P0 si défaut d'autorisation ou de confidentialité confirmé.

### REV-039 — Mes accès

- **O** : écran vide, texte introductif, sélecteurs Pour moi / Pour une autre personne, actualisation et lien vers accès terminés.
- **P** : vérifier vrai vide vs local incomplet ; conserver distinction bénéficiaire/acheteur/détenteur/mandataire ; accès adaptés à la nature du métier (transport, événement, formation, retrait, prestation…), états d'utilisation, expiration, révocation et annulation distincts.
- **P** : tester accès réels et credentials, sécurité de présentation QR, droit disponible localement et incertitude sensible ; ne pas inventer accès à partir d'un paiement ou d'une démarche.
- Limite : aucun accès réel visible dans ces captures, donc pas de diagnostic certain de leur présentation ni de leur fonctionnement.

### REV-040 — Ce qui compte pour moi

- **O** : catalogue de chips longs à parcourir, Mes choix / À ajouter, section Ouvert à située plus bas, compteur zéro, double header ; sélection des intérêts reflétée dans Moi.
- **O** : fenêtre de visibilité « Ajouter publiquement » / « Garder privé » ; visibilité publique conditionnée au profil public. Vérifier fréquence réelle de cette fenêtre et gestion des choix déjà enregistrés.
- **P** : distinguer intérêt, ouverture, veille, compétence, disponibilité et engagement ; confronter la taxonomie mixte (secteurs, disciplines, besoins) à celle existante ; ne pas dupliquer le référentiel.
- **P** : moderniser sélection, recherche, densité et lisibilité des audiences ; onglets et sélection rapide privée par défaut à étudier, pas de changement de politique de confidentialité décidé. Jamais de publication implicite.
- Les intérêts orientent Découvrir sans enfermer la personne dans ses préférences.

### A-30 — Passeport

- **O** : modes Complet/Public/Thématique et autres choix partiellement visibles, double en-tête, carte d'identité, informations personnelles, équipes et espaces accessibles, actions confidentialité/historique/PDF/partage.
- **P** : vérifier distinction entre appartenance et accessibilité, portée de chaque présentation, redondances, visibilité effective et export ; aucune information privée ne doit sortir par simple partage d'une version publique. Ne pas assimiler le passeport à une preuve d'identité officielle ni inventer de vérification.

Priorité G : P1 pour confidentialité, droits et vérité ; P2 pour densité et présentation.

## 10. Famille H — Veilles, notifications, recherche persistante

### REV-038 — Préférences de notifications

- **O** : canaux appareils/e-mail/SMS désactivés, certaines catégories actives ; ce n'est pas nécessairement incohérent si les notifications internes restent actives.
- **O** : catégories Sécurité, Événements, Services, Opportunités, communications commerciales ; vocabulaire « possibilités » encore présent ; heures calmes désactivées, début/fin à définir, section appareils.
- **P** : confronter classification aux besoins et aux Domain Events existants, sans créer automatiquement de catégories. Distinguer fait métier, notification, canal et préférence ; désactiver une alerte ne supprime ni responsabilité ni échéance.
- **P** : vérifier permissions OS, disponibilité réelle SMS/e-mail, sécurité indispensable vs préférences facultatives, consentement commercial, heures traversant minuit/fuseaux, multi-appareils et Profile/Space, déduplication et persistance. Moderniser interrupteurs, sélecteurs d'heures et gestion des appareils.
- Relier à REV-043.05–06 (push 400 et isolation des comptes).

### REV-041 — Mes veilles

| Référence | Constat ou travail à instruire |
|---|---|
| REV-041.01 | Veille « Ma veille » / IA : skeleton puis bouton Réessayer isolé. Déterminer erreur vs aucun résultat vs local incomplet. |
| REV-041.02 | Vérifier surveillance effective, critères, résultats et comportement des veilles en pause ; ne pas supposer que le POST 201 prouve l'exécution de la surveillance. |
| REV-041.03 | Afficher résultats locaux autorisés immédiatement, reprise discrète, erreur contextualisée uniquement si nécessaire. |
| REV-041.04 | Formulaire modal presque plein écran, libellés se chevauchant, compteurs permanents, nom générique ; période et plage de dates à articuler. Moderniser création et édition, clavier, défilement et dates. |
| REV-041.05 | Vérifier mutualisation des critères avec Découvrir/recherche et possibilité existante de transformer une recherche en veille ; éviter moteur parallèle. |
| REV-041.06 | Liste de cartes et menu externe peu cohérents ; améliorer hiérarchie et accès aux résultats sans compteurs/statuts inventés. |
| REV-041.07 | Menu pause/renommer/modifier critères/supprimer : icônes peu explicites ; préserver les actions et leur portée, supprimer la veille ne supprime pas les opportunités. |
| REV-041.08 | Vérifier articulation avec Now, Découvrir, Notifications et Mark ; une veille n'est ni un intérêt ni un enregistrement ni un suivi d'une personne. |

Preuve serveur : POST `/api/v1/discovery/watches/` 201, GET liste 200 ; aucune requête de résultats identifiable dans le journal fourni. Examiner route, déclenchement client, résolution des critères, erreurs avant transport et éventuelle annulation. Ne pas reconstruire le domaine des veilles alors que la création est acceptée.

Priorité H : P1 pour résultats, surveillance, notifications et continuité ; P2 pour présentation. La veille concrétise « Makolo marche pour vous » sans exiger une présence permanente dans l'application.

## 11. Famille I — Design system et composants transversaux

Ne pas traiter ces sujets comme des modifications CSS/widget isolées : inventorier d'abord les composants partagés, leurs variantes et leurs usages.

| Sujet | Surfaces concernées | Attendu à instruire |
|---|---|---|
| Actions contextuelles | Découvrir, En cours, Now, Journey, Jour J | Libellé et icône issus d'une action réellement disponible ; destination cohérente. |
| Menus et feuilles modales | Partage, veilles, confidentialité, tri, filtre, carte | Présentation adulte et moderne ; cohérence des gestes, fermeture, focus, accessibilité. |
| Temps | Calendrier, recherche, veilles, heures calmes, activités | Sélecteurs adaptés, dates/périodes/heures, fuseaux et sémantiques distinctes. |
| Cartes et listes | Découvrir, carte, En cours, Moi, ressources | Densité, hiérarchie, aperçus et médias utiles au métier ; pas de cartes décoratives systématiques. |
| États | Toutes surfaces | Vrai vide, incomplet, recherche sans résultat, attente, refus, révocation, erreur et reprise ; éviter faux succès et bavardage. |
| Shell et navigation | Moi et profondeurs, Mark, Découvrir, En cours | En-têtes, retour, clavier, safe areas, état sélectionné, transitions et position de scroll. |
| Langage | Toutes surfaces personnelles et collectives | Opportunités ; Moi/Nous ; éliminer répétitions et jargon de projection. |
| Accessibilité | Clair/sombre et tous composants | Contraste, labels accessibles, cibles tactiles, texte agrandi, tailles d'écran, animations discrètes. |

Palette officielle : #5232DB, #2B176E, #FF704D, #FAF7F5, #0F172A. Les références externes (Google Maps, Facebook, Quora) servent uniquement à examiner des qualités de présentation et de profondeur, pas à copier leurs fonctions ou leur identité.

## 12. Organisation des futures révisions de fond (proposition, non engagée)

| Lot | Périmètre | Résultat attendu avant implémentation |
|---|---|---|
| L1 | Stabilité Flutter, navigation et session (A, B) | Reproduction des assertions, carte des routes, cycle de vie, isolation de session et traces corrélées. |
| L2 | Local-first, performance API et médias (B) | Cartographie Sync Kernel, stores, invalidations, requêtes, budgets mesurés et sécurité. |
| L3 | Découvrir, recherche, carte et engagement métier (C, D) | Contrat des projections, action réelle, choix d'occurrence, continuité après login, partage et géographie. |
| L4 | Mark (E) | Contrat de résolution, audio, pièces, brouillons, navigation et disponibilité de transcription. |
| L5 | En cours, Journey, préparation et calendrier (F) | Audit des états, exigences, ressources, actions, temporalité et profondeur par métier. |
| L6 | Moi, Passeport, accès, dossier et autorités (G) | Audit de la propriété, permissions, confidentialité et capital personnel. |
| L7 | Veilles, notifications et suivi de recherche (H) | Audit de surveillance, résultats, préférences, push et articulation avec recherche. |
| L8 | Design system transversal (I) | Inventaire des composants et règles visuelles, sans réécriture aveugle ni duplication. |

Les lots ne constituent pas un ordre de codage définitif. Les dépendances et causes communes peuvent conduire à les fusionner ou à modifier leur ordre. Les questions P0 de stabilité et sécurité doivent être qualifiées en premier, sans sauter l'analyse de fond.

## 13. Démarche obligatoire avant toute correction

1. Identifier le dépôt canonique `TraditionLearningCommunity/makolo`, la branche réellement testée, le commit, le backend, les migrations, le SDK Flutter, les PR et travaux parallèles. Ne pas supposer que les captures représentent le dernier main.
2. Lire AGENTS.md, README.md, mobile/README.md, blueprint, runbook, current-program-status.md, docs/architecture/, docs/ux/ et kernels Flutter. Retrouver les contrats gelés correspondants (voir §14). Vérifier les mécanismes déjà livrés.
3. Reproduire et établir une preuve : contexte, rôle, action, attendu, obtenu, environnement, trace Flutter et requêtes serveur corrélées. Distinguer données de test, défaut métier, projection, synchronisation, présentation et environnement.
4. Regrouper les causes communes, identifier les propriétaires et écrire un diagnostic avec fichiers, risques et tests. Documenter les écarts contrat/runtime sans changer le contrat implicitement.
5. Proposer une révision de fond avec critères d'acceptation ; obtenir la décision avant de coder. Pas d'ajout de modèle, endpoint, action ou composant parallèle sans justification.
6. Lors d'une future phase autorisée seulement : branche/PR, tests ciblés Django et Flutter, formatage, analyse, CI verte, recette appareil et Web selon impact. Ne pas modifier main sans accord.

### Scénarios de recette à conserver

- Visiteur commence une activité → authentification → reprend exactement l'intention autorisée ; variante annulation, session expirée, occurrence devenue indisponible.
- Découvrir : enregistrer/désenregistrer rapidement, action selon métier, choix autre occurrence, pagination, recherche clavier, sources indisponibles, carte/cluster/lieu partagé, partage public vs privé.
- Now et En cours : données locales présentes/absentes, échecs répétés, reprise réseau, dates passées/futures et fuseaux, readiness réelle, ressources homonymes, navigation directe.
- Mark : texte singulier/pluriel, demande ambiguë, sélection, audio seul, transcription indisponible, plusieurs pièces, brouillon conservé, retry sans duplication.
- Moi : accès pour soi/autrui, états terminés, intérêts privés/publics, passeport et export, dossier personnel/collectif, droits et rôles effectifs.
- Veilles : créer, lire les résultats, modifier critères, renommer, pause/reprise, supprimer, fermer modal pendant opération ; absence de résultats confirmée vs erreur.
- Notifications : canaux autorisés/refusés, changement de compte, ancien token, heures calmes, enregistrement push et isolation des données.
- Stabilité : navigation rapide, changement de Profile/Space, clavier, petits écrans, texte agrandi, thème sombre, application en arrière-plan, ADB/transport local si applicable, build release et debug.

## 14. Contrats de référence à confronter au dépôt

Documents du projet à utiliser comme point de départ ; vérifier leurs versions canoniques et leur statut dans le dépôt avant décision :

- Contrat maître Now / Ongoing / Découvrir / Me (05 octobre 2026) ; contrat Moi et Nous gelé (06 octobre 2026).
- Consolidations données serveur/client/présentation DécouvrirMe, OngoingMe, Moi/Nous et Space Now/Découvrir (10 octobre 2026).
- Contrats UX Now, Découvrir, En cours, Démarche/Journey, Makolo Mark, Recherche transverse, Mes accès, Requirements/Readiness, Préparation/Ressources contextuelles, Historique, Conversations, Personnes et Relations, Forms/Questionnaires.
- Contrat Jour J / Makolo Live et huit archétypes Space métier ; contrats des verticales concernés par les actions et représentations.
- Dossier de transfert, architecture, runbook et état du programme pour déterminer les acquis techniques et travaux parallèles.

## 15. État de clôture de cette collecte

- Registre constitué à partir des éléments visibles et du journal serveur recompté. Aucun correctif, test de non-régression, audit exhaustif du code ou certification n'a été effectué pour ce document.
- Les causes exactes, statuts de PR/CI et versions déployées ne sont pas établis par ces captures. Les hypothèses et les pistes UX ne sont pas des décisions gelées.
- Pas de données personnelles, jetons signés ni identifiants de ressources issus des logs reproduits ici ; conserver les preuves brutes dans un espace autorisé, sans les publier aveuglément.
- Emplacement proposé dans le dépôt, à rapprocher de l'organisation réelle : `docs/revisions/2026-12-30-registre-recette-mobile.md`. Ne pas écraser un registre existant ; fusionner les observations et préserver ses identifiants.
- **Prochaine étape : poursuivre la récolte et compléter ce registre. La révision de fond et le codage constituent des phases séparées.**

## 16. Complément de recette — Mes accès et Historique (13 h 27–13 h 30)

Références provisoires MA-H01 à MA-H08, à rapprocher des REV existantes avant intégration canonique. Priorités proposées, non validées.

| Référence | Constat / vérification attendue | Priorité |
|---|---|---|
| MA-H01 | Navette du 8 janvier 2027 affichée « Valide » le 30 décembre : distinguer droit accordé, fenêtre de validité, autorisation effective et fraîcheur locale. Vérifier Access côté serveur ; anomalie métier non démontrée. | P1 |
| MA-H02 | Date répétée dans la validité sur une seule journée, métadonnées compactées, icône générique : moderniser selon le contexte métier. | P2 |
| MA-H03 | « Vous avez tout vu » après un accès et actualisation permanente : revoir selon local-first et supprimer la logique de flux inutile. | P2 |
| MA-H04 | Vérifier le handoff « Voir les accès terminés » : Historique apparaît avec Tout sélectionné dans la capture suivante ; reproduire le trajet exact et vérifier le filtre initial Accès. | P2 |
| MA-H05 | Historique : trois représentations de recherche simultanées (header, champ, loupe isolée). Mutualiser l'interaction sans refaire le moteur. | P2 |
| MA-H06 | Recherche réactive observée pour k et li ; vérifier périmètre, pagination, exhaustivité locale, combinaison filtres/requête et isolation Profile. Champ vide + Démarches : message générique de non-correspondance, distinguer vrai vide et données incomplètes. | P1 |
| MA-H07 | Titres répétés et statut générique Terminé : vérifier identités Access/Journey/Occurrence, dates significatives, usage réel vs expiration/annulation/révocation. Ne jamais dédupliquer par titre ni déduire participation d'un droit. | P1 |
| MA-H08 | Cartes volumineuses : envisager regroupement temporel compact, titres complets accessibles, états métier lisibles et ouverture de la vérité propriétaire. Proposition UX non gelée. | P2 |

Contrats consultés : Makolo_UX_Mes_Acces_Contrat_Consolide_2026-10-09.md et Makolo_UX_Historique_Contrat_Consolide_2026-10-08.md. Historique reste une projection transverse, pas un domaine propriétaire ; Access, AccessCredential et AccessUse restent distincts. Vérifier les versions canoniques avant implémentation.

Recette future : accès futur/actuel/expiré/utilisé/révoqué, pour soi/autrui, même titre avec occurrences distinctes, navigation depuis Mes accès, recherche avec et sans réseau, pagination et filtre Démarches, retour du détail et conservation du contexte. Aucun code ni test modifié/exécuté ; causes techniques non établies.

## 17. Complement de recette — Mes suivis et Presentation de l’Espace (13 h 33–13 h 34)

Compte different de la serie precedente. References et priorites provisoires, a dedupliquer avec les REV existantes.

| Reference | Constat / verification attendue | Priorite |
|---|---|---|
| MS-P01 | Mes suivis : avatars generiques pour les Espaces et la personne ; verifier projection des images publiques et fallback, sans supposer que les photos existent. | P2 |
| MS-P02 | Nom collectif tronque et « Vous avez tout vu » : ameliorer identification et supprimer la formule de fin de flux inutile. Conserver la liste sobre et les sections distinctes. | P2 |
| MS-P03 | Examiner recherche pour grandes collections, gestion contextuelle du suivi, pagination et reprise locale. Absence de commande visible ne prouve pas absence de fonctionnalite. | P2 |
| MS-P04 | Presentation publique : portion defilee ressemble a Decouvrir ; repetition de l'identite de l'Espace, descriptions et ressources, commandes generiques et espaces verticaux. Verifier la composition entiere avant de conclure. Adapter aux usages et archetypes sans dupliquer les composants. | P2 |
| MS-P05 | Contenus de clinique entrepreneuriale aux descriptions similaires : verifier identites Activity/Occurrence et generation demo ; ne pas dedupliquer par titre ou description. Date « sam. 25 juil. » sans annee : verifier semantique et pertinence temporelle. | P1 |
| MS-P06 | Ressources et actions dans Presentation : verifier audience, permissions serveur, handoff vers le bon proprietaire et absence de fuite privee ; suivi ne confere ni appartenance ni Access. | P1 |

Recette future : ouvrir personne/Espace depuis Mes suivis, retour avec position conservee, suivre/ne plus suivre, avatars presents/absents, noms longs, mode avion, changement de Profile, activites publiques passees/futures, ressources autorisees/refusees et huit archetypes. Comparer avec les contrats canoniques Presentation et Moi/Nous. Le contrat Personnes et Relations concerne principalement les relations du Space et ne doit pas etre transpose tel quel aux suivis personnels. Aucun correctif ni test execute ; causes non etablies.

### 17.1. Clarification métier — conserver les dernières activités publiques

Décision explicitée par le concepteur : la présentation de l'Espace doit également montrer ses dernières activités. MS-P04 ne doit donc pas conduire à supprimer cette composante. La présentation associe identité, métier, activités récentes, actuelles et à venir, possibilités d'action, implantation, confiance et contact.

Distinguer les activités récemment publiées des réalisations effectivement accomplies ; ne pas présenter une publication comme preuve de réalisation. Une activité passée peut légitimement figurer dans la présentation, sans être présentée comme encore accessible. Adapter les informations et actions au métier, à l'état réel et à l'audience autorisée. Mutualiser les composants de Découvrir lorsque pertinent, sans imposer sa logique de découverte à la présentation publique. Les huit archétypes restent applicables.

Pistes à vérifier lors de la révision : ordre et sélection des dernières activités, distinction entre date de publication et date métier, navigation vers le détail, répétitions d'identité, visibilité des ressources et actions selon l'état. Aucun nouveau modèle ni flux social présupposé. Composition précise non gelée ; aucun correctif exécuté.

## 18. Complément de recette — Présentation d’une personne (13 h 34)

Décision du concepteur : appliquer la philosophie de présentation vivante également aux personnes, selon les informations effectivement partageables, sans répéter les explications techniques de visibilité. Ne pas transformer le Profile en Space ni en réseau social.

| Référence | Constat / vérification attendue | Priorité proposée |
|---|---|---|
| PP-01 | Profil consulté : photo, nom, profession, localisation et biographie seulement. Vérifier données démo, audience et projection avant de conclure à une fonctionnalité manquante. | P2 |
| PP-02 | Présentation contextualisée : intérêts, ouverture, compétences, dernières activités et contributions, engagements et initiatives partageables, affiliations, qualifications et possibilités de relation, selon les données et contrats existants. Aucun nouveau modèle présupposé. | P2 |
| PP-03 | Confidentialité silencieuse : le serveur sélectionne les informations autorisées ; le visiteur voit des intitulés naturels et aucune section vide révélant des informations privées. Explications au moment du choix de partage, pas à chaque consultation. | P1 |
| PP-04 | Vérifier suivi, arrêt du suivi, contact et collaboration selon les droits et préférences ; suivre ne confère aucun droit supplémentaire. | P1 |
| PP-05 | Ne jamais exposer automatiquement l’historique personnel, les démarches, accès, ressources, affiliations ou participations privées. Distinguer publication, participation, contribution et réalisation attestée. Vérifier révocation de visibilité et isolation locale par Profile. | P1 |

Recette future : profils riches/minimaux, audiences différentes, changement de visibilité, retrait du suivi, navigation depuis Mes suivis, consultation hors connexion et changement de Profile. Mutualiser les composants pertinents avec la présentation des Espaces sans confondre leurs vérités métier. Les priorités et la composition précise restent provisoires ; aucun code ni test modifié ou exécuté. Les contrats canoniques restent à confronter lors de la révision.

### 18.1. Décision transverse — mutualisation des composants

Décision explicite du concepteur : Découvrir, la présentation personnelle et la présentation de l’Espace réutilisent les composants existants pour les mêmes objets métier, notamment les dernières activités. Ne pas recréer une carte ou un composant par page. Mutualiser identité, médias, ressources, dates, localisation, actions et états lorsque leurs contrats sont communs ; adapter la composition et les informations redondantes au contexte. Préserver les différences métier, les audiences, les permissions serveur et le local-first silencieux. Auditer les composants existants avant toute création ou refactorisation ; aucune duplication technique n’est ici établie par inspection du code.

Fin de cette consolidation : conserver ce registre unique comme référence de la première collecte. Les prochaines anomalies seront récoltées dans la discussion, puis consolidées par lot sur demande, sans réécriture du Markdown à chaque observation. Aucun correctif ni test exécuté.

## 19. Deuxième collecte — Passeport personnel et collectif (13 h 42–13 h 52)

Consolidation v2, 30 décembre 2026. Les sections 1–18 sont conservées intégralement. Les identifiants ci-dessous sont provisoires, à rapprocher du registre canonique. Aucun correctif engagé. Recette principalement visuelle, non certification fonctionnelle.

| Référence | Observation et révision attendue | Priorité proposée |
|---|---|---|
| PAS-01 | Le Passeport d'un Espace ouvre le navigateur externe (127.0.0.1 observé). Décision : consulter le Passeport dans l'application mobile ou dans le Web Makolo, sans quitter son contexte. Retour conservé ; ouverture externe uniquement pour une action explicitement demandée. | P1 |
| PAS-02 | Mutualiser le rendu des Passeports personnel et collectif, aperçu public, personnalisé, thématique et versions, sans confondre leurs projections ni les présentations vivantes. | P2 |
| PAS-03 | Le Passeport complet est long ; hiérarchiser informations personnelles, intérêts, ouverture, activités, faits établis, attestations, collectifs et mandats. Réduire les compteurs et icônes sans valeur ; permettre navigation naturelle. | P2 |
| PAS-04 | Pays affiché CD ou SN : employer le nom localisé du pays, conserver les codes dans les données. Éviter répétition identité et biographie. | P2 |
| PAS-05 | « Journey accomplie » : remplacer le vocabulaire technique par un libellé métier naturel ; distinguer faits établis, droits utilisés, activités publiées, réalisation et attestations. | P1 |
| PAS-06 | Les rubriques groupes, équipes, espaces accessibles et mandats doivent rester distinctes ; aucune autorité inférée de l'appartenance. Vérifier la pertinence des informations selon la variante du Passeport. | P1 |
| PAS-07 | « À enrichir » affiche liens et expériences sans action directe visible. Proposer l'enrichissement contextuel des rubriques réellement manquantes, sans forcer la complétude. | P2 |
| PAS-08 | Mode personnalisé : nombreux champs cochés, longue liste d'activités. Faciliter sélection, aperçu exact et choix par rubrique/élément ; ne pas confondre sélection d'export et publication générale. Ne pas inventer de données ni exposer de données non partageables. | P1 |
| PAS-09 | Confidentialité : liste de champs avec répétition de Public ; ce réglage est un endroit légitime pour expliciter l'audience, contrairement à la consultation publique. Compacter les modales, conserver choix Tout le monde, Moi uniquement, personnes/collectifs autorisés et confirmation explicite. | P2 |
| PAS-10 | Vérifier la cohérence des audiences par champ et élément (intérêts, liens, attestations, activités), activation publique, recherche, révocation, aperçu public et export ; le serveur filtre réellement les données, y compris les compteurs. | P1 |
| PAS-11 | Icône des versions : la version du 2 novembre 2026 affiche une icône générique alors que le Passeport actuel a une photo. Vérifier si la photo était incluse dans l'instantané, sa référence et son accessibilité. Ne pas réécrire l'histoire avec la photo actuelle si elle n'était pas présente à l'époque. | P1 |
| PAS-12 | Historique des versions : préserver contenu, date, référence et provenance de la version ; distinguer mandats actifs à l'époque et mandats actuels. Présentation de la version lisible pendant le défilement. | P1 |
| PAS-13 | Les icônes PDF et partager semblent conduire au même menu. Distinguer export PDF (aperçu/génération/téléchargement) et partage (PDF, dans Makolo, lien public, copie). Mutualiser le service sous-jacent sans rendre les actions indifférenciées. | P2 |
| PAS-14 | Les liens de Passeport doivent utiliser automatiquement l'adresse publique appropriée à l'environnement, non localhost pour un destinataire externe ; vérifier configuration, URL canonique et accessibilité, sans inventer de domaine. | P1 |
| PAS-15 | Modifier le Passeport : formulaire utilitaire, longues sections et séparateurs ; revoir composition, photo, champs, clavier, cohérence des libellés et accès direct aux rubriques. Design adulte et moderne, digne de 2027. | P2 |
| PAS-16 | Identifiant et e-mail ont une action d'édition dédiée ; conserver contrôles de sécurité et vérification. Ne pas assimiler modification de Passeport et changement d'identité authentifiée. | P1 |
| PAS-17 | Harmoniser visibilité générale dans Modifier et Confidentialité, sans deux vérités concurrentes. Adresse et téléphone privés selon droits ; distinguer localisation déclarée et position de l'appareil. | P1 |

## 20. Enregistrements et rappel Activity / Occurrence (13 h 53–13 h 55)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| ENR-01 | Le + de Mes enregistrements ramène à Découvrir : comportement validé explicitement, à conserver. | Acquis |
| ENR-02 | Liste de titres seuls et Mark répété aux deux extrémités ; présenter une identification utile (type, porteur, date ou état si pertinent), action de retrait claire et mutualisation des composants. Retirer « Vous avez tout vu » sur liste courte. | P2 |
| ACT-01 | Activité ouverte depuis Enregistrements : titre, description, porteur, publié, disponible, liste des dates. Rappel : Activity et Occurrence distinctes ; utiliser les composants de Découvrir et les détails déjà étudiés, avec actions et contexte adéquats. | P2 |
| ACT-02 | Occurrences de novembre affichées « Prévu » le 30 décembre 2026, alors qu'une occurrence du 8 janvier 2027 est future. Vérifier états métier, dates, données démo et projection ; une date passée ne prouve pas une réalisation. | P1 |
| ACT-03 | « Publié » et « Disponible » ne signifient pas qu'une occurrence est accessible ; distinguer publication, temporalité, capacité et autorisation. Mettre en évidence les prochaines dates utiles et conserver les passées si pertinentes. | P1 |
| ACT-04 | Descriptions répétant le titre, présentation générique, actualisation permanente : revoir hiérarchie, média, identité du porteur, ressources et actions sans inventer de contenu. | P2 |

## 21. Mes démarches — disponibilité, création et trois vues (13 h 57–14 h 06)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| MD-01 | Chargement prolongé puis échec de Mes démarches, reproduit à 13 h 57 et 14 h 02–03. L'utilisateur indique que la BDD contient des éléments. Après changement de compte, 73 éléments affichés à 14 h 04. Ne pas conclure que le premier compte est réparé ni que le volume est la cause. | P1 |
| MD-02 | Mesurer durée serveur, SQL/N+1, autorisations, sérialisation, taille de projection, transport, parsing, store et rendu Flutter. Envisager pagination et chargement par lots ; afficher d'abord les données locales autorisées, puis enrichir progressivement projets/dossiers/démarches sans attendre tout le graphe. | P1 |
| MD-03 | Message « Réessayez lorsque la connexion revient » attribue l'échec au réseau sans preuve. Distinguer indisponibilité serveur, réseau, session, données locales absentes/incomplètes ; retry utile seulement si nécessaire. | P1 |
| MD-04 | Création dossier/projet : formulaires simples à conserver, harmoniser objectif/nom, description facultative, échéance/horizon, brouillon, choix et effacement des dates ; vérifier validation temporelle et action de création. | P2 |
| MD-05 | Invitations : état vide simple ; ne l'affirmer que si la collection est connue. Conserver distinction invitation en attente et droit accordé. | P1 |
| MD-06 | Vue cartes : cartes volumineuses, sous-cartes et descriptions répétitives. « Et 1 autre dossier chargé » expose le mécanisme de chargement ; préférer une formulation métier fidèle au nombre connu. | P2 |
| MD-07 | Vue liste : type, statut et parent utiles, mais nombreuses lignes secondaires et bordures ; compacter sans perdre les informations essentielles. | P2 |
| MD-08 | Vue organisation : arbre projet → dossiers → démarches à conserver, avec éléments indépendants identifiables. Vérifier expansion, hiérarchie, scroll, accès direct et représentation des liens multiples selon contrats. Ne pas dédupliquer par titre. | P1 |
| MD-09 | Les trois vues doivent partager collection, recherche, filtres, tri, états et navigation, sans requêtes complètes redondantes au changement de vue. Préserver préférences et contexte ; adapter la composition visuelle. | P1 |
| MD-10 | Une démarche est affichée terminée avec début au 30 janvier 2027. Vérifier la signification métier des dates et états et les données démo ; ne pas corriger automatiquement par comparaison de dates. | P1 |

### 21.1. Filtres et tri (14 h 19)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| MD-11 | Filtres type/état/rattachement : menus superposés à la modale, libellé « Tous » ambigu. Revoir composition, sélection visible, réinitialisation, cohérence du bouton Appliquer et accessibilité. | P2 |
| MD-12 | États disponibles actuellement : préparation, en cours, terminé, annulé, archivé. Faire évoluer selon besoins métier et dimensions distinctes (voir §24), puis adapter recherches, filtres et projections. | P1 |
| MD-13 | Dates et tri : distinguer champ temporel, plage et ordre de tri ; éviter combinaisons ambiguës (Échéance / Toutes les dates / Nom A–Z / Croissant). Vérifier tri sans date, filtres combinés et arbre gardant le contexte des parents. | P2 |

## 22. Démarche — préparation et ressources (14 h 07–14 h 08)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| DEM-01 | Décision : Démarche n'est pas nécessairement une profondeur N2/N3 de Découvrir ; elle relève du travail de continuité, notamment En cours et Mes démarches. Mutualiser composants existants mais contextualiser le détail selon l'engagement et la provenance. | P1 |
| DEM-02 | Exemple prise en charge billet Canada : état En cours et description en attente ; vérifier la différence état de cycle de vie et situation. Date passée sans année visible, plage horaire à contextualiser. | P1 |
| DEM-03 | Préparation : « 1 point vérifié » puis « L'état de la démarche permet de continuer ». Vérifier ce qui est réellement établi par le domaine propriétaire ; une condition générique ne doit pas se substituer à un Requirement ou à la Readiness. | P1 |
| DEM-04 | Écran rouge dans Documents et ressources : `type 'bool' is not a subtype of type 'double?' in type cast`. Exception confirmée à l'affichage ; récupérer stack trace, données et champ, examiner contrat API, local, parsing et rendu. Même signature que facturation (§26), cause commune non prouvée. | P0 |
| DEM-05 | L'écran dédié Documents et instructions affiche quatre ressources alors que l'aperçu échoue. Vérifier les chemins de projection/rendu distincts et mutualiser le composant de ressources, avec dégradation locale non destructive. | P1 |
| DEM-06 | Cartes de ressources lourdes, titres homonymes, boutons répétés, textes tronqués. Distinguer lien, fichier, instruction et autres types ; interaction appropriée à chaque type, source et contexte ; ne pas dédupliquer par titre. | P2 |
| DEM-07 | Direction artistique : réduire l'apparence de dessins, grandes bordures, icônes et empilements décoratifs. UX adulte, lisible et fonctionnelle, sans sacrifier l'accessibilité. | P2 |

## 23. Dossier (14 h 10)

Appréciation explicite : le Dossier est globalement bien conçu. Conserver l'organisation ; corrections ciblées plutôt qu'une refonte.

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| DOS-01 | Bouton Lier étouffé entre l'en-tête Démarches et les sélecteurs de vues. Donner un espace et une zone tactile suffisants, vérifier petits écrans et textes longs. | P2 |
| DOS-02 | Un même dossier affiche d'abord aucune démarche/personne visible, puis une démarche avec action requise après chargement. Ne pas confondre collection incomplète et vrai vide ; conserver le contenu établi, charger par section. | P1 |
| DOS-03 | « Aucune personne visible » alors que le contexte indique Porteur : vérifier projection du porteur et audience, présenter Moi lorsque c'est la personne active. Ne pas créer une responsabilité implicite. | P1 |
| DOS-04 | « À faire maintenant » et situation Action requise sont utiles si fondées. Préserver l'accès à l'action réelle ; éviter duplication des libellés et compteurs, employer langage naturel. | P2 |
| DOS-05 | Menu modifier, prérequis, rattachement, changement d'état ; coordination, accès et informations temporelles : conserver rôles et droits, harmoniser les interactions avec Projet sans fusionner domaines. | P1 |
| DOS-06 | « 0 sur 1 démarches visibles terminées » : accord grammatical et vocabulaire ; n'afficher un total que si périmètre établi. Vérifier les quatre vues et leurs sélecteurs. | P2 |

## 24. Projet — composition, collaboration, états et échéances (14 h 12–14 h 19)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| PRO-01 | Trois vues (aperçu, dossiers, échéances) utiles ; donner sens aux icônes et préserver le contexte au changement de vue. Éviter répétition de blocs sans valeur et harmoniser avec Dossier. | P2 |
| PRO-02 | Personnes et accès : le porteur apparaît avec son nom. Décision : lorsqu'il s'agit de la personne active, afficher Moi dans le contexte de travail (identité réelle conservée lorsque nécessaire). | P2 |
| PRO-03 | Invitation : recherche par nom/identifiant/e-mail, rôles Lecteur/Éditeur/Administrateur, confirmation « Invitation envoyée » puis invitation en attente observée. Préserver distinction invitation et accès accordé ; vérifier serveur, destinataire, acceptation, révocation, refus et droits. | P1 |
| PRO-04 | Résultats de recherche d'invitation : avatars génériques, liste qui repousse options et action sous clavier. Mutualiser sélecteur de personnes, gérer scroll, focus et actions accessibles. | P2 |
| PRO-05 | Créer un dossier dans un projet vs rattacher un existant : conserver opérations distinctes, mutualiser formulaire de création et sélection, retirer discours technique inutile. Le dossier conserve son identité ; aucun transfert implicite d'autorité/données/accès. | P1 |
| PRO-06 | Rattachement observé : compteurs passent de 4 dossiers (3 en cours, 1 à préparer) à 5 (4 en cours, 1 à préparer). Observation UI positive, pas certification de persistance ou des droits. | Acquis visuel |
| PRO-07 | Échéances : filtre initial 30 prochains jours, aucune échéance visible. Indiquer filtre actif, distinguer aucune échéance et aucune dans la période, sans inventer une date. Clarifier Sans date / Dossiers actifs et filtres combinables. | P2 |
| PRO-08 | Modifier projet : titre tronqué par champ, dates non définies avec icônes d'effacement inutiles ; harmoniser formulaire, clavier, dates facultatives, préserver brouillon. | P2 |
| PRO-09 | Changement d'état : options En cours, Archivé, Annulé depuis préparation. Examiner transitions disponibles et ajouter uniquement les notions nécessaires au métier (bloqué, suspendu/arrêté, achevé, réussi, etc.), après audit. | P1 |
| PRO-10 | Design des états : couleur sémantique et texte/iconographie cohérents, y compris thèmes clair/sombre. Vert pour réussite établie, bleu pour progression selon convention, rougeâtre pour blocage/échec approprié, neutre pour archivage ; ne pas coder seulement par couleur. | P2 |

### 24.1. Décision métier — plusieurs états simultanés

Le concepteur confirme qu'un projet peut être dans plusieurs états. Ne pas mettre toutes les notions dans une seule énumération exclusive ni multiplier arbitrairement les statuts. Distinguer, sous réserve de l'audit des modèles existants : cycle de vie (préparation/en cours/terminé), situation opérationnelle (bloqué, attente, action requise), résultat (réussi, non atteint si établi) et archivage/visibilité selon le contrat. Exemple : projet en cours et bloqué, ou achevé et réussi. Les situations des dossiers composés peuvent éclairer le projet mais ne changent pas automatiquement son état de cycle de vie. Django reste autoritatif ; identifier les dimensions exclusives et compatibles, règles de transition, droits, historiques, recherche, filtres, agrégations, API, Drift et migrations éventuelles. Ne pas imposer de migration avant audit. Les intitulés précis et palettes sont à valider.

## 25. Identité d'action, création d'Espace, enrichissement et connexions (14 h 23–14 h 33)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| ESP-01 | Le menu Agir en tant que distingue Moi et Espace ; création d'un Espace de test suivie du passage à Nous observée. Conserver ce changement de contexte, sans assimiler identité d'action à compte authentifié. | Acquis visuel |
| ESP-02 | Création Espace : nom et présentation publique, pas de photo ni type visibles. Vérifier le parcours existant et proposer photo, identité et spécialisation selon besoin, sans alourdir la création initiale. | P2 |
| ESP-03 | Texte « Votre préparation reste sur cet appareil. La création effective exige une réponse du propriétaire » technique et ambigu. Retirer en fonctionnement normal ; ne montrer qu'une conséquence réelle si création non confirmée. | P2 |
| ESP-04 | Clavier masque partiellement le bouton de création ; vérifier scroll, insets et action accessible. | P1 |
| ESP-05 | Nous affiche des skeletons puis les rubriques. Afficher l'identité connue et les sections prêtes indépendamment ; éviter blocage global et actualisations visibles inutiles. | P1 |
| ESP-06 | Nous : carte identité, rôle propriétaire et membres, Passeport, démarches, ressources et gouvernance. Préserver la structure et les propriétaires métier ; améliorer densité, images et distinction rôle/mandat si nécessaire. | P2 |
| ESP-07 | Menu collectif montre Espace actif et compte connecté : distinction pertinente. Vérifier libellés des actions personnelles et collectives, dont facturation, paramètres et connexions. | P1 |
| ENRICH-01 | Décision : conserver « 80 % renseigné » (pourcentage réel, pas valeur codée en dur). Enrichissement continu contextuel selon les données utiles à l'écran et à l'action ; ne pas réserver la collecte au Passeport. | P1 |
| ENRICH-02 | Proposer un petit formulaire/modale fermable, saisie rapide, reprise immédiate de l'activité. Préserver brouillon et synchroniser discrètement vers le serveur propriétaire ; succès définitif uniquement après confirmation. Éviter demandes répétées, respecter refus et confidentialité. | P1 |
| ENRICH-03 | Ne pas confondre complétude et Readiness/Trust. Distinguer informations facultatives, nécessaires à une action, sensibles ou vérifiées ; demander uniquement les données utiles, dans le bon contexte Profile/Space. | P1 |
| CON-01 | Connexions de l'Espace : onglet « Mes connexions » devrait être contextualisé en « Nos connexions » ou « Connexions actives » selon l'usage. Distinguer catalogue de services et services effectivement reliés. | P2 |
| CON-02 | Liste très uniforme, icônes puzzle identiques, catégories techniques longues et tronquées, répétition « appliquée au domaine ». Revoir regroupement, noms, visuels disponibles et descriptions orientées usage, sans inventer de marque ni de capacité. | P2 |
| CON-03 | Recherche réactive observée avec ac/op et catégorie sélectionnée. Garder filtre actif perceptible, recherche et effacement accessibles ; distinguer vrai aucun résultat et catalogue incomplet. | P2 |
| CON-04 | Détails de service : beaucoup de vide et texte « Ce service reste consultable... configuration autorisée... ». Présenter ce que permet le service, conditions pertinentes et action autorisée si réellement disponible ; éviter discours serveur systématique. | P2 |
| CON-05 | Pied de liste « Toute connexion nécessite une vérification du serveur » inutile en simple exploration. Informer au moment où l'action est effectivement empêchée. | P2 |
| CON-06 | Mutualiser catalogue, recherche, détail et présentation Profile/Space, avec portée, droits et secrets séparés. Les entrées démo ne prouvent pas une intégration réelle. | P1 |

Périmètre explicitement fixé : contrôle de l'affichage des Connexions uniquement. L'effectivité des services, les clés, la facturation externe et les appels fournisseurs ne sont pas testés ici.

## 26. Abonnement, facturation, paramètres et comptes (14 h 36–14 h 37)

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| ABO-01 | Exception Flutter `type 'bool' is not a subtype of type 'double?' in type cast` sur Abonnement & facturation. Tracer le champ exact ; vérifier contrat API, désérialisation, données locales, capacités booléennes vs quotas numériques, couche Presentation. Ne pas remplacer arbitrairement par zéro. | P0 |
| ABO-02 | Écran rouge sans présentation de secours. Préserver navigation et données établies ; corriger la cause, ne pas seulement masquer l'exception. Même signature que DEM-04, causalité commune à vérifier. | P0 |
| ABO-03 | Comparaison indique aucune différence de capacité déclarée. Distinguer absence d'information, équivalence réelle, fonctions, quotas, services et conditions commerciales. Ne pas inventer d'avantages. | P1 |
| ABO-04 | Présentation des offres administrative : hiérarchie prix/nom/avantages/conditions et ordre métier à revoir. Les tarifs 7 et 18 USD/mois sont des données démo, non validation commerciale. | P2 |
| ABO-05 | `Disponibilité : available` non traduit. Libellé naturel si utile ; ne pas exposer le code brut. | P2 |
| ABO-06 | Format prix `USD 18.00 / mois` : localiser montant, devise et période de facturation, sans altérer montant réel. | P2 |
| ABO-07 | Modale Examiner cette formule trop textuelle ; montrer formule actuelle/nouvelle et conditions essentielles, retirer mécanisme interne d'enregistrement préalable. | P2 |
| ABO-08 | Distinguer offres DEMO/sandbox et réelles, maintenir une identification de test claire et ne pas mélanger transactions réelles et démo. | P1 |
| ABO-09 | Vérifier montant dû, prise d'effet, renouvellement, ajustements et confirmation. Abonnement actuel reste actif jusqu'à confirmation si contrat le prévoit ; aucune activation fictive. Effectivité du paiement non testée. | P1 |
| PAR-01 | Paramètres globalement propres, conserver apparence, accessibilité, notifications, confidentialité, sécurité et informations légales. Clarifier périmètres application, compte personnel et Espace. | P1 |
| PAR-02 | Aucun réglage de langue visible ; examiner localisation existante avant ajout. | P2 |
| PAR-03 | Version 0.1.0 (1) et DEV : identifier précisément le build en recette (commit, date, environnement, numéro) dans une fiche diagnostic autorisée, sans secrets. | P2 |
| CPT-01 | Initiales B/W semblent dérivées du username et non du nom affiché. Utiliser les initiales du nom si photo indisponible. | P2 |
| CPT-02 | Photos des comptes mémorisés absentes alors que certaines existent dans le profil courant ; vérifier références, cache et autorisation locale. Mutualiser avatar. | P2 |
| CPT-03 | Écran Choisir un compte : grandes cartes, logo et marges réduisent la densité. Moderniser et compacter sans perdre accessibilité. | P2 |
| CPT-04 | Accès rapide disponible répété ; privilégier signalement des comptes nécessitant une action, conserver mécanismes de sécurité. | P2 |
| CPT-05 | Identifier clairement le compte actuel, si pertinent au parcours de changement de compte. | P2 |
| CPT-06 | Distinguer changer de compte, agir en tant que, retirer de cet appareil, se déconnecter et supprimer un compte ; ne pas confondre leurs effets. | P1 |
| CPT-07 | Vérifier isolation des données locales, médias, sessions, tokens, outbox, requêtes tardives et notifications entre Profiles. Aucune fuite établie par la capture. | P1 |

## 27. Synthèse de la deuxième collecte et préparation de la future révision

- Stabilité : deux manifestations bool/double (ressources et facturation) à rapprocher ; ne pas multiplier les correctifs avant d'avoir identifié les champs et la cause. Les assertions Flutter déjà recensées restent distinctes.
- Performance : charger par lots les projections lourdes, mesurer les coûts avant optimisation, rendre les sections indépendantes et maintenir local-first silencieux. Le changement de compte qui affiche 73 éléments ne démontre pas la cause de l'échec précédent.
- Composants : mutualiser les cartes d'Activity/Occurrence, ressources, avatars, sélecteurs de personnes, présentation Passeport, formulaires Dossier/Projet, filtres, états et comportements de chargement lorsqu'ils partagent un contrat ; contextualiser les actions et conserver les propriétaires métier.
- États : séparer les dimensions métier compatibles, adapter données, API, recherche, projections et design uniquement après audit. Ne pas inventer de succès ni transformer une date passée en réalisation attestée.
- Design : adulte, moderne, calme et accessible ; réduire cartes imbriquées, icônes répétitives, textes techniques, rafraîchissements permanents et formules de fin de flux. Conserver ce qui est apprécié (Dossier, trois vues, navigation vers Découvrir depuis Enregistrements, paramètres globalement propres).
- Enrichissement : conserver le taux de complétude réel, petites demandes contextuelles facultatives et sauvegarde discrète, sans bloquer une action indépendante.
- Sécurité : audience des Passeports et exports, versions historiques, liens publics, invitations, identité d'action et changement de compte à qualifier ; aucun élargissement implicite de droits.

### Recette future complémentaire

Vérifier Passeport natif/Web, quatre variantes, versions avec/sans photo historique, confidentialité par destinataire et export PDF/partage ; URL publique depuis un autre appareil ; Enregistrements et Activity/Occurrence ; Mes démarches sur comptes peu et fortement peuplés, froid/chaud et mode avion, pagination, arbre et filtres ; Démarche et ressources de tous types ; Dossier/Projet, invitation et rattachement, rôles et états combinés ; création Espace et changement d'identité ; enrichissement contextuel et reprise ; catalogue Connexions (effectivité dans une phase distincte) ; abonnement personnel/collectif et données booléennes/numériques/nulles, puis paiement sandbox dans une phase autorisée ; paramètres et changement de compte, thèmes et accessibilité.

### Clôture v2

Le premier registre est préservé intégralement ; cette annexe consolide les observations suivantes disponibles dans la conversation, jusqu'à 14 h 37. Les échanges intermédiaires qui ne sont pas accessibles intégralement ne sont pas réputés reproduits mot pour mot. Les références et priorités ajoutées sont proposées, à dédupliquer avec le dépôt ; les causes techniques, la version Git et l'effectivité des services n'ont pas été établies ici. Aucun code, base de données, dépôt, CI ni déploiement modifié ; aucun test exécuté. Ce document reste un registre de collecte, pas une autorisation de correction.

## 28. Conversations — complément v3 (15 h 36)

Constat sur Samsung : écran Conversations entièrement vide de contenu, icône d'erreur, message « Impossible de charger vos conversations. », bouton Réessayer ; icônes enveloppe et actualisation dans le header, cette dernière grisée sur la capture. Aucun résultat de nouvelle tentative ni journal serveur fourni pour cet incident.

| Référence | Observation et révision attendue | Priorité |
|---|---|---|
| MSG-01 | Liste des conversations indisponible : anomalie bloquante pour la consultation. Reproduire sur le compte et le contexte d'action concernés ; vérifier requête API, statut HTTP, logs Django, permissions, pagination, projection et désérialisation Flutter. Cause non établie. | P1 |
| MSG-02 | Vérifier local-first : afficher immédiatement les conversations autorisées déjà synchronisées et conserver messages et brouillons lors d'un échec d'actualisation ; ne pas remplacer une liste utilisable par un écran d'erreur. La capture ne prouve pas que des données locales existent. | P1 |
| MSG-03 | Distinguer premier chargement sans données, collection réellement vide, données locales incomplètes, erreur réseau, erreur serveur et accès révoqué. En absence de contenu exploitable, conserver un message sobre et Réessayer ; ne pas attribuer automatiquement l'échec à Internet. | P1 |
| MSG-04 | Mesurer latence, volume de réponse et requêtes SQL ; si nécessaire charger par lots les résumés de conversations, puis les messages à l'ouverture, sans recalcul global ni cascade de requêtes. Hypothèse de performance à vérifier. | P1 |
| MSG-05 | Actualisation dans le header et bouton Réessayer : vérifier leur rôle et éviter deux commandes redondantes dans l'état d'erreur ; garder les gestes habituels de rafraîchissement discret. Vérifier la signification et l'accessibilité de l'enveloppe sans présumer sa fonction. | P2 |
| MSG-06 | Rapprocher cet incident des échecs Découvrir, Veilles et Mes démarches déjà recensés : rechercher une cause commune éventuelle dans API, session ou sync, sans les fusionner avant diagnostic. | P1 |
| MSG-07 | Mutualiser les états de chargement/erreur et les composants de conversation selon les contrats existants ; préserver la contextualisation Profile/Space et des conversations liées aux objets métier. | P1 |

Recette future : ouverture à froid et à chaud, compte avec/sans conversations, réseau coupé puis rétabli, erreur serveur répétée, pagination, changement de compte et d'identité d'action, maintien des brouillons et des données autorisées, révocation. Vérifier que la reprise ne provoque ni doublons ni mélange de données. Les fonctionnalités de messagerie ne sont pas certifiées par cette capture.

Clôture v3 : contenu v2 conservé intégralement, sept observations complémentaires (références et priorités proposées). Aucun correctif, test runtime, accès serveur ou changement de dépôt effectué.

## 29. Consolidation de la recette Conversations et Now — 30 décembre, après v3

Périmètre de cette collecte : anomalies personnelles et transversales observées, principalement Flutter/Samsung, quelques essais Web. Les observations Space déjà présentes dans v3 restent historiques ; aucune nouvelle qualification des consoles Space ou Platform. Jour J et Makolo Live sont reportés et ne constituent pas des anomalies à traiter dans cette campagne ; toute référence historique à ces sujets reste hors périmètre actif. Le [registre de couverture personnelle](COUVERTURE-PROFIL-PERSONNEL.md) distingue les parcours non testés des anomalies. Ne pas compter une capacité non essayée comme un bug.

Nature : UX interaction ; UI présentation ; M mobile Flutter/Android ; W Web ; B backend ; A API/projection ; F fonctionnel ; PERF performance ; L local-first ; D données ; S sécurité/autorité ; I intelligence. Plusieurs natures peuvent coexister ; la plateforme d'observation ne désigne pas la cause. Statut : O observé ; V à vérifier ; P proposition ; R amélioration observée, requalification nécessaire. Priorités provisoires P0–P3.

### 29.1 Continuité et performance

Le profil Grace et Alain ont été mesurés sur SQLite par le concepteur au SHA 539aebb1e : attention 0,115/0,117 s, Now 2,252/0,389 s (124/156 SQL), Conversations API 6,346/5,198 s (2738/2889 SQL), HTTP 200. Quatre tests conversations.test_read_performance rapportés OK (0,901 s). Dot a ensuite annoncé au SHA b3eea84f des mesures isolées SQLite/PostgreSQL : 880→12 requêtes sur 30 conversations, Now 52→34, 8 tests réussis, aucune migration. Ces mesures ne sont pas directement comparables aux mesures sur la base existante. La liste mobile a finalement été observée fonctionnelle à 17h58. A-06 et MSG-01/04 : amélioration constatée, ne pas réouvrir le même chantier sans régression mesurée ; recette froid/chaud, réel volume et permissions encore nécessaires. Aucune nouvelle mesure réalisée par le présent commit.

### 29.2 Conversations — observations consolidées

Les références CONV-01 à 21 des échanges antérieurs ne sont pas toutes récupérables mot pour mot ; les manifestations disponibles sont regroupées ci-dessous sans inventer leurs identifiants individuels. CONV-22 à 59 sont conservées. MSG-01 à 07 restent les références historiques de l'incident initial ; ne pas additionner les manifestations comme des bugs indépendants.

| Réf. | Symptôme / attendu | Nature | État / priorité |
|---|---|---|---|
| CONV-A | Liste mobile fonctionne après optimisation ; densité faible, dates tronquées, « 1 non lus », icônes peu explicites ; compacter et localiser. | UI M PERF | O/R P2 |
| CONV-B | Pas d'entrée visible pour nouvelle conversation en Flutter et Web ; bouton flottant mobile/Web mobile, action adaptée desktop, réutiliser moteur direct et autorisations existantes. | UX F M W A | O/V P1 |
| CONV-C | Web page Conversations et panneau flottant Discussions redondants ; supprimer doublon dans la page dédiée, garder accès ailleurs. Recherche beta_alain sans résultat : distinguer recherche de conversations et destinataires. | UX UI W A | O/V P1 |
| CONV-D | Filtre À traiter vide malgré non-lus ailleurs ; non-lu n'est pas action requise. Vérifier sémantique, corpus complet et vrai vide. | UX A F | O/V P1 |
| CONV-E | Points structurés, réponses, regroupement des Points traités et ouverture Discussion observés ; conserver structure, compacter cartes, dates et menus. | UX UI M | O P2 |
| CONV-F | Discussion en modale, recherche permanente, reçu de lecture accessible par œil ; réduire encombrement et distinguer préférence de lecture, accusé métier et confirmation. | UX UI M S | O/V P2 |
| CONV-G | Zone de rédaction étroite, actions média/mention/lien dispersées ; mutualiser gestes et composants sans fusionner Point structuré et message libre. | UX UI M W | O P1 |
| CONV-22 | Envoi photo/vocal/PDF passe par formulaire de légende ; conserver possibilité facultative sans imposer rédaction ou fenêtre supplémentaire. | UX M W | O P1 |
| CONV-23 | Noms techniques de photos/vocaux visibles ; garder noms fonctionnels des documents. | UI M W | O P2 |
| CONV-24 | Bouton Envoyer partiellement coupé par clavier de légende ; scroll/insets/accessibilité. | UI M | O P1 |
| CONV-25 | « Lecture non confirmée » en rouge récurrent ; réconciliation silencieuse si reçu automatique, distinguer confirmation métier obligatoire. | L UX A M | O/V P1 |
| CONV-26 | Menu vertical des actions et six emojis trop long ; réactions compactes, appui long et actions permises. | UX UI M | O P2 |
| CONV-27 | Réaction occupe une ligne entière ; pastille compacte liée au message. | UI M | O P2 |
| CONV-28 | Images verticales dans grand rectangle blanc ; proportions utiles et ouverture plein écran à vérifier. | UI M W | O P2 |
| CONV-29 | Note vocale grand bouton puis lecteur changeant la mise en page ; composant stable, durée si connue, pas de téléchargement répété. | UX UI M L | O P2 |
| CONV-30 | Confirmer cycle d'envoi/réconciliation des médias et messages, interruption, reprise, conservation et absence de doublons. | L A B M | V P1 |
| CONV-31 | Demande explicite : saisir @ dans le texte déclenche suggestions, insertion de mention liée à l'identité Profile ; aucune permission implicite. | UX F M W A S | O/P P1 |
| CONV-32 | Sélecteur de mentions sans recherche ni avatars ; noms proches à distinguer, vérifier périmètre admissible et éventuelle redondance. | UX UI A S | O/V P1 |
| CONV-33 | Discussion vide pendant saisie clavier ; examiner modale, reconstruction, scroll, rafraîchissement ; préserver contenu. | M UI L | O P1 |
| CONV-34 | Recherche « pour » trouve une légende isolée au-dessus de messages sans rapport ; accéder au message original dans son contexte, navigation des résultats. | UX UI M A | O P1 |
| CONV-35 | « Résultats actualisés » inutile ; afficher résultat utile, pas état technique. | UX L M | O P2 |
| CONV-36 | Photo confirmée d'abord blanche puis visible ; préserver aperçu local, droits, miniature et réconciliation ; cause non établie. | L M A | O P1 |
| CONV-37 | Nom fonctionnel PDF perdu dans partage Android ; préserver nom lors de partage/download. | M UI | O P2 |
| CONV-38 | Lecteur PDF retour + croix ; vérifier destinations puis supprimer redondance, mutualiser lecteur. | UX M | O P2 |
| CONV-39 | Contribution vocale puis images remontent dans Point Échange ; vérifier règle de sélection/synthèse, ne pas reproduire toute Discussion. | A UX B | O/V P1 |
| CONV-40 | Auteur affiché par username technique plutôt que nom/avatar disponible. | UI A M | O P2 |
| CONV-41 | Demande explicite : accès direct aux échanges libres sans retrouver Point d'origine ; liste/onglet ou autre accès contextuel, plusieurs échanges conservés. | UX F M W A | O/P P1 |
| CONV-42 | Demande : action attendue, contexte et légende, trois champs ; conserver sémantique distincte, dévoiler facultatifs au besoin. | UX M W | O/P P1 |
| CONV-43 | Même message en attente puis confirmé change couleur, taille et alignement ; garder identité visuelle stable. | UI L M | O P1 |
| CONV-44 | Auteur peut répondre à ses propres questions ; potentiellement légitime si destinataire, vérifier droits et effet de « Je m'en charge » sans Assignment implicite. | F B S A | V P1 |
| CONV-45 | Vocabulaire administratif, notamment action attendue/contribution/légende ; rendre naturel sans effacer concepts. | UX UI | O P2 |
| CONV-46 | Menu contextuel même double flèche pour actualiser, sourdine, enregistrer, archiver, masquer ; icônes sémantiques et libellés cohérents. | UI UX M W | O P2 |
| CONV-47 | « Quitter ma participation » à rectifier ; accès dérivé : ne pas quitter Groupe/Activity ou perdre mandat implicitement. | UX F B S | O/V P1 |
| CONV-48 | Diagnostic rectifié : invitation et retrait visibles sur autre Conversation ; absence dans Groupe probablement liée aux droits. Vérifier ajout direct, invitation, refus, retrait, accès dérivé ; ne pas recréer service. | F S A M W | O/V P1 |
| CONV-49 | Mode mixte, accès dérivé, historique, état consultables ; vérifier possibilités de modification réellement autorisées, préserver historique et Points. | F S A M W | O/V P1 |
| CONV-50 | Modifier identité (nom, photo, description) non visible ; vérifier permissions et owner ; ne pas renommer Groupe lié implicitement. | F UX A S | O/V P1 |
| CONV-51 | Nom du Groupe répété plusieurs fois dans détails ; réduire redondance. | UI | O P2 |
| CONV-52 | « Voir l'objet » remplacer par libellé du contexte réel, ex. Voir le groupe. | UX | O P2 |
| CONV-53 | « Accès dérivé », « Historique du contexte » trop techniques ; expliquer conséquence si nécessaire. | UX | O P2 |
| CONV-54 | Retrouver un Point : titres et explications superflus, filtres encombrants ; préserver recherche et historique. | UX UI | O P2 |
| CONV-55 | « 1 membres » ; corriger accord. | UI | O P3 |
| CONV-56 | Après invitation à 18h34 écran rouge framework.dart:6281 _dependents.isEmpty ; rapprocher REV-042.01–02, ne pas présumer même cause. Vérifier stack et si invitation enregistrée avant crash, éviter doublon. | M L A | O P0 |
| CONV-57 | Sélecteur Type avec seul Profil ; champ unifié nom/identifiant, afficher type du résultat parmi seuls types autorisés ; Espace/Groupe à vérifier, aucun accès collectif implicite. | UX F A S | O/P P2 |
| CONV-58 | Invitation : textes username/slug trop techniques ; conserver nom, identifiant et type après sélection. | UX UI | O P2 |
| CONV-59 | Bouton recouvre résultats avec clavier, actif sur texte partiel ; destinataire exact ou sélection, validation serveur et saisie préservée. | UX UI M A S | O/V P1 |

Acquis : messages libres, vocal enregistré et joué, photo avec/sans légende, PDF envoyé et ouvert, partage Android ouvert, réactions, mention sélectionnée, recherche de légende, Points Demande/Question et réponse, Oui/Non, plusieurs Échanges, transition attente→confirmé, galerie des médias, détails et paramètres personnels, accès au Groupe et invitation visible selon contexte. Réception distante, acceptation, droits, persistance et révocation non certifiés. Les images cassées et le bool/double de facturation renvoient à CONV-36 et ABO-01/02, pas à de nouveaux bugs autonomes.

Décisions de produit exprimées : conserver la distinction Conversation structurée / Discussions libres et permettre plusieurs Échanges ; simplicité par défaut, richesse facultative ; ne pas supprimer les champs ayant des fonctions métier distinctes, réduire friction. Accès direct aux Échanges et mentions déclenchées par @. Les maquettes et libellés proposés ne sont pas des contrats gelés.

### 29.3 Now et En cours

Relire le contrat maître des surfaces personnelles et Now : projection minimale mais suffisante de l'attention actuelle, premier plan, champ proche, arrière-plan surveillé et calme. Une démarche inachevée n'est pas automatiquement pertinente ; une situation peut aider à agir, décider, préparer, attendre ou comprendre. Ne pas plafonner arbitrairement pour masquer une faiblesse de sélection. Pertinence avancée reportée, distinguer présentation et admission métier.

| Réf. | Symptôme / attendu | Nature | État / priorité |
|---|---|---|---|
| NOW-01 | Cartes trop longues, hiérarchie essentielle à reconstruire. | UI UX | O P1 |
| NOW-02 | Même dépendance expliquée plusieurs fois, boutons répètent titres. | UI A | O P1 |
| NOW-03 | Titres volumineux, densité faible. | UI | O P2 |
| NOW-04 | Noms de démarches tronqués dans boutons. | UI | O P2 |
| NOW-05 | « La démarche doit être complétée » générique ; préciser suite utile seulement si établie. | UX A | O P1 |
| NOW-06 | Situations de nature différente visuellement indistinctes. | UI UX | O P1 |
| NOW-07 | Espace vertical excessif ; détails à la demande. | UI | O P2 |
| NOW-08 | Action principale peu précise ; action owner réelle, pas de faux bouton. | UX F A | O P1 |
| NOW-09 | Dépendances démo humainement peu plausibles ; vérifier données et projection. | D A | V P1 |
| NOW-10 | Risque de liste exhaustive des démarches inachevées, confusion avec En cours. | F A I | O/V P1 |
| NOW-11 | Vérifier composition des niveaux d'attention contractuels, pas nécessairement rubriques permanentes. | F A UX | V P1 |
| NOW-14 | Recherche contextuelle dans Now, corpus autorisé acquis puis complément serveur selon besoin. | UX F M W A | O/P P1 |
| NOW-15 | Filtres utiles selon situations réellement projetées ; préserver sélection et retour. | UX F | O/P P1 |
| NOW-16 | Sélection/classement par pertinence à reprendre selon chantier intelligence reporté ; pas de scoring inventé client. | I A B | V P1 |
| ENC-01 | Recherche contextuelle dans En cours. | UX F M W A | O/P P1 |
| ENC-02 | Filtres contextuels, état de tri/position conservés. | UX F | O/P P1 |

NOW-12 et NOW-13 réservées historiquement aux sujets Jour J/Live : exclues de cette campagne, non comptées et non ouvertes. Pas de diagnostic ni correction de ces sujets ici.

### 29.4 Règles de traitement ultérieur

Prioriser les blocages runtime et les permissions, puis les écarts métier/projection et continuité, puis présentation. Pour chaque entrée : reproduire avec rôle, SHA/build, contexte, résultat attendu, statut HTTP ou preuve si utile ; identifier propriétaire et couche réelle, relier aux IDs historiques sans doublon. Web mobile et desktop à qualifier séparément, pas de conclusion de parité. Une absence de bouton liée à un refus légitime n'est pas un manque fonctionnel. Ne pas modifier code, migrations, CI, données, déploiement ni main dans cette collecte.

Clôture : v3 conservée intégralement ; complément issu des échanges accessibles après 15h36, sans prétendre reconstituer mot pour mot les passages non disponibles. Aucun test nouveau exécuté. Publication documentaire seule dans la branche #522.


## 30. Modernisation Now Profile/Space — 31 décembre 2026

[Bilan de réalisation, réconciliation et qualification](NOW-MODERNISATION-2026-12-31.md). NOW-01–08 : composition et actions corrigées/raccordées, Web/Flutter rendus et testés sur données synthétiques ; recette réelle à refaire. NOW-09 : causes déterministes de temporalité, admission Jour J, réception vs confirmation traitées et testées ; quatre enregistrements de la base Samsung non inspectés. NOW-10/11 : attention owner préservée, plafond de trois attentes supprimé, saturation propriétaire signalée honnêtement, faux calme reproduit et corrigé ; exhaustivité et pertinence avancées non revendiquées. NOW-14/15 : recherche et filtrage contextuels et retour sur média/profondeur requalifiés, limites de couverture explicites ; persistance Web complète et campagne physique à poursuivre. NOW-16 reste reporté. NOW-12/13 et ENC gardent leurs mandats distincts. A-06 : contenu local/absence contrôlés sans succès fictif ; actualisation et Samsung réels restent à qualifier. Voir preuves et critères précis plutôt que considérer ce registre comme recette de production.
