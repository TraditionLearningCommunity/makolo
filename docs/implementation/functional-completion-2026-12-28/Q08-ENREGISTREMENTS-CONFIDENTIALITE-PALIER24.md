# Q08 — Palier 24 : confidentialité et retrait des enregistrements

Parent P23 81c591d867f36479355a26319ca9f5a9a650b8d2. Les enregistrements appartiennent à leur auteur, mais ne confèrent aucun droit sur le sujet.

Deux défauts reproduits : le retrait d'une activité publiée et la perte d'éligibilité Group laissaient certaines restitutions du contenu actuel accessibles ; un enregistrement propre devenu indisponible ne pouvait plus être retiré par certaines voies. Le sélecteur commun réutilise publication, cycle Space, suspension et éligibilité Group. Moi conserve le titre privé propre au Profile, masque celui d'un tiers devenu inaccessible et ne diffuse pas ses médias ; admission media publique plus stricte inchangée. Liste legacy, ouverture et ajout recontrôlés ; suppression du propre enregistrement indisponible retourne 204 sans restituer une projection non autorisée. Tiers et PUT restent refusés.

Flutter exploite `available`, bloque l'ouverture indisponible mais conserve le retrait ; DELETE lié au Profile, 204 sans item fabriqué et invalidation du snapshot exact. Trois tests Dart préparés ; SDK non disponible localement, exécution restante. Le serveur refuse les nouvelles restitutions non autorisées ; pas de promesse d'effacement instantané de contenu ancien déjà lu hors ligne.

Résultats : deux erreurs d'assertion reproduites, 30/30 tests Django synthétiques en 6,455 s après correction, git diff --check. Journaux et noms des cas dans preuves/palier-24. Aucune modification de données réelles, de politique, de main, de déploiement ni de mécanisme IA.
