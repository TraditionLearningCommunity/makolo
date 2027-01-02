# Palier 19 — requalification WS2 et WS4 (Space Now, Découvrir et Nous)

Base préparée P18 3673457535eec08f7e3ac8a0adef4a0a7d6cb5c7. Quatre échecs Chromium de la CI P16 reproduits, et un échec Django WS2 reproduit.

Deux familles d'attentes anciennes : projection partielle de Now désormais nommée « Certaines informations de cet espace ne sont pas encore disponibles » ; Nous N1–N3 du 3 novembre définit « Nos relations » et les continuations des propriétaires plutôt que l'ancien libellé et ancien lien. Les tests ont été rapprochés des contrats gelés Space Now du 31 octobre et Nous du 3 novembre, des routes et du DOM effectifs.

Vérifications renforcées : statut de couverture, projection partielle distincte d'un faux calme ; région Nos relations, URL canonique, recherche et équipe, navigation arrière/avant ; contrôles propriétaires, rôles limités et absence de dérive. Desktop et mobile Chromium : 4/4 scénarios, y compris cinq largeurs 400/800/1199/1200/1440 px sans débordement. 26/26 tests Django WS2/WS4. Durée globale des boucles ajustée, aucune tolérance sur les actions individuelles. [Compteurs](preuves/palier-19/compteurs.txt).

Aucun défaut runtime nouveau confirmé dans ce lot : trois fichiers de test uniquement, sans modification de données, d'autorité, d'IA ni déploiement. Clavier global distinct, Firefox, appareil et CI intégrale restent à vérifier.
