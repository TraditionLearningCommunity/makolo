# Now — acquisition progressive Flutter (lots C/E) — candidat

Base exacte b821f1ae7e52d0dfd944b767f5529895d76f4c4f. Le mandat du 31 décembre remplace la simple pagination du lot de situations déjà sélectionnées. Le client conserve le contrat continuation state/token et coverage_state, sans inventer l'autorité.

## Causes vérifiées

- L'ancien NowScreen refusait une réponse vide avec more, perdait une fin acquise sans lignes, n'intégrait pas la couverture des pages, et Space ne possédait aucun raccordement de continuation. L'ancien selector interprétait cursor absent comme fin.
- La page vide partielle rendait inaccessible la continuation; le filtre ne portait que sur les lignes chargées; la flèche de propriétaire seule créait une ligne redondante; l'icône d'approfondissement ressemblait à celle du média.

## Réalisation

- Un seul NowPagedProjection sert Profile et Space, s'appuie sur les stores existants. Route collective issue de la source du repository (scope et responsabilité conservés). Les pages ne sont acceptées que dans le scope exact de la racine, avec profil attendu sur la requête. Reconnaît page vide avec token progressif; fusion par identité stable avec priorité à la version propriétaire plus récente; conservation du curseur même si page sans ligne. Le cache de continuation reste cloisonné par Profile et clé de projection/Space/resp., réception exacte de la racine uniquement (nouveau token non déterministe signale une nouvelle traversée). Les erreurs réseau laissent les lignes retenues; refus d'accès localement visible, cursor rejeté demande une nouvelle racine et n'est pas renvoyé. Un changement de scope ignore la réponse en vol. Aucune autorité calculée.
- Fin uniquement si coverage_state=complete et continuation=end explicites et état non bloquant/expiré. Cursor absent = inconnu. Recherche sur les situations acquises, possibilité explicite de poursuivre; bouton accessible même pour une liste courte sans défilement; aucune annonce de calme pour page partielle. La fin n'indique pas la clôture des démarches. Les anciennes situations de calme explicitement attestées sans contrat C0 sont conservées.
- Pictogramme d'approfondissement distinct de l'ouverture média; les handoffs génériques deviennent une commande « Ouvrir » plutôt qu'une flèche isolée; aucun changement de confirmation/action métier. Raccordement PaymentObligation à la route propriétaire existante. Les profondeurs riches restent disponibles et la réduction supplémentaire de répétition doit être vérifiée visuellement.

## Vérifications

Nouveaux tests préparés : Profile/Space page vide partielle, interruption/réessai, identité unique, couverture complète, reprise de la surface avec overlay, révocation, route PaymentObligation. Le test de selector historique attend désormais unknown pour cursor null (nouvel invariant explicite); aucun autre contrôle n'a été désactivé. Les données de ces tests sont synthétiques (pas le corpus enrichi serveur).

L'environnement Flutter précédemment installé n'existe plus après réinitialisation du cloud. La copie root de base est lisible mais mon environnement est read-only. Analyse/format Dart, compilation, tests Flutter, captures, recette Android/Samsung non exécutés sur ce candidat. Ces éléments sont des portes obligatoires avant intégration et doivent être faits sur la base consolidée. Le replay précédent 116/116 et les 1686 tests CI ne constituent pas la qualification du nouveau patch.

### Durcissement après coordination Lot B

Le curseur chiffré est non déterministe et la traversée relit les faits vivants : une nouvelle réception de racine ne réutilise jamais les anciennes pages sur la seule égalité d'identités. Un refus propriétaire 403/404 est raccordé à revoke(source, code) du SyncEngine existant, avec source Profile/Space exacte; en absence de sync, seul le snapshot dérivé de cette racine est retiré. Le test ajouté vérifie le retrait local, le rejet d'une réponse arrivée après changement d'Espace et l'absence de fausse fin. Un payload malformé ne peut attester l'exhaustivité. La remise en route et le revirement de l'autorité restent conditionnés à une nouvelle racine propriétaire.

### Raccordement du nouveau producteur Recognition collectif (Lot A)

Le handoff space_recognition vers la route existante /appuis n'est résolu que si l'identifiant collectif correspond à l'Espace courant. Le callback du shell recontrôle le contexte et le Profile juste avant la navigation. MeSupportScreen reste propriétaire de sa lecture et de ses actions; aucun raccourci mutationnel n'est introduit. Test de résolution positive/négative préparé.

### Refus du curseur après changement d'autorité (Lot B successor)

Un HTTP 400/409/410 sur la continuation ne signifie pas automatiquement la perte complète de l'Espace. Le curseur peut expirer ou être rejeté après modification des permissions. Le client retire toutefois immédiatement toutes les lignes de l'ancien parcours et la racine retenue, invalide atomiquement la source exacte via le SyncEngine existant, et impose une actualisation volontaire de la racine. Aucun envoi automatique du même curseur, aucune annonce de calme. Les 403/404 restent des refus explicites gérés par revoke, les pannes réseau ordinaires conservent les faits retenus. Test préparé : ancienne racine + ancienne page visibles, 400 suivant, plus aucun ancien contenu, aucun retry automatique, action d'actualisation explicite. Non exécuté au moment du commit.

### Borne d'exhaustivité et compatibilité serveur

Le footer « Vous avez tout vu. » requiert maintenant coverage_scope.kind=owner_traversal, started_at fourni, coverage_state=complete et continuation=end. La couverture de l'ancien serveur, sans ce marqueur, reste lisible mais n'établit pas la fin de champ. Sur une racine portant le marqueur, chaque page doit porter la même identité temporelle du parcours; une page d'un autre parcours est refusée, y compris pour un overlay restauré. Les tests synthétiques de couverture portent le marqueur, et deux tests préparés refusent la fin ancienne et une page de parcours différent. Le calme propriétaire explicitement établi demeure distinct de cette fin.

## Rejeu intégrateur Flutter

SDK officiel Flutter 3.47.3 / Dart 3.13.3, empreinte de l'archive officielle
vérifiée, résolution des dépendances sur le lockfile existant, génération
normale build_runner exécutée. Formatage effectué avec le script du dépôt ;
sept remarques de style sur les blocs conditionnels ont été corrigées, sans
changement de leurs conditions. Analyse Flutter intégrale : **aucune anomalie**.
Suite ciblée Now, galerie, media, N2, Space, actions propriétaires et acquisition
progressive : **124/124 tests réussis**, 101 secondes, aucun échec. La recette
Samsung et la qualification complète Mobile CI du candidat publié sont
distinctes. Aucune distribution externe.
