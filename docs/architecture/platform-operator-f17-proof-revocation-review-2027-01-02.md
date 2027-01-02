# F17/F23 — Révocation d'une attestation relue dans l'atelier Confiance

Base exacte `45f1e47276f80e1281f99ca662ac45237e5d91ea` (#522, Platform convergée). [Contrat UX Platform](../ux/Makolo_Platform_Architecture_Experience_Consolidee_2026-10-08.md), §213 F17/F23 et invariant de mutation forte (cible, état/version courants, conséquences, motif, confirmation, réévaluation de l'autorité). [Atelier attestations F17](platform-operator-f17-proof-workshop-2026-12-31.md) déjà qualifié pour recherche/pagination et continuité.

## Écart et correction

Le POST historique de la file `trust:staff-proof-revoke` effectuait immédiatement une révocation avec la seule raison ; il ne montrait pas de relecture explicite de la cible, ne demandait pas de confirmation et ne confrontait pas la version examinée à la version actuelle. L'owner Trust conservait déjà l'état irréversible REVOKED, le motif, l'auteur, la date et la vérification historique publique. Le service propriétaire `trust.services.revoke_proof` existe et reste inchangé.

- La file rend un lien de revue sur la même URL propriétaire. Le GET autorisé affiche l'attestation exacte (référence interne, activité, type, date et état), la conséquence de révocation publique ou privée, sans exposer de nouveau nom de titulaire, public_id, note, pièce ou autre parcours. La réponse est privée/no-store et le shell Platform préserve le garde historique. Le bouton de révocation est absent pour une attestation déjà révoquée.
- `trust/proof_review.py` constitue l'empreinte de la lecture (acteur, exact Proof, état/version, faits liés et visibilité). Cette empreinte n'est pas une permission. Le wrapper revérifie l'autorité propriétaire PLATFORM_TRUST_REVIEW avant et après verrou de Proof, contrôle le motif borné par le modèle, la confirmation, la fraîcheur et l'état ACTIVE. L'exécution appelle `revoke_proof` dans la transaction commune et ajoute la trace Operations pour la cible réelle. Le motif privé reste **une seule fois** dans la Proof, pas dupliqué dans le journal général. L'état et le fait canonique Journey ne sont pas reconstruits ; la notification interne owner existante reste dédupliquée et transactionnelle, sans ajout de fournisseur.
- POST raison seule ou données invalides : revue rendue avec 400 sans mutation. État changé, autre attestation, autre acteur ou rejeu : 409 sans nouvelle révocation ni trace. Autorité révoquée : 403 avant toute donnée de preuve. Le succès retourne dans la file avec recherche, filtre et page conservés. Aucun nouveau droit, modèle, migration, recours, régularisation, modification de confidentialité ou restauration de preuve.

Le renforcement concerne la voie interactive de l'opérateur ; la fonction propriétaire directe et les appels historiques utilisés par ses modules restent compatibles. Le changement ne revendique pas une politique de révocation des pièces ou de restauration de droits métier. Les recours et rétablissements non contractualisés demeurent ouverts.

## Qualification exécutée

Code détaché `7de78034eaee107cd81078c169b32e2026fb940d`, sept blobs GitHub relus :
- `trust/proof_review.py` 8ef7876838db13d6918c745f63a5b9595e879aed
- `trust/staff_proof_views.py` 636de849f1c5971ae2b716a62a43cc6096019f3a
- `templates/trust/staff_proof_queue.html` f51bf05e7a1b381bd4fb6c7df79e40e44b93aabd
- `templates/trust/staff_proof_revoke.html` 71642ac34a644d69908ac1c4e37b848a50042025
- `trust/test_platform_proof_workshop.py` 6ec62eb000e0e1557a92bd398b6f3103ac09e3b3
- `trust/test_security_m4.py` 40d745747f8ee2295d8220888e238b401428a4d7
- `trust/test_reviewed_proof_revocation.py` 3693b37fa96951eb7429dacdb92f3de5a2e7c813

**12/12 PASS, zéro erreur, échec ou skip**, 6.951 s d'exécution des tests hors migrations, contrôle système 0, suite SQLite synthétique isolée (migrations réelles, base détruite). Équivalent des labels exécutés :

```sh
python manage.py test trust.test_reviewed_proof_revocation trust.test_platform_proof_workshop trust.test_security_m4.TrustSecurityHardeningTests.test_staff_proof_revocation_requires_platform_authority_and_reason trust.tests.ProofTests trust.test_notifications_m4 --noinput --verbosity 2
```

Copie de qualification en lecture seule, injection des cinq sources Python et des deux templates exacts en mémoire, logging fichier désactivé. Sept blobs de référence (vues, services, deux tests historiques, template queue, tests owner, signaux) comparés byte à byte au SHA 45f1 ; copie comportant d'autres écarts indépendants non présentée comme checkout intégral de ce SHA. Première tentative sans test exécuté bloquée à l'import `tempfile.gettempdir()` par l'environnement en lecture seule ; chemin temporaire déclaré pour le seul import, aucune écriture de fichier/dépôt dans les labels retenus. Pas de nouvelle qualification des autres tests d'upload de Security.

Trois nouveaux scénarios HTTP/owner : lecture sans intervention ; ancienne raison seule refusée 400, confirmation absente, raison trop longue, champ non admis ; modification synthétique de la visibilité entre lecture et décision refuse 409 sans incident. Après relecture, même attestation publique réellement révoquée dans la base test, vérification publique indique révocation, Journey FULFILLED conservée, motif privé owner, seule trace et seule notification propriétaire ; rejeu divergent ne change ni motif ni traces. Cible différente ou autre acteur autorisé ne reçoit pas de nouvelle décision à partir de l'ancienne empreinte ; attestation privée reste non vérifiable publiquement. Échec simulé du journal provoque rollback de l'état ET de la notification, refus tiers et mandat révoqué effectifs, contrôle direct du service. Deux tests historiques sont renforcés pour la revue réelle ; leurs assertions de résultat, accès refusé, pagination, retour et source demeurent. Les quatre tests owner de preuve et les deux tests notifications passent.

Aucune opération réelle, envoi externe, accès à des données réelles, déploiement ou changement de ref. Le verrou PostgreSQL, ses interactions avec une révocation de mandat concurrente, CSRF navigateur, navigation clavier et la réception visuelle restent à qualifier sur le regroupement ; aucun résultat PostgreSQL n'est revendiqué. L'incident synthétique 500 d'audit est un test volontaire de rollback, pas une erreur de suite.
