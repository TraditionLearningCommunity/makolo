# MC3 — Qualification de restauration des pièces Conversations

Base exacte : `df23ccc06eb44f7711e40426ff331b3ac00c0b32`. Les preuves déjà obtenues restent inchangées : cinq références Personal Assets/Preparation et trois références Presentation protected/legacy, lors de deux restaurations indépendantes, non d'une sauvegarde intégrale. Le nouveau test n'exécute pas ces deux jeux de données de nouveau.

## Reliquat confirmé et périmètre

`conversations/media_models.py` : ConversationPointAttachment possède son propre lien Point, éventuellement Response, ExchangeEntry ou Option, et son auteur. Le stockage est le PrivateArtifactStorage canonique de `journeys/storage.py` (private_media), déjà exercé pour Personal Assets mais pas pour ces références. `conversations/media_services.py` et `media_views.py` constituent les autorités de création, de lecture et d'affichage inline ; le stockage ne fournit pas de lien public. Une sauvegarde du seul DB ne contient pas les fichiers ; une sauvegarde des octets seule ne constitue pas une restauration des décisions owner.

## Qualification préparée

Une fixture synthétique s'appuie sur le contrat J6 déjà testé dans `conversations/test_j6_media.py`, avec un propriétaire mandaté, trois participants explicites, un tiers, une Question à réponse fichier, sa pièce publiée et une pièce jointe de réponse confidentielle. Le lecteur actif voit le document du Point mais non la réponse d'autrui. Un départ est effectué par le service owner après contrôle réel de l'accès à la pièce du Point et de l'absence d'accès à la réponse privée.

Deux références sont vérifiées avant dump et après restauration par les mêmes contrôles : identité, Point/Conversation/auteur, audience, statut du Point, visibilité et auteur/statut de réponse, état des participations, métadonnées, chemin physique, SHA256, taille, fichier exact. Les deux routes owner téléchargement/inline doivent donner les mêmes octets attendus et headers privés à l'acteur autorisé, refus aux autres acteurs, y compris le participant parti, sans URL de stockage publique ni copie dans MEDIA_ROOT. L'inventaire attendu contient uniquement les deux objets synthétiques. Le lanceur PG existant conserve toutes ses gardes et ajoute ConversationPointAttachment au contrôle de DB synthétique vide. Aucun code runtime, relation ou autorisation métier n'est modifié.

## Exécution et limites

Syntaxe AST des deux sources Python effectivement vérifiée. Runtime PG non exécuté par l'agent (environnement en lecture seule). Rejouer uniquement la nouvelle classe dans le cluster PostgreSQL local jetable, avec les mêmes settings test/loopback et outils natifs déjà qualifiés :

```sh
MAKOLO_MC3_PG_LAB=1 MAKOLO_MC3_SHA=<SHA_exact_du_candidat> python manage.py test core.test_mc3_postgresql_restore.ConversationPostgreSQLRestoreTests
```

Le résultat doit distinguer PASS réel ou blocage, conserver le hash du dump et le temps mesuré. Ni les variantes Exchange/Option, ni tous les codecs, JourneyArtifact, autres propriétaires de fichiers, ni Observer (intelligence hors phase) ne sont qualifiés par ce test. Aucune mise en œuvre de sauvegarde opérationnelle, infrastructure réelle, cohérence DB/store simultanée sous charge, rotation hors site, RPO/RTO contractuels, restauration à un instant arbitraire, ou reprise des sessions/workers n'est démontrée ; les durées du laboratoire ne constituent pas des engagements d'exploitation. Aucune donnée réelle, ref ou production modifiée.
