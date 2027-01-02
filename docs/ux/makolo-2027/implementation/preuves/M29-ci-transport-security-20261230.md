# M29 — transport API de preuve CI (30 décembre 2026)

La CI Security supply chain du SHA 5ef95cf, run 52703631693, job 163108767346, a échoué pour Pillow 13.0.0 CVE-2026-137940 (runtime et agents) ainsi que Bandit B310 medium/high confidence à scripts/ci_qualification_reuse.py:153. Ce dernier constat est distinct de Pillow.

La lecture des métadonnées API utilise désormais une connexion TLS au seul hôte api.github.com, méthode GET, chemins de dépôt relatifs, absence de redirection, réponse HTTP 200 et JSON dictionnaire de taille bornée. Exception ou réponse invalide conduit au contrôle conservatoire existant : qualification intégrale, sans réutilisation de preuve. Aucun affaiblissement ni exclusion du scan, aucun token réel dans tests/logs. L'archive de preuve est toujours lue par gh api et vérifiée SHA256/zip/tailles selon la politique précédente. La portée de qualification est liée au hash des fichiers : une ancienne preuve avec script différent ne devient pas équivalente.

Qualification locale dans une copie isolée Python 3.12.16, Bandit 1.9.4 :
- Source et suite de tests exactes du SHA 5ef95cf : 15/15 tests unitaires avant, B310 reproduit (exit 1, 1 medium, aucune ligne supprimée du scan).
- Candidat : 18/18 tests (15 historiques et 3 nouveaux transport : hôte fixe/GET borné, cible invalide/absence token, redirection/erreur/JSON non dictionnaire/réponse surdimensionnée rejetées). py_compile réussi.
- Bandit -q -ll sur le fichier runtime exact : exit 0, aucune anomalie medium/high. Scan global et appel API GitHub réel non attestés localement.
- Aucun nosec ajouté, aucun workflow modifié dans cette correction. Pillow demeure bloquant ; la CI distante sur nouveau SHA et les tests d'intégration restent nécessaires.

