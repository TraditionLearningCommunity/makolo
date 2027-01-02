# Découvrir — ressources de la variante, filtrage avant hydratation

Base `c3618a4ca8f3113c306995526efcd4940498daf7`, blob de composition de référence `0e3d8fd555655e3d96c3f78289e9b67af9b45fa2` vérifié localement contre GitHub.

## Écart mesuré

Le sélecteur `_activity_resource_previews` chargeait toutes les ressources PUBLIC publiées des activités candidates, puis écartait les ressources propres à des occurrences hors du périmètre présenté. Le nouveau filtre SQL applique la même règle préalable : ressource commune à l'activité ou paire activité/occurrence explicitement comprise dans la sélection existante. Il conserve le contrôle Python par ressource, la décision canonique de Preparation, le contrôle Group, l'ordre, les limites d'extraits et tous les liens. Un appel sans scope ne change pas. Aucun plafond supplémentaire de ressources.

## Protocole et résultats

Fixture synthétique : une Activity publique, propriétaire public et searchable, deux occurrences, une ressource commune, une de l'occurrence sélectionnée, une participante privée et une de l'autre occurrence. Ajout de 100 ressources texte de cette autre occurrence. Exécution du véritable helper de composition et des requêtes propriétaires, instrumentation `from_db` qui délègue au vrai modèle (compte instances hydratées), `connection.execute_wrapper` (compte toutes les SQL). Contrôle des deux identités exactes, égalité intégrale des dictionnaires entre volumes, et catalogue non scoped à 103 identités publiques. Aucun mock des permissions.

| Moteur / version | Ressources supplémentaires d'une autre variante | Instances ORM | SQL | Temps (ms) |
|---|---:|---:|---:|---:|
| SQLite référence | 0 | 3 | 4 | 370.50 |
| SQLite référence | 100 | 103 | 4 | 31.24 |
| SQLite candidat | 0 | 2 | 4 | 953.33 |
| SQLite candidat | 100 | 2 | 4 | 14.32 |
| PostgreSQL 16.2 candidat | 0 | 2 | 4 | 939.37 |
| PostgreSQL 16.2 candidat | 100 | 2 | 4 | 29.33 |

À 100 ressources hors scope : 103→2, **−98,06% d'instances matérialisées**. Quatre requêtes inchangées; résultat identique pour la variante. Pas de garantie de réduction comparable des lectures physiques SQL, de latence ou de performance utilisateur. Mesures isolées, charge et chauffe variables.

## Tests réels

- SQLite, référence : seul le nouveau budget de matérialisation échoue, après l'égalité fonctionnelle; candidat 8/8 PASS (4.276s).
- PostgreSQL 16.2 : 10/10 PASS (15.920s), dont les deux véritables tests de parcours `MatureDiscoveryAPITests.test_public_resources_are_not_capped_at_six_and_web_discloses_all` et `test_public_resource_metadata_obeys_preparation_owner_gate`. Le serveur local est arrêté.
- Suite documentaire existante : pagination sans suppression de documents, extraits bornés, lecteur intégral, autorité propriétaire réévaluée, URL acceptables, occurrence spécifique.
- Schéma courant ORM et seeds historiques d'autorisation (protocole 03), pas de qualification de toute l'histoire des migrations. Aucune migration, nouvelle architecture, modification d'autorité, donnée réelle, IA, publication de fichier ni déploiement.

```text
python manage.py test discovery.api.test_resource_preview_performance \
  discovery.api.test_resource_previews \
  discovery.api.test_mature_discovery.MatureDiscoveryAPITests.test_public_resources_are_not_capped_at_six_and_web_discloses_all \
  discovery.api.test_mature_discovery.MatureDiscoveryAPITests.test_public_resource_metadata_obeys_preparation_owner_gate
```

Fichiers exacts : `discovery/api/composition.py` (37ddbfde89b78545a9cdd199c9d157ab27cfeea5), `discovery/api/test_resource_preview_performance.py` (e3a9fade98678562a4ac3fd4a3dedab3ed7aa8e4).
