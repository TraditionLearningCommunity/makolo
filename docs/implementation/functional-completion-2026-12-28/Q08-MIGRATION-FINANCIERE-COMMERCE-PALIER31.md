# Palier 31 — Périmètre historique de migration Commerce (Q01/Q08)

Le test historique Commerce de P28 échouait lors d'une tentative de rollback de 83 migrations, dont six d'autorisation. Le catalogue actuel de rôles contient notamment quatre rôles dossier et trois project ; le reverse 0015 ne retire pas ces rôles et le CHECK plus ancien les invalide. Ce rollback transversal n'est pas sûr avec ces données ; ce constat ne démontre pas un défaut de migration financière forward.

L'objet du test est la migration Commerce 0002→0003, pas une rétrogradation de tous les autres domaines. Le plan cible donc Commerce 0002 avec quatre migrations dépendantes à remonter, zéro Authorization ; l'état des modèles correspond au schéma réellement obtenu, sans ancien graphe inventé. Toutes les assertions financières historiques sont conservées, et le test vérifie le catalogue rôles inchangé et l'absence initiale de financial_snapshot. 1/1 test réel réussi (124,246 s) sur base synthétique fraîchement migrée, sept rôles dossier/project présents ; après teardown 273 migrations appliquées, intégrité SQLite OK, 0 violation FK. Seul le fichier de test est modifié ; aucune migration historique ni code runtime. Pas de prétention de compatibilité générale des downgrades, aucune donnée réelle, aucune IA.

[Plan et résultat](preuves/palier-31/).
