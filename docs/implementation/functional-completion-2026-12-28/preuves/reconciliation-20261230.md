# Contre-vérification de réconciliation — 30 décembre 2026

Référence de travail P48 `81b747d6535cb51a33ec955d71ac184334cd84c5`. Objet candidat intégré localement `af00f08035b96e73d47b4c1ce8855c9fe673ead3` (56 fichiers), récupéré par `git fetch` puis checkout détaché ; la branche PR n'a pas été déplacée par cette opération. La comparaison inclut M10 backend, P49, P50, M21/M22, M23 et M29 ; les preuves propres à chaque tranche restent séparées.

Exécutions réellement faites dans ce checkout et le venv déjà qualifié profil Web seul, Python 3.12.16, chemins temporaires synthétiques isolés, aucun fournisseur ni accès à la production :

- `python -m unittest -v scripts.test_ci_qualification_reuse scripts.test_ci_apk_artifact scripts.test_check_dependency_profiles` : **33/33 PASS**, 0,438 s, aucun skip/erreur. Il s'agit du rejeu combiné des 29 et 4 contrôles déjà qualifiés, non de nouvelles observations additionnables.
- `python scripts/check_action_pins.py` : garde réussi pour 17 workflows régissant main ; sept workflows hors main explicitement signalés.
- `python scripts/check_dependency_profiles.py --verify-web-runtime` : WSGI/ASGI et registre URL démarrés sans acquisition/worker, modèles de stockage préservés, PASS.
- Environnement `env -i`, `DJANGO_ENV=test`, SQLite et chemins temporaires explicites : `manage.py check` contrôle sans anomalie ; `manage.py makemigrations --check --dry-run` aucun changement ; `manage.py test core.test_w8_personal_interoperability.C2InteroperabilityPresentationContractTests --verbosity 2` **3/3 PASS**, aucun setup DB requis. Rejeu des trois cas déjà qualifiés du P49.
- `git diff --check 81b747d... HEAD -- . ':!docs/**'` : PASS pour le code et workflows. Le contrôle complet avait identifié seulement des espaces finaux dans cinq nouveaux fichiers documentaires/extraits, sans différence de résultats : ils sont normalisés sans modifier aucun texte scientifique, nombre ou assertion. Les objets sources des rapports et journaux sont préservés dans les candidats P49 `540bef8`, P50 (blobs d'origine qualification `976d060` et rapport `b5d8fcc`), M21 `e25841d`, sécurité `ff106c9` ; la version réconciliée normalise uniquement espacements finaux/fin de fichier.

Ces contrôles ne constituent ni un full run Django/PostgreSQL/Flutter de la branche combinée, ni une validation matérielle, ni une qualification de livraison. Les CI P48 étaient encore en cours au moment de la réconciliation ; aucun merge, migration réelle, déploiement ni distribution n'est effectué.
