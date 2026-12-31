# F4 / F17 — Continuité de l'atelier des attestations

Base exacte : `c2c3f2c71f644d775f06865408ad974aaa039caa`, PR #539. Contrat [§213, F17](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md). Suite de [F4](platform-operator-f4-curation-referentiels-2026-12-31.md) et [F8](platform-operator-f8-workshop-shell-2026-12-31.md).

## Problème identifié et correction

La destination de vérification des attestations accessible depuis Confiance rendait seulement les 100 premières attestations et revenait vers l'ancienne interface personnelle. Un dossier plus ancien pouvait être inaccessible par cette voie. Le parcours de l'opérateur appartient pourtant au même atelier Confiance qui traite les vérifications, signalements et litiges.

- Les chemins propriétaires `trust:staff-proof-queue` et `trust:staff-proof-revoke` sont conservés. La file utilise la pagination déterministe (40 lignes, date puis identifiant), recherche sur le titre d'activité déjà visible et filtre sur les états propriétaires existants. La sélection reste conservée après une décision ; la requête suivante reflète l'état propriétaire réel.
- La navigation réutilise exactement l'atelier Platform commun, celle de Confiance est active et le retour mène à la file Platform.
- Les services d'émission et de révocation de Trust, les faits Journey/Activity et l'autorité existante `PLATFORM_TRUST_REVIEW` restent inchangés. Aucune nouvelle opération, aucun accès élargi, aucun nouvel identifiant exposé ni copie de preuve. L'attestation révoquée reste retrouvable dans l'historique.
- La recherche ne porte ni sur les personnes ni sur les pièces privées, et ne charge plus de relations inutilisées. Aucun contenu de preuve ni raison privée additionnelle affichés. La surface de travail n'est pas destinée au cache de navigateur.

## Autres référentiels

Au présent SHA, la révision des frontières F09/F10/F12/F19 confirme :

- Topics est un vocabulaire partagé (`topics/models.py`), avec services de choix et déclaration volontaire et routes d'édition personnelle (`topics/web_views.py`). Aucune nouvelle règle de fusion, traduction, retrait de classification ou de réaffectation automatique n'est déduite de ce modèle.
- Geography : `geography/views.py` et `geography/services.py` maintiennent les parcours propriétaires SpacePlace. Les zones, même réutilisables, ne suffisent pas à prouver une responsabilité éditoriale territoriale Makolo. L'inscription d'un référentiel officiel demande la provenance, les responsabilités et les règles de publication/dépréciation.
- Requirements : `requirements/domain_services.py` rattache création/publication des définitions à une Activity, et `opportunities/services.py` aux versions d'Opportunity. Aucun registre propriétaire indépendant de définition commune à publier ne découle de ces parcours. Ne pas instituer une deuxième Readiness.
- Presentations : `presentations/catalog.py` initialise les modèles officiels Makolo issus de la livraison applicative. `presentations/library_services.py` et `presentations/library_views.py` portent en revanche un cycle de contribution Communauté, soumission volontaire et modération. Ce cycle n'est pas une autorisation d'éditer librement les modèles officiels ni les thèmes/éléments privés de tiers. La gouvernance du catalogue officiel et les droits distincts de modération de contributions doivent rester explicites avant tout nouvel atelier. Aucune mutation de telles ressources au présent jalon.

## Qualification

**13/13 tests Django SQLite réussis** sur une base synthétique neuve, migrations appliquées et base détruite en fin de suite : `trust.test_platform_proof_workshop`, `trust.test_security_m4`, `core.test_platform_trust_queue`, `core.test_platform_trust_noop`. Les deux nouveaux tests parcourent 101 attestations en trois pages sans doublon, vérifient l'historique et les recherches autorisées, le retour contextualisé après décision et le maintien de la Journey. Les protections et comportements propriétaires déjà qualifiés ont été rejoués. Check système PASS, migrations : aucun changement. PostgreSQL et navigateur non exécutés sur cette tranche. Ce jalon ne certifie ni le contrat global Trust, ni l'ensemble des référentiels communs. Pas de nouveau modèle ou dépendance, aucune opération réelle, aucun déploiement ou fusion. La recette représentative avec navigateur reste nécessaire.
