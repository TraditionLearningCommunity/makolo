# Now — borner les aperçus privés des pièces Journey au niveau SQL

Base exacte `7a313b36fc357bdcf2df5874060720076e5332a9`. Ce palier garde le lot précédent En cours/Projets.

## Constat et correction

Dans `build_personal_now_projection`, le plafond existant de trois pièces affichées par démarche était appliqué après matérialisation de toutes les pièces admissibles, y compris celles au-delà du plafond. Le sélecteur `journeys.selectors.now_artifact_previews_for_beneficiary` fait maintenant appliquer à la base les prédicats historiques (démarche candidate, bénéficiaire identique, états admissibles, sensibilité non restreinte), exclut les fichiers sans référence et calcule `ROW_NUMBER()` par démarche selon les dates d'envoi/création décroissantes. L'identifiant départage les égalités de dates non ordonnées auparavant. Les trois premières lignes seules sont renvoyées; les colonnes de métadonnées nécessaires sont sélectionnées. Le plafond, les DTO, les rendus, les politiques d'export, la décision d'autorité du service de fichier, les contrôles MIME/streaming et **En cours** restent inchangés. Ce n'est pas une autorisation de fichier ni une vérification de présence physique en stockage.

## Qualification avant/après

Corpus synthétique 2 démarches du bénéficiaire et une démarche tierce initiée par lui. Par démarche : quatre références admissibles distinctes, une restreinte plus récente, une remplacée, une référence vide. Puis 100 références admissibles anciennes supplémentaires sur chaque démarche. Le test passe par le véritable HTTP authentifié `personal-projections:now` et vérifie les références exactes des trois pièces les plus récentes des deux démarches personnelles; aucune référence tierce, restreinte, remplacée ou vide; égalité stricte des bindings entre volumes. Le test instrumentalise `JourneyArtifact.from_db` en déléguant au vrai constructeur pour compter les lignes matérialisées; `connection.execute_wrapper` compte toutes les instructions, sans plafonnement. Il ne simule ni les permissions ni la base de données. Les références du témoin de volume sont des métadonnées synthétiques; les tests de régression existants exercent séparément de vrais PDF et texte en stockage local.

| Moteur/version | Historique supplémentaire par démarche | Instances ORM pièces | SQL | Temps total (ms) | Octets |
|---|---:|---:|---:|---:|---:|
| SQLite référence | 0 | 10 | 34 | 1208.06 | 6648 |
| SQLite référence | 100 | 210 | 34 | 220.97 | 6648 |
| SQLite candidat | 0 | 6 | 34 | 1470.01 | 6648 |
| SQLite candidat | 100 | 6 | 34 | 254.40 | 6648 |
| PostgreSQL 16.2 candidat | 0 | 6 | 34 | 2164.68 | 6648 |
| PostgreSQL 16.2 candidat | 100 | 6 | 34 | 701.01 | 6648 |

La référence échoue uniquement au budget d'hydratation : l'ensemble de bindings attendu est déjà correct. À 100 pièces supplémentaires par démarche, 210→6 instances, **−97,14%**, pour le même payload et le même nombre de SQL. La fenêtre peut toujours devoir parcourir/trier les lignes admissibles dans la base : aucune affirmation de réduction comparable des lectures physiques du moteur ou de temps garanti. Les durées isolées fluctuent (chauffe/charge), aucun gain de latence n'est revendiqué. Les tailles identiques ne démontrent pas une égalité octet à octet entre fixtures recréées. Le nombre de démarches candidates demeure celui de la composition existante; aucun nouvel écrêtage des résultats.

## Exécution vérifiée

- SQLite : **11/11 PASS**, 8.589 s, incluant nouveau test, vrai Now/texte/PDF/refus tiers, huit tests existants du module media API et régression En cours/Projets (27 SQL aux deux volumes).
- PostgreSQL 16.2 : **2/2 PASS**, 6.380 s, nouveau test et test réel des pièces Now; cluster local synthétique arrêté après destruction de base de test.
- `git diff --check` réussi. Aucune migration ni dépendance ajoutée. Tests sur schéma ORM courant avec seeds historiques d'autorisation (settings isolés décrits dans 03) et fichiers statiques collectés. Pas de qualification de la chaîne complète des migrations.
- Aucun fournisseur d'IA, service extérieur, production ni donnée Grace/Alain. Ces tests ne certifient pas l'application mobile réelle.

```text
python manage.py test core.test_now_artifact_preview_performance \
  core.test_now_media_entry core.test_now_media_api \
  core.test_ongoing_project_count_performance
```

## Fichiers exacts

- `journeys/selectors.py` : 01eeb4085e2d1ec5b3815c583a49f581864188b5
- `core/api/personal_projections.py` : 53891b8afd6ca8c626a5c6ed1da1935321ff9516
- `core/test_now_artifact_preview_performance.py` : 31f87331ad04722a51b8611773e430cb1bfe3832
