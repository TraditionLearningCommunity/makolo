# Q08 — Palier 23 : projections personnelles, historique, recherche et démarches

Base d'intégration ad0d4aa892384a3569ee8a9ea40c90e92e99f2ac, échecs P16 reproduits (huit, dont une erreur KeyError). Pas de réécriture des acquits P17–P22.

- Moi, En cours, Historique, Appuis : réconciliation des assertions héritées selon le contrat de projection et les données owner. TeamMembership restitue l'appartenance collective sans autorité implicite (aucun authorized_space/can_act, accès HTTP direct 404). 3 favoris en aperçu et total 5 ; IDs exacts de la liste owner, liens vers le hub, crédits réels 18/2 et ordre.
- Journey N3 (contrat JN3 §214) : le fuseau effectif de l'occurrence est restitué dans la couverture ; la date réelle est testée et les liens propriétaire/QR conservés.
- Recherche personnelle : périmètre rendu explicite, limité aux sept familles réellement présentes, dont preuves/attestations ; liste owner exacte, résultat étranger absent (count=0). Pas de nouvelle portée de recherche ou d'intelligence.

Exécution ciblée : 8/8 Django, 2,930 s, diff check, après reproduction des 8 échecs. Deux templates corrigés et six modules de tests adaptés, sans changement des décisions métier. Journaux conservés dans preuves/palier-23. La CI globale P22 en cours et Android réel restent non qualifiés. Aucun déploiement, merge main ou accès aux données réelles.
