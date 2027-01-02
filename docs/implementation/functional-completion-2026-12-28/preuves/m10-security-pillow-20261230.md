# M10 — Sécurité des dépendances : diagnostic Pillow (30 décembre 2026)

**Statut : bloqué par publication amont, aucune exemption.** Révision examinée : [59f420b](https://github.com/TraditionLearningCommunity/makolo/commit/59f420b6b4609b72cb2e88c20b0b8ef098fc7ed0), PR #522, main non modifiée. Complète le diagnostic P37/P40 sans le reproduire.

## Preuve CI effectivement exécutée

[Security supply chain, run 52620513638, job 162833574951](https://github.com/TraditionLearningCommunity/makolo/actions/runs/52620513638/job/162833574951), 29/12/2026 21:46 UTC : Python 3.13.18, Pillow 13.0.0, pip-audit 2.10.1. Deux contrôles indépendants échouent sur le même identifiant CVE-2026-137940 et ne proposent aucune version corrigée dans leur sortie :
- `python -m pip_audit -r requirements.txt`, étape 7, 1 vulnérabilité dans 1 paquet ;
- `python -m pip_audit -r requirements-agents.txt`, étape 8, 1 vulnérabilité dans 1 paquet.

Les contrôles de références Actions immuables, d’échappement d’identifiants SQLite, Bandit runtime et audit npm runtime réussissent sur ce job. Les audits Python restent bloquants. Le second profil lit `-r requirements.txt`, donc le même signal n'est pas deux vulnérabilités distinctes.

## État du correctif mainteneur vérifié le 30/12

- [Avis mainteneur GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) : versions <=13.0.0, correction annoncée 13.1.0.
- [Correctif upstream #10641](https://github.com/python-pillow/Pillow/pull/10641) : fusionné le 27 novembre 2026, merge commit abrégé f1d7ae1 ; protection de l'arithmétique ImageMath. Il existe une modification de source amont, pas une preuve de disponibilité d'un paquet compatible.
- [Documentation officielle de 13.1.0](https://pillow.readthedocs.io/en/latest/releasenotes/13.1.0.html) : explicitement « unreleased », version de documentation 13.1.0.dev0.
- [GitHub dernière release](https://github.com/python-pillow/Pillow/releases/latest) : 13.0.0 du 16/10/2026. [PyPI Pillow](https://pypi.org/project/Pillow/) : même dernière publication, 13.1.0 non accessible.
- [GitHub Advisory Database](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) : CVE identifié, plage vulnérable <=13.0.0, Patched versions « None ».

Le clonage read-only à SHA exact permet les constats de code suivants. `git grep -nE 'ImageMath|_imagingmath' HEAD -- '*.py'` ne retourne aucune occurrence. Les importations directes de Pillow concernent validation images Accounts/Events, médias Conversations, branding, génération de démonstrations et PDF Passeport. Le parcours Conversations limite même les formats effectifs à JPEG/PNG/WEBP. Il s'agit d'une analyse statique des références directes, pas d'une démonstration complète d'inatteignabilité transitive ni d’une exemption. L'avis concerne une exception matérielle dans une opération ImageMath particulière, pas l'ensemble des traitements d'image.

**Un autre besoin de sécurité à qualifier séparément** : Accounts/Events vérifient extension/MIME déclarés et décodage de contenu, mais pas, dans leurs fonctions de validation actuelles, la correspondance entre format détecté et format autorisé. Ne pas présenter une éventuelle correction de ce point comme une résolution du CVE. Aucun changement n'est réalisé ni proposé dans cet audit limité.

## Compatibilité et décision

`requirements.txt` fixe 12.3.0 pour Python <3.11 et 13.0.0 pour >=3.11. Les deux versions sont dans la plage affectée. Les versions historiques ne constituent donc pas un retour sûr. Le dépôt et la CI ciblent Python 3.13; le runbook §24.1 précise que le runtime effectivement disponible sur PythonAnywhere n'est pas automatiquement mis à jour. Pillow 13.0.0 a déjà abandonné Python 3.10 ; le prochain 13.1.0 n'est pas une solution pour un hébergement encore en 3.10. L'audit actuel exécuté sous 3.13 ne qualifie pas le profil 3.10.

La publication stable signée/identifiable et le verdict des bases de vulnérabilité doivent précéder une mise à jour de la pin 13.x. Le backport/fork source non publié impliquerait construction, provenance, support multi-plateformes et qualification de maintenance ; un pin direct de branche/commit de développement ne constitue pas une version officiellement publiée et peut être non auditable par le gate. Sans justification urgente et chaîne de preuve complète, ne pas introduire ce coût. Ne pas employer ignore-vuln, version métadonnée fictive, exclusion, downgrade ou substitution de gate. Aucun changement de manifestes, workflow, production, tests ou déploiement.

## Critères d'ouverture d'un nouveau lot correctif

Lors de la publication amont : contrôler métadonnées, provenance et compatibilité Python de la release; vérifier les advisory DB et le profil Python <3.11 indépendamment; installer dans environnement isolé et lancer `pip check` et deux `pip_audit` existants (sans exemption). Tests propriétaires à reproduire notamment `accounts.test_operational_hardening.UploadContentValidationTests`, `events.test_operational_hardening.EventCoverOperationalValidationTests`, `sharing.test_passport_pdf_layout.PassportPdfLayoutTests`, `presentations.test_import_discover_demo_zip.ImportDiscoverZipTests`, tests médias Conversations et contrôles Django/migrations standards. Exiger artefacts compatibles Linux/Windows, et vérifier le runtime cible PythonAnywhere en accord avec le runbook avant toute opération réelle. Ce sont des critères futurs, non des résultats de tests exécutés avec une version non encore disponible.

Le lot M10 sécurité ne peut pas être déclaré fermé à ce stade. Poursuivre les qualifications indépendantes sans abaisser le verdict de livraison.
