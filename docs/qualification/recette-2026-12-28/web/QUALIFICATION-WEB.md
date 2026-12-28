# Annexe de qualification Web — PR 522

**Révision exclusivement étudiée :** `2683041703637dc749edd0ce3e0a8f563e3ad02f` ; défauts localisés dans les sources de cette révision. Cette annexe renseigne la qualification centrale et non un second registre. Aucune modification applicative, écriture de données réelles, mise en production ou appel de paiement réel.

## Méthodes et preuves

- 44 familles/entrées de besoins, avec responsables natifs, routes, contrats UX et critères disponibles dans `web-matrix.csv`. 633 déclarations de routes listées à partir des URLconf : déclaration ≠ accessibilité ni opération. Le relevé est une annexe de navigation, pas un nombre de fonctionnalités.
- Contrat de base `docs/qualification/README.md` R01–R14, contrats Web W7, Mark du 10 décembre, N1/N2, MT8, owner-facts, Journey et indépendance des scopes. Les anciens scénarios E2E sont des indices, jamais une preuve nouvelle de succès.
- Django 5.2.20 et dépendances du repo dans un environnement isolé ; SQLite locale avec migrations réelles et huit commandes de préparation natives, rôles scanner et dossier selon fixture et migration, 252 ressources collectstatic, mail fichier local et paiement sandbox. Vérification du manifest global du script historique empêchée par chemin codé en dur vers le repo, manifest effectivement produit dans le chemin isolé. Django Client avec CSRF, templates réels, services natifs et données synthétiques. Pas de qualification concurrentielle PostgreSQL ni de mesure de production.
- 20 scénarios uniques, trois passes (20 + 7 + 3 = 30 exécutions). 191 requêtes instrumentées dans les trois passes, 150 dans les derniers résultats de chaque scénario ; ce sont des comptes de trace instrumentée, non des totaux HTTP exhaustifs. Plusieurs premiers échecs étaient des erreurs du banc ou du sélecteur historique corrigées, y compris un faux succès initial R03a (formulaire de sortie sélectionné). Le dernier résultat prévaut. 16 scénarios ciblés réussis, 3 preuves partielles (réception Mark ; accès W7 ; lecture Space), 1 défaut confirmé. Cela n'est pas un score de couverture produit.
- Playwright script préparé et syntaxe vérifiée, runserver local atteint. Aucun Chromium effectif dans l'environnement : exécutable wrapper sans binaire sous-jacent ; téléchargement officiel HTTP 403, arrêté. Aucun navigateur réellement lancé, aucun test 320/360/390/768/desktop, screenshot, navigation tactile, JS, accessibilité dynamique ou performance graphique exécuté. Les failures CI E2E historiques observés ne sont pas tous des défauts produit ; ne pas transposer mécaniquement les résultats. Rejouer `qualify_web.py` avec un navigateur fourni dans un environnement autorisé et corriger éventuellement les sélecteurs historiques selon les routes réelles.

## Résultats effectifs

| Sujet | Observation | Niveau |
|---|---|---|
| ACC / W01–02 | Découverte publique → événement → porteur ; connexion garde le `next` privé | vrai HTML/redirect |
| DISC / W03–04 | Cinq destinations réelles, Journey en cours, passeport et ressource ; filtres, exclusion privée et handoff Transport | vrai HTML |
| R01b | Intention textuelle via Mark et orchestration native → Discovery | vrai formulaire |
| R01c | Texte + fichier image → reçu Sharing `staged`, 201 ; rejeu 200 même identifiant ; autre profil 404 ; aucun résultat/action confirmé | réel endpoint, partiel expérience |
| JRN / W06 | Soumission formulaire ; instruction liée ; disparition de l'action de Maintenant | vrai propriétaire |
| JRN / W07 | Superviseur service : information autorisée, document restreint non exposé ; simple membre du même Space 404 | vrai refus ciblé |
| JRN / W08 | Création Dossier, lien Journey existant et persistance après reload | vrai propriétaire |
| OFR / W09 | Achat événement, paiement sandbox, accès visible et notification réelle | vrai chaîne isolée |
| OFR / W10 | Accorder → bénéficiaire voit droit → révoquer → bénéficiaire voit révocation | deux acteurs |
| OFR / W11 | Scanner assigné HTTP 200, événement sans affectation 404 | permission seule, usage QR non testé |
| R06a | Platform et Operations pour staff ; 403 participant, cache no-store | refus ciblé |
| R12a | Aperçu sans engagement → demande réelle de changement de formule | transition, pas activation finale |
| SPC / W12 | Sélection collectif et parcours Découvrir/Nous Space avec identité distincte | vrai navigation |
| R07a | Dépôt fichier restreint, octets exacts récupérés, nouvelle version conserve historique ; tiers refusé sur URL détail et téléchargement | document natif, partage/révocation non testés |
| R09a | Accès → préparation → Jour J non Event ; Live non publié 404 | vrai parcours |
| R03/R04/R05/R12b | Partenaires, Fidélité, Confiance et Acquisition : lien de console et outil natif accessibles 200 ; Financement : création accessible 200 ; Reconnaissance masquée et URL 403 pour le mandat de cette fixture | partiel, pas opérations métier |
| SPC-READ | 20 surfaces Space lues 200 : work, documents, pilot, relations, historique, recherche, groupes, équipe, lieux, offres, commandes, paiements, CRM, audiences, promotions, automation, analytics, contrôle, connexions, Mark | lecture, pas actes |

## Écarts à porter au registre central

### R03 / POST02 — Défaut runtime confirmé (P1)
`core/mature_experience_views.py:469–481` utilise `selected_id` absent de la portée du traitement d'une confirmation de reconnaissance. `selected` contient déjà id/type aux lignes précédentes. Formulaire POST Mark avec intention, selected_kind=recognition_reward, selected_id UUID synthétique, confirm_code=redeem_recognition, confirm_target_id, idempotency_key : **500 NameError** avant validation du propriétaire. Un identifiant inconnu doit être rejeté proprement, non provoquer 500. Ne pas inventer de système de reconnaissance parallèle. Correction locale future : dériver l'identifiant du choix déjà normalisé et faire vérifier par le service de reconnaissance propriétaire ; tester un avantage réellement disponible, puis double soumission, droit refusé et cible falsifiée. Le succès d'une exploitation réelle reste non testé.

### R01 / R02 — Limite d'intégration multimodale, pas absence de réception
Le contrat Mark du 10 décembre distingue réception (phase2) et orchestration/action (phases3–5). `core/api/mark_intake_views.py` transmet à Sharing et retourne le reçu, `sharing/inbound_bundle_services.py` ne prétend pas produire une interprétation. `static/js/mark-intake.js:891–919` remet à zéro la composition à l'issue de la réception. Le parcours textuel est réel, mais aucune preuve d'enchaînement d'un bundle multimodal reçu vers préparation, question clarificatrice, action puis résultat propriétaire n'a été trouvée dans ce rail ; document individuel est autre flux. Ni reçu ni historique de reçu ne vaut action. Respecter la décision de ne pas restaurer artificiellement « Mes réceptions ». Le microphone et la transcription véritable dépendante du provider n'ont pas été testés ; repli vers pièce audio à vérifier en navigateur. Ne pas déclarer service vocal absent ni faire appel à un service payant.

### Qualifier sans reconstruire
W7 donne de vraies entrées et des liens owner, donc pas motif de reconstruire en doublon les modules. La recette de Reconnaissance nécessite un mandat autorisé (source `organizations/console_views.py:63` refuse celui utilisé) ; 403 conforme au contrôle, ne suffit pas à certifier le parcours autorisé. Les autres hubs ne certifient aucun acte financier, équipe, CRM ou campagne. Le programme de réalisation doit raccorder et éprouver ces propriétaires existants.

## Restes et verdict

Restent non qualifiés par ce lot : création/recovery/fusion de compte complète R13 ; carte géolocalisation et communication directe ; brouillon multimodal, microphone, production interprétée/action réelle ; reconnaissance (défaut ci-dessus), opérations de fidélité/partenariat/financement/campagnes ; mutabilité des huit métiers MT8 et permissions de leurs mandats ; placement, waitlist, double scan, gestion d'annulation/remboursement ; conversations réelles et révoquées (mocks historiques insuffisants) ; partage/révocation documentaire ; interop/tiers ; performance de Mayele, pertinence et accessibilité informationnelle (questions scientifiques hors recette) ; validation UI responsive/a11y réelle et chaînes complètes avec Flutter. Les résultats Web sont partiels : aucun feu vert global de release.

Fichiers sources : `build_inventory.py`, `routes-web.csv`, `web-matrix.csv`, `qualify_client.py`, `prepare.sh`, `qualify_web.py`, `client-final.json`, `observations-web.csv` et traces initiales/retests ; ne transférer ni SQLite, médias, dossiers mail, venv ni secrets. Pour rejouer sur une **nouvelle** SQLite isolée, adapter les trois chemins en tête du script, exécuter `bash prepare.sh` pour les fixtures (manifest au chemin isolé), puis `bash prepare.sh client`. Les tests à effets sont conçus pour des fixtures fraîches ; réutilisation d'une DB peut modifier le résultat (notamment réception et formulaires). Les résultats sont des preuves de l'environnement local, pas des preuves matérielles/production.

