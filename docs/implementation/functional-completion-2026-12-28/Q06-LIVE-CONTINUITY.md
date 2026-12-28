# Q06 — Jour J, Live, Scanner et continuité

Base d'exécution applicative : `2683041703637dc749edd0ce3e0a8f563e3ad02f` (PR #522 ; la qualification documentaire sur la branche est `ad19cfb84b37e9c06347debcff701cabf4d5a98a`). Aucun changement de production, d'intelligence ou de schéma métier dans ce lot. Aucune migration destructive.

## Registre de traitement des constats

| Constat | Contrat et correction | État |
|---|---|---|
| Q01 / R14 / MOB-17 | Deux littéraux Dart invalides dans Jour J et Space Occurrence ; correction et format canonique de l'unique divergence préexistante du renderer. | Syntaxe/format qualifiés ; compilation Flutter non réalisée. |
| R09 / MOB-10 | Contrat Live facultatif : le lien Web Démarche → Live est désormais conditionné à la publication explicite et à la fenêtre active. Une personne également organisatrice conserve sa projection personnelle dans sa démarche ; les responsabilités légitimes coexistent sur Jour J/Live. | Django, API, rendu templates vérifiés. |
| R09 / MOB-10 | Jour J utilise les informations déjà fournies par le propriétaire : date/heure prévues, heure à confirmer quand absente, destination et consignes d'accès. L'outil Scanner est relié dans les actions principales lorsque sa capacité est présente. Historique accessible après annulation ou fin. | Web et API vérifiés ; Flutter implémenté, exécution restante. |
| R09 / MOB-10 | Un Access encore valide ne permet pas un nouveau contrôle sur une Occurrence annulée ni la restitution du QR individuel. Le service Access enregistre le refus d'un droit identifié sans annuler lui-même le droit ou réécrire les utilisations historiques. Scanner ne propose plus ce contrôle lorsque l'annulation est connue. | Contrôles HTTP/DB répétés sur SQLite et PostgreSQL ; concurrence simultanée multiclient non éprouvée. |
| R09 / MOB-10 | Un code non reconnu mais syntaxiquement valide reçoit une décision métier `accepted=false, invalid_credential`, HTTP 200, sans fuite ni usage fictif ; une requête structurellement invalide reste HTTP 400. | Tests renforcés exécutés sur les deux moteurs. |
| R09 / MOB-10 | Scanner mobile revalide son contexte et compare l'époque de la demande **avant** tout POST : une réponse de contrôle d'autorité retardée ne peut pas déclencher un autre contexte. Aucun effacement d'un contrôleur déjà fermé/renouvelé ; caméra uniquement sur autorisation. | Code et régression widget ajoutés, format qualifié ; pas de recette sur appareil. |
| R09 / R10 / MOB-15 | En cours conserve une observation acquise lors d'un timeout, distingue vide confirmé / ancien vide à vérifier, efface immédiatement l'affichage devant une révocation propriétaire et change la clé de flux à la nouvelle portée. | Flutter implémenté, test widget de régression non exécuté. |
| R10 / MOB-15 | Liste de demandes bénéficiaires Space : lecture explicite du statut Sync enregistré (même si le refresh n'a pas levé d'exception), pagination contrôlée dans sa portée, pas de message réseau répétitif en présence de données lisibles. Les erreurs explicites de pagination restent visibles. | Flutter implémenté, qualification d'exécution restante. |
| R10 / MOB-14, MOB-15 | Discussion : séparation échec de lecture automatique / résultat d'action, refus propriétaire masque messages et recherche ; ne pas effacer le message d'envoi lors d'un simple refresh. Historique conserve la lecture connue sans bannière d'échec automatique, laisse les erreurs d'une recherche/pagination explicite. | Flutter implémenté, tests historiques et widget supplémentaire non exécutés. |
| R10 / MOB-12, MOB-15 | Pièces de démarche : conserver fichier et message de résultat propriétaire malgré le refresh ; scope/époque contrôlés avant upload, téléchargement privé et nettoyage local ; anciennes réponses ne modifient pas une autre démarche. L'owner possède déjà le replay exact par titre/contenu/version, et refuse des octets différents. | Flutter implémenté, test widget d'indisponibilité/refus non exécuté. |
| R10 / MOB-16 | Les registres d'interopérabilité existants, les droits Live et la minimisation des données ont été rééprouvés par les tests. Aucun fournisseur externe réel, clé, push natif ou appel payant. | Tests Django réels ; intégrations externes non revendiquées. |
| R09 / MOB-11 | Pas de nouvelle délégation hors-ligne : l'absence de réponse ne devient jamais une autorisation scanner. Les contrats Offline Action Pack, Sync et outbox restent intacts. | Portée conditionnelle : contrôle natif/offline réel restant. |

Le droit d'accès et l'occurrence sont distincts. La correction de l'annulation ne crée donc pas une nouvelle politique de remboursement, de transfert ou d'extinction définitive d'un droit. La vérification d'annulation est faite dans la validation canonique avec verrouillage de l'Occurrence en plus du verrou Access ; le coût de contention de scans simultanés sur une même Occurrence devra être qualifié. La répétition d'une référence technique retourne l'utilisation historique canonique (elle ne crée pas une nouvelle admission).

## Exécutions

### Suite backend

91 scénarios qualifiés deux fois dans des environnements privés synthétiques :

- SQLite : 91/91, 13,464 s. Copie isolée par l'API backup SQLite de la base de recette précédente (migrations déjà faites, aucune donnée réelle), classes Django TestCase et rollback ; setup du test environment Django avant exécution unittest. Ce n'est pas un fresh install sur SQLite.
- PostgreSQL 16.2 : 91/91, 29,440 s après migrations. Cluster local distinct, authentification locale de test, aucun réseau de production. Le premier essai a échoué sur l'extension `pg_trgm` manquante ; reprise avec le même moteur PostgreSQL 16.2 complété par l'extension réelle, compilée par l'agent Q01. Aucune migration ignorée ni remplacée. System check sans erreur. L'exécution vérifie les services et les réponses (y compris pages HTML Django) sur ce moteur ; elle ne certifie pas des races multiclients non exécutées.

Labels exacts :

```
scanner.test_occurrence_control_l5
core.test_z6_access_api
core.test_m8c_journey_occurrence_action
operations.test_occurrence_experience
operations.test_occurrence_experience_live_optin
operations.test_o4_occurrence_live_api
core.test_z6_day_of_api
core.test_z6_makolo_live_contract
interoperability.test_c7_live_authority
interoperability.test_c8_owner_response_privacy
interoperability.test_z16_api
```

Les anciennes assertions M8C de libellés supprimés et d'ouverture automatique de Live ont été remplacées par des assertions sur les états propriétaires, l'action et le lien réellement disponibles, la sécurité et la fenêtre temporelle. L'inspecteur d'autorisations des insights est mocké avec le même ensemble de droits que les autres collaborateurs dans le test pur (suite distincte propriétaire sans mock pour l'API). La date d'expiration du credential hors ligne est comparée comme **instant** avec timezone, pas comme chaîne : l'heure UTC et l'heure CAT équivalentes doivent être acceptées, jamais une expiration différente.

Le premier essai SQLite sans le mode `DJANGO_ENV=test` avait 16 erreurs (9 templates avec collectstatic absent, 7 doubles de test incomplets). Ce n'est pas la mesure finale. Un deuxième contrôle isolé avait 52/53 à cause de la comparaison textuelle des fuseaux ; l'assertion mûre est validée dans la suite finale 91/91. L'historique n'est pas présenté comme réussite.

### Flutter

SDK Dart exact 3.13.3 récupéré lors de la qualification précédente ; scripts du dépôt :

```bash
cd mobile
DART_BIN=/chemin/local/dart CI=true DART_SUPPRESS_ANALYTICS=true bash tool/dart_format.sh write
DART_BIN=/chemin/local/dart CI=true DART_SUPPRESS_ANALYTICS=true bash tool/dart_format.sh check
```

663 fichiers parsés et zéro changement au dernier contrôle. Avertissements de résolution de `flutter_lints` : les packages applicatifs ne sont pas installés, le bootstrap Flutter antérieur n'a pas abouti. Le formatage réel n'est ni Flutter analyze, ni test widget, ni build Android. Les tests ajoutés (course de contexte Scanner, données/autorité En cours, date inconnue, historique et pièces privées) sont fournis pour les exécutions natives ultérieures. Aucune capture graphique prétendue.

## Reliquats véritables

- Exécuter Flutter analyze, widget tests et build Android, la continuité local-first en situation réelle (mode avion, reconnexion, interruptions, revocations, isolation entre comptes), la caméra Scanner, la galerie/les fichiers privés et le contrôle des preuves sur appareil.
- Tester concurrence réelle de plusieurs contrôleurs et annulation concurrente, puis contention sous charge. Qualifier la recette visuelle et l'accessibilité Web, non couvertes par Django Client.
- Push, OAuth, PSP et fournisseurs éventuels non testés sur leurs environnements réels. Les mécanismes d'intelligence et leurs intégrations sont volontairement reportés ; ils ne constituent pas un reliquat bloquant de la phase fonctionnelle.
- Les surfaces Jour J et Live spécialisées étaient déjà présentes ; la recette de toutes les actions opérateur et de tous les contexts/fenêtres n'est pas déduite du succès de cette suite. Les futurs dispositifs offline ne sont pas activés en l'absence de délégation propriétaire.

Ce lot ne revendique pas la qualification intégrale de Flutter, l'ouverture universelle de toutes les surfaces ni la préparation de l'ensemble du produit à la production.
