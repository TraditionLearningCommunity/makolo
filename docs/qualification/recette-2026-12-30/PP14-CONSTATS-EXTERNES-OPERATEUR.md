# PP14 — Saisie du constat externe dans le dossier opérateur Services

Base 48308e0d0d72ff926f04acd568e0a34acbf2cf45. Contrat Services §16 (ServiceSubmission, ServiceOutcomeEvent), § autorisations (activity.services.outcomes.manage), écart explicitement conservé dans PP14-PRESTATAIRE-PERSONNEL.md. Aucune résolution du bootstrap de mandat ou de création de Service spécialisé.

## Raccordement

L'écran opérateur commun présentait les Soumissions et le résultat externe sans action de saisie. Les constats externes sont désormais enregistrables sur ce même écran lorsque la portée owner du dossier, ACTIVITY_SERVICES_CASES_MANAGE et ACTIVITY_SERVICES_OUTCOMES_MANAGE directs sont tous établis. Les contrôles personnels de dossier et l'autorité du Service restent ceux existants, sans raccourci de Space/plateforme, sans droit implicite bénéficiaire/Assignment. L'action POST explicite avec CSRF, permission revalidée sous verrou du ServiceJourneyContext et confirmation requise utilise le service propriétaire record_service_outcome (avec son wrapper d'autorisation runtime réutilisé via le module). Aucune nouvelle vérité métier.

Le formulaire couvre les six constats indépendants d'une tentative : en revue, action requise, entretien, succès externe, échec externe et autre. Soumis, réception accusée, retrait relèvent des transitions ServiceSubmission existantes et ne sont pas introduits par cette action. Un constat ne réalise, ne crée, ne confirme ni ne modifie une Submission, une Journey, un paiement, un accès ou la satisfaction d'une condition. La date et l'heure du constat sont saisies explicitement dans le fuseau Django affiché (une valeur avec offset explicite est également normalisée par le champ de date) ; aucun instant inventé. L'horodatage d'enregistrement et l'auteur demeurent les faits distincts possédés par ServiceOutcomeEvent. Note et référence si connues. Le résultat courant reste la projection owner chronologique, y compris une observation tardive antérieure au résultat courant. Les détails note/référence/date d'enregistrement sont restitués dans la timeline aux opérateurs qui ont le droit d'enregistrer ces constats ; la lecture historique des autres acteurs n'est pas élargie.

La version opaque lie acteur, contexte et cardinalité de la timeline append-only, recalculée sous le même verrou que le propriétaire. Tout append canonique change cette observation, même un constat tardif qui ne change pas current_outcome. Un rejeu ou une autre version/context 409 sans effet et oblige à relire ; pas de rejeu automatique ni faux succès. Le formulaire invalide restitue les saisies et les erreurs à l'acteur toujours autorisé, sans réutilisation silencieuse. Refus de permission : accès refusé, pas de formulaire privé restauré. Les réponses gardent le no-store de la page owner. Pas de nouveau modèle ni migration.

## Qualification

15 blobs exacts du parent vérifiés avant modification, incluant formulaire, vue, template, route, owner T33, wrapper runtime, modèles, sélecteurs, lifecycle et tests. SQLite synthétique privé keepdb, schéma courant 285 migrations enregistrées. Aucune donnée réelle.

- RED exact 2/2 échecs, absence de l'action prévue dans les deux dossiers réels Profile/Space, 1,286 s.
- GREEN large 21/21 (2 nouveaux, régressions cycle prestataire personnel, opérateur T35 et flux externes T33) en 15,150 s, sans modifier les tests historiques.
- GREEN final 2 tests réussis, 1 skip PG attendu (3 recensés), 4,031 s : assertions supplémentaires du reviewer assigné avec accès lecture mais aucune commande/403 POST ni note privée exposée ; test PG préparé.
- Rejeu supplémentaire du cas personnel 1/1 PASS, 1,810 s : rejeu d'un constat antérieur après append 409, même si le résultat courant n'a pas changé. Ces rejeux sont des sous-ensembles, non des tests indépendants additionnels.
- Cas : enregistrement personnel 302, note/réf/auteur/instant externe exacts, timestamp d'enregistrement distinct, succès externe ≠ état Journey ; saisie antérieure tardive sans régression current_outcome, rejeu 409 et timeline unique. Space autorisé identique, jeton de version d'un autre contexte 409, transition soumission forgée 400, absence confirmation/date 400 ; bénéficiaire et tiers 404, reviewer lecture seulement 403 sur action, retrait de mandat refuse ; persistance exacte et aucune Submission/PaymentObligation/Access créés. Contrôle Django et compilation Python sans erreur.
- Test PostgreSQL préparé TransactionTestCase : deux vrais clients HTTP sur connexions distinctes, même acteur et version lue, barrière avant confirmation, exige 302 et 409, un seul événement, résultat owner INTERVIEW, Journey non modifiée et zéro Submission. Restauration des seules seeds canoniques 0006/0007/0012 et catalogue universel, connexions fermées. PostgreSQL local indisponible, course non exécutée ; intégrer le label services.test_operator_external_outcome dans une lane PG existante.
- Journaux SHA256 : RED 47b6ee85c890686e0cabec3fdb28a93f22602aa906b51633c60ccf8509022d3a ; GREEN large 7e122b1c817b12a416f8b4d882100087e30e9f1a9eaea8fda587e32ce042493b ; final 3558adac985f1e42ead309576a2f27052a4358ac05d23d84c48bd92318603748 ; late-replay e0fa259b29746e05887678b4c2ad034aafe223497f8128e0767e2ae01cd409e3.

Commande large :
    python manage.py test services.test_operator_external_outcome services.test_personal_provider_lifecycle services.test_t35_operator_web services.test_task33_external_flows --settings=qualification_settings --keepdb

## Reste

Les interfaces de tentative ServiceSubmission, opérateur Service natif Flutter, bootstrap de Service personnel et mandat, preuve externe et fournisseur/sandbox, recette réelle et PostgreSQL restent distincts. Ce Web opérateur existant est déjà la destination reconnue de PP14 Flutter ; aucune déclaration de recette sur appareil ni de couverture des autres gestes. Aucun événement externe réel, paiement, provider appelé, donnée réelle, ref ou déploiement dans cette tranche.
