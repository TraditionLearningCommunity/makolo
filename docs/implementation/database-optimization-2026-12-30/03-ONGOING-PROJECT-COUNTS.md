# En cours — comptage groupé des Dossiers visibles par Projet

Base exacte : `b3eea84f35d6063f817ebd6fa6b950ce1d3f52b4`. Ce palier ne modifie ni le propriétaire des permissions, ni la sélection des Projets, ni le contrat API.

## Constat et modification

La projection `_attach_ongoing_group_context` appelait `visible_dossiers_for_project(...).count()` pour chaque Projet admis, répétant les résolutions d'autorité et les agrégats. Le sélecteur propriétaire `visible_dossier_counts_for_projects` utilise une fois le **même** ensemble de Dossiers calculé par `dossiers_for_profile`, joint uniquement les liens actifs des Projets déjà sélectionnés et groupe le nombre de Dossiers distincts par Projet. Une absence d'agrégat signifie zéro lien visible. Aucun cache global, aucune extension de droits, aucune mutation de données et aucun changement de migration. Le sélecteur détaillé existant reste intact. Permissions et partage restent indépendants de la composition.

## Protocole et résultats

Requête authentifiée réelle Django HTTP `personal-projections:ongoing` (enveloppe native). Corpus synthétique créé par les services propriétaires, rôle plateforme système réellement attribué : 2 puis 10 Projets actifs personnels. Chaque Projet comporte un Dossier personnel visible, un Dossier tiers non visible et un lien personnel retiré. Contrôle par le sélecteur propriétaire historique après mesure, hors coût de mesure. Capture SQL avec `connection.execute_wrapper` (pas de limite de capture); rendu HTTP compris. La référence conserve les fichiers exacts issus du commit de base, dont les optimisations Now et Conversations.

| Moteur / version | Projets | SQL | Temps total (ms) | Octets réponse |
|---|---:|---:|---:|---:|
| SQLite référence | 2 | 38 | 3355.81 | 4589 |
| SQLite référence | 10 | 126 | 2473.13 | 20309 |
| SQLite candidat | 2 | 27 | 1951.62 | 4589 |
| SQLite candidat | 10 | 27 | 338.81 | 20309 |
| PostgreSQL 16.2 candidat | 2 | 27 | 3399.56 | 4589 |
| PostgreSQL 16.2 candidat | 10 | 27 | 1129.51 | 20309 |

Le témoin référence échoue uniquement au nouveau plafond de croissance (126 > 38+2) après vérification de l'équivalence fonctionnelle. Réduction de 78,57% des requêtes à 10 Projets sur SQLite; élimination de la croissance SQL entre les volumes étudiés sur les deux moteurs. Temps à interpréter avec prudence (chauffe/charge de recette, pas de médiane répétée ni de SLA). Taille identique, pas une affirmation d'identité octet à octet entre fixtures générées séparément.

### Qualification exécutée

- SQLite : 12 tests distincts réussis. Suite initiale 11 PASS, 1 erreur de setup statique (manifest WhiteNoise absent); après `collectstatic` (253 copies, 1207 post-traitements), rejeu **uniquement** de ce test : 1 PASS (5.589 s). Aucun test affaibli. Le nouveau test oracle/volume, test de croissance Readiness Dossier, et les 10 tests `core.test_z2_personal_projections` sont couverts.
- PostgreSQL 16.2 : 1/1 nouveau test complet, 10.755 s, au même budget de requêtes et contrôle de visibilité; base créée exclusivement pour ce test, serveur arrêté après exécution.
- Les deux exécutions utilisent le schéma ORM courant (`syncdb`, migrations désactivées dans les settings locaux de qualification) puis les fonctions historiques de seed `0006/0007/0017`, `0002/0015/0018_project_scope` de l'app authorization avec `django.apps.apps`; aucune revendication de validation de l'historique complet de migrations. Le test est compatible avec la commande Django habituelle sur un schéma migré.

```text
python manage.py test core.test_ongoing_project_count_performance \
  core.test_z12_projection_performance.Z12ProjectionPerformanceTests.test_ongoing_dossier_readiness_query_growth_is_batched \
  core.test_z2_personal_projections
```

Le script de test inclus permet la reproduction sans dépendance externe. Aucun produit d'intelligence, aucune production, aucune donnée Grace/Alain et aucun déploiement. Le résultat ne certifie pas les autres parties d'En cours ni le temps d'interaction mobile.

## Fichiers

- `objectives/selectors.py` (blob b25d02522f5c903a02c30ecd786548a221830c86)
- `core/api/personal_projections.py` (blob 4d4757d7808d1eab85a3bcf5f712014693effba1)
- `core/test_ongoing_project_count_performance.py` (blob edec55952740fcf84565683a9ac763f776c63df8)
