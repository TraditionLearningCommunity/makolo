# Qualification intégrée Now — 31 décembre 2026

Référence effectivement examinée : `74c1a06680de8eb6ee966d79c6d80449296ca556`, PR #522. La qualification locale est documentée dans [le rapport Now](../NOW-MODERNISATION-2026-12-31.md).

## Résultats GitHub Actions

16 workflows réussis, deux en échec, un interrompu. [Mobile CI](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858937) : analyse sans anomalie, 1 test de contrat, 13 tests ciblés et suite de 1 686 tests réussis (ne pas additionner les suites potentiellement recouvrantes). [Contrat Now](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858953) réussi. Les six partitions PostgreSQL de CI générale, pr-fast et spec-kit-integrity réussissent.

[CI générale](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858802) : jobs django et e2e arrêtés au contrôle de synchronisation des artefacts frontend, avant leurs suites finales. Les deux jobs ont exécuté Tailwind et produit exactement le même nouveau blob `da80b0001efa6f58d4e155996f018e6ffeca687d` pour static/dist/makolo.css (ancien préfixe 9d29a1c). Comparaison intégrale des deux lignes générées, sans nouvelle ligne terminale, et vérification du SHA Git du contenu produit. Le commit de correction synchronise seulement cet artefact généré et consigne cette preuve ; aucune modification de source, dépendance ou test. Qualification du nouveau SHA encore à exécuter.

[Conversations PostgreSQL](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858744) : opération interrompue pendant la suite ; aucun résultat final ne peut être attribué. Le prochain run doit terminer.

[Security supply chain](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858938) : audits runtime et agents échouent sur Pillow 13.0.0, CVE-2026-137940. Ne pas ignorer l'avis ; suivi de la version corrective officielle. Pas de certification de sécurité ni fusion/déploiement.

## Android

[Workflow DEV APK](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858759) réussi : build app-dev-debug.apk, vérification de configuration API et signature DEV. [Artefact interne](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52965858759/artifacts/18331346504) lié au SHA exact ci-dessus ; archive SHA-256 `5240a1ffdf70d9775a9bb65634ed7b98a3fc792b67c89d1a1d27da15f8f4d4f1`. Le backend embarqué est https://makolo-seven.vercel.app/ ; son déploiement n'a pas été modifié, donc la recette Samsung ne certifie pas la nouvelle projection serveur. Aucune recette physique exécutée. Aucun déploiement, aucune modification de données réelles, aucune distribution publique.
