# MC1 — Qualification de la présentation contextualisée des Démarches G2

Candidat initial `10dbaf5b642857706356ad2e1d562eae4320a0bb`, suivi du formatage canonique sans modification de logique `1b9124bd6dee5f09760fb01c8f4bccbdf9f18be4`. Le présent rapport complète le [carnet de préparation](MC1-JOURNEY-LIBELLE-ET-FAIT-TEMPOREL-CANDIDAT.md), où les tests étaient encore non exécutés.

## Exécution sur sources exactes

- Django 5.2.20, Python 3.12.16, SQLite isolée et migrations historiques réelles, sans données utilisateur : **68/68 réussis**, 31.388 s hors migrations, aucun skip, échec ou erreur. Suites `organizations.test_space_work_mt4 organizations.test_zs3_space_work_api organizations.test_ws3_space_work_web`. Collectstatic, Django check et contrôle de dérive des migrations réussis. Tests Web via client Django, pas via Chromium. L'écart avec Python 3.13 en CI reste noté.
- Flutter 3.47.3, Dart 3.13.3, build_runner et lockfile préservé : **18/18 réussis** sur `work_journey_presentation_test`, `space_work_g2_depth_test`, `space_work_surface_test`, `space_retrieval_work_navigation_test`. Analyse des cinq fichiers ciblés sans issue ; deux fichiers reformatés canoniquement avant replay.
- Build CSS et JS canonique, npm ci offline à cache de dépendances exact; empreintes static/dist identiques. Aucun artefact modifié.
- Les nouveaux cas testent des inscriptions homonymes avec dates différentes, absence de date inventée, pas de PII additionnelle et refus owner/tiers ; les qualifications historiques de domaine restent distinctes. La portée d'un engagement n'est pas déduite d'une preuve de paiement ou de demande.

## Convergence indépendante

Merge détaché `5f23fc008a4630ccff0533f85c7e8629a9d45955`, arbre `67bc17d1fa600926924a3d811eb8a969e7fde80c`, parents `a55a7ca5b8e2f7abe6c8e533580ca0f5c0508d3c` et `1b9124bd6dee5f09760fb01c8f4bccbdf9f18be4`. Parent commun `5cfa86defc96a1964d093d491c9c58f1054d200b`. Aucun chemin de source ou documentation commun aux deux branches de différentiel ; les 11 blobs G2 repris à l'identique, la preuve précédente préservée. **5 064/5 064 blobs exacts** vérifiés par OID Git sur la copie de recette du merge.

Rejeu combiné Flutter sur les quatre suites G2 et `space_actor_shell_test` : **34/34 réussis** (21 secondes), analyse des sept fichiers sans issue. Les chemins Django sont rigoureusement ceux du parent G2 testé ; 68/68 lui restent attribués, pas une nouvelle campagne Django sur le merge. Aucun déploiement, aucune donnée réelle.

## Reliquats

SP-MET-03 : libellé contextualisé techniquement testé, recette physique nécessaire. SP-MET-04/05 restent partiellement corrigés : des faits temporels ne remplacent pas une identité du bénéficiaire, une autorisation ni une photographie de la réalisation. REV-035/SP-MET-18/19 ne sont pas clôturés par un cas G2. Les deux registres originaux sont préservés ; sept lignes de la matrice consolidée actualisées, y compris deux observations distinctes portant REV-035. CI du SHA distant a55a7ca en cours, PostgreSQL et Samsung/Chromium restent à qualifier. Aucun ref n'est déplacé par ce rapport.
