# Q08 / Moi — Reprise et séparation des projections du Passeport

Base `80346fb` (palier 06). Contrats : Moi/Identité/Capital personnel (08-10), `profile-passport-visibility.md`, projection native `personal.me.passport`. Aucun changement des règles de divulgation, du backend, des documents émis ou des permissions. Aucune donnée réelle.

## Qualification des deux échecs

- **Défaut produit** : lors d'un retry hors connexion, la Future de `_load` pouvait échouer dans une microtâche avant l'abonnement de FutureBuilder au prochain rendu. Le statut Offline remontait comme exception non gérée. L'observation immédiate conserve la Future d'origine, sans transformer son échec en succès. La vue présente toujours l'indisponibilité vraie, le geste Réessayer et la sélection des variantes. Le test vérifie également la répétition du geste et le passage Public hors connexion.
- **Défaut de sélecteur du test, non du produit** : la commande de partage ouvre une feuille modale Material, non une page Cupertino. `pageBack()` cherchait un `CupertinoNavigationBarBackButton` inexistant. Le test ferme la feuille par le geste utilisateur sur la barrière modale, vérifie la disparition des commandes, puis accède séparément aux versions datées. Les quatre actions et leurs assertions demeurent inchangées.

## Continuité et refus pendant la reprise

Une autre cause réelle a été isolée dans le même mécanisme : le refresh détaché d'une composition locale pouvait recevoir 403/404 et effacer le cache, mais FutureBuilder conservait le dernier snapshot réussi. La lecture désormais refuse également ce snapshot après décision propriétaire terminale (401/403/404). Le cache Drift exact est retiré, l'export/partage désactivé, l'ancienne photo masquée. L'erreur de transport conserve une composition encore autorisée ; aucun export ne se déduit du cache. Un changement local de variante ne neutralise pas le refus d'une lecture propriétaire complète toujours courante ; une nouvelle lecture propriétaire ou un autre Profile invalide les anciennes décisions. Le transport GET est lié au Profile exact lorsque son store est disponible. Les callbacks d'avatar et de lecture sont bornés au contexte initial, et la clé FutureBuilder distingue le Profile et l'API même si le nom de variante n'a pas changé. Les exclusions personnalisées ne sont pas transportées vers un autre Profile.

Le déni en mémoire reste effectif même si l'I/O de suppression échoue. La qualification ne simule pas un échec matériel persistant du disque, ni sa récupération après redémarrage. Elle ne certifie pas toutes les actions modales externes de partage déjà existantes sur appareil.

## Tests effectivement exécutés

- `me_passport_history_test.dart` : 11/11 réussis, deux nouveaux tests Drift/Flutter sur retrait par 403 après passage Public, puis isolation pendant changement de Profile avec réponse précédente retardée. Les deux scénarios en échec passent. Deux exécutions ciblées concordantes.
- `dart analyze` sur écran et tests : aucune issue ; formatage canonique 676 fichiers, 0 divergence au contrôle. SDK Flutter 3.47.3 / Dart 3.13.3 ; pub get offline, fichiers générés existants réutilisés.
- Suite élargie history, custom exclusions, stage3, secondary offline : preuves d'exécution séparées. Aucun appareil Android physique ni fournisseur externe.

### Qualification élargie et correctif associé

`me_secondary_offline_test.dart` exposait deux écarts antérieurs : fixture de projection sans `composition.schema_version=1` (le code mûr ne réutilise pas un ancien cache ne portant pas le contrat de divulgation), et sélecteur PDF historique. Fixture alignée au contrat, champs privés/titres et assertions de non-export inchangés. Ce contrôle a mis en évidence un autre défaut produit réel : callback `setState(() => _future = Future.value(...))` retournant la Future à Flutter. Les callbacks de refresh assignent maintenant dans un bloc synchrone, donc aucune remontée d'exception secondaire. Les erreurs de stockage de la photo optionnelle (y compris chemin local inaccessible) restent séparées de la projection. Sur refus owner, le code retire aussi la photo par le helper ProfilePaths existant, sans nouveau mécanisme de stockage. Résultat quatre suites après corrections : 24/24 réussies (`regression-final.log`). La dernière passe ciblée requalifie les deux suites affectées par la robustesse photo ; aucune certification sur appareil.
