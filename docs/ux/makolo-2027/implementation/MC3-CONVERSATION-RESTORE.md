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

## Réception effective — PostgreSQL natif

Exécution sur le SHA code exact `3f49a28f76e60f591abbf2c5bcb791234ea662ed`, PostgreSQL local 16.16, base de test synthétique fraîche, avec la classe ci-dessus. Le résultat communiqué par le coordinateur après exécution effective est **1/1 PASS**, zéro test ignoré, zéro erreur, code de sortie 0. Durée du corps de test : **22,059 s**. Deux références manifestées et effectivement vérifiées avant et après restauration : **2/2**, aucune omission dans cette fixture. Les deux voies owner (download et inline), les droits légitimes, le refus après départ, la visibilité restreinte de la réponse, les états de participation, les relations exactes, les octets et métadonnées sont couverts par les assertions exécutées. Les réponses HTTP 404 observées sont attendues pour les acteurs refusés ; un avertissement de répertoire statique absent ne compromet pas ce contrôle. Arrêt du serveur local confirmé.

| Élément | Mesure / empreinte |
|---|---|
| Archive PostgreSQL custom | 2 083 250 octets |
| SHA256 archive | `01974ec64c2e6c86e99df545c4bb7c941258465fb0a66439924c1533ecc0f52e` |
| SHA256 log d'exécution | `86d3b7b2dadeb6ee8d20ad2f6675870fbe57c551a1b7359d7d83f6292a95ba6c` |
| Âge du point quiescent au début de la restauration | 0,297 s |
| Restauration → contrôles terminés | 15,990 s |

Les empreintes correspondent aux artefacts synthétiques du coordinateur ; le présent addendum ne reproduit ni les fichiers ni le dump et ne constitue pas une nouvelle exécution. Les deux nouvelles références appartiennent au même store `private_media` que le premier exercice mais à un owner distinct. Bilan cumulé des trois exercices **distincts** : 5 Personal Assets/Preparation + 3 Presentation + 2 Conversation = **10/10 références testées**. Ce ne sont pas dix références d'une seule sauvegarde ni une preuve de couverture exhaustive de l'installation. Les limites du paragraphe précédent restent intégralement applicables ; les obligations de restauration représentative, cohérence sous charge, outbox/leases, hors hôte, rollback et objectifs RPO/RTO ne sont pas levées. Aucune donnée réelle ni ref modifiée.
