# Now — Lot A : admission par les propriétaires métier

Référence inspectée : `b821f1ae7e52d0dfd944b767f5529895d76f4c4f` (#522). Ce document distingue les producteurs **raccordés**, **partiels** et les familles non admises faute de fait courant propriétaire. Le raccordement de ces trois nouveaux producteurs au mécanisme d'acquisition est réservé au lot B ; les tests propriétaires ci-dessous ne constituent pas, seuls, une certification de la pagination globale.

## Contrats et classification

Sources : `docs/architecture/ux-now.md` (notamment §20 admission, §27 arrière-plan, §62 passage à l'action, §76 notification ≠ Situation), `docs/ux/Makolo_NowMe_Contrat_Conceptuel_Gele_2026-10-05.md`, `docs/ux/Makolo_Contrat_Maitre_Now_Ongoing_Decouvrir_Me_2026-10-05.md`, `docs/ux/Makolo_Contrat_Space_Now_et_Decouvrir_Gele_2026-10-06.md` (§24–26, §58–62), et contrats propriétaires indiqués dans la matrice. Les contrats n'impliquent pas qu'un modèle soit en soi une source Now. Une couverture complète d'un scan de sources raccordées ne certifie pas les producteurs non raccordés.

| Famille / source canonique | Profile : admission, sortie, destination | Space : admission, sortie, destination | Existant, limites et preuves à rapprocher |
|---|---|---|---|
| Journey / JourneyRequest / Step, `journeys`, `readiness/contributors.py`, `docs/architecture/journey-request-access.md` | Bénéficiaire exact, étape obligatoire non terminale, réponse attendue, échéance actuelle, obstacle ou obligation de préparation dérivée ; sortie à résolution/fermeture ; détail Journey. | Demande PENDING non expirée avec statut Journey admissible, ACTIVITY_REQUESTS_VIEW ; décider seulement ACTIVITY_REQUESTS_DECIDE ; dossiers Service selon attention propriétaire et responsabilité ; sortie à résolution ; console demandes ou dossiers. | Raccordé partiellement : `core/home_presentation.py`, `organizations/api/space_now_selection.py`. `core/test_z2_personal_projections.py`, `organizations/test_m8d_space_now.py`, `core/test_now_m31_backend.py`. Profil porteur/mandataire hors bénéficiaire non généralisé (les règles personnelles ne se transfèrent pas). |
| Dossier / `objectives/readiness.py`, `core/api/now_composition_projection.py` | Dossier explicitement détenu, dépendance visible et non satisfaite ; sortie lorsque satisfaite ; détail Dossier. Dépendance masquée : ne jamais révéler membre/nombre privé. | Pas de producteur Space Dossier établi par l'audit de Now ; la responsabilité seule ne vaut pas visibilité. | Raccordé personnellement : `core/test_now_composition.py`. Pas de déduction à partir du titre. Project pas un gestionnaire générique d'urgences. |
| Requirement / Readiness / Form / Proof : `readiness/contributors.py`, `readiness/questionnaire_contributor.py`, `docs/architecture/readiness.md`, `docs/architecture/forms-resources.md` | Assessment ou FormRequest obligatoire, ouvert, non satisfait, blocage propriétaire ; sortie à réponse/assessment confirmé ; détail Journey ou formulaire autorisé. Fichier possédé ≠ Proof ≠ exigence satisfaite. | Cas Service sélectionnés par `services/attention_selectors.py` avec lecture autorisée; ne pas recopier les justificatifs Profile. | Raccordement indirect Profile/Service, couverture Space hors Service non établie. Tests Readiness/Now existants, pas d'inventaire Proof ni faux besoin. |
| Access : `access.models.Access`, `AccessUse`, `docs/architecture/smart-access-live-operations.md` | Readiness/Journey et hazard propriétaire pour droit indisponible ; sortie si action disparue/état restauré ; détail Journey/Access. Le nouvel Operations lane ne supplante jamais une priorité Access. | Refus EXPIRED/REVOKED observé récemment pendant réel Live, pas de passage accepté ultérieur ; ACTIVITY_ACCESS_VIEW et OPERATIONS_VIEW ; console accès; sortie sur passage accepté/fin Live. | Raccordé partiellement : `spatiotemporal/hazards.py`, `organizations/api/space_now_domain_signals.py`. Droit autonome PENDING ou fenêtre de validité pas encore ouverte ajouté pour le vrai bénéficiaire pendant l'arrivée/Live ; droits terminaux historiques et autres cas autonomes non extrapolés. Aucun secret ni credential dans Now. |
| Capacity / Placement : `capacity.selectors.capacity_availability_many`, `operations/placement_selectors.py`, `docs/architecture/commerce-capacity.md` | Capacity via Readiness si réservation non sécurisée ; **Placement réel du participant** au cours d'un Jour J lorsque prochaine réponse propriétaire correspond ; sortie quand affectation ou réponse owner n'est plus applicable ; Jour J. | Sur-allocation réelle > total (non simple exhaustion) sous permission capacité; sortie lorsque réconciliée ; propriétaire Activity/Occurrence. | Capacity existant ; Placement participant nouveau. Pas de placement inventé ni d'autorité implicite. |
| Commerce / Payment : `paymentsmodels.py`, `payments/obligation_services.py`, `docs/architecture/payments.md` | Obligations Journey couvertes par Readiness ; **obligation autonome, payer_profile exact, arrivée à échéance, Makolo-provider, PENDING/PROCESSING**, action de consulter ou attente réelle ; sortie dès état terminal ; détail natif et Web Payments. Aucun doublon Journey/Commerce. | Paiement échoué non supplanté pour commande toujours pending, échéance de confirmation, dette distincte overdue du payer Space ; FINANCE_VIEW/ORDERS_VIEW selon owner ; sortie sur règlement/supplantation/fermeture ; profondeur Commerce/Paiement. | Nouveau lane Profile ; commandes, autres débiteurs et paiements externes non extrapolés. `payments/test_personal_now_attention.py`, `organizations/test_space_now_domain_signals.py`. |
| Conversations : `conversations/attention.py`, `conversations/point_interactions.py`, `docs/architecture/action-conversations.md` | Point actionnable et autorisé maintenant : réponse, lecture, formulaire, résolution ; obligation disparaît lorsque réponse/lecture/état réglé ; destination Conversation/point. Ni simple message ni simple abonnement. | Une réponse au nom du Space est distincte d'une action personnelle. Mutation représentée exige notamment SPACE_CONVERSATIONS_PUBLISH, mais le sélecteur d'attention existant est personnel (`represented_space__isnull=True`). | Profile raccordé. Producteur collectif à compléter avec politique d'audience/identité représentée dédiée, non en recopiant les points personnels. Tests `conversations/test_j3_points.py`, `test_attention_performance.py`, `test_read_performance.py`. |
| Operations / Jour J / Makolo Live : `operations/participant_occurrence_live.py`, `operations/occurrence_live.py`, `operations/checkpoint_selectors.py`, `operations/queue_selectors.py` | **Réponse propriétaire réelle en Live** : queue appelée/attente, checkpoint ouvert/bloqué, placement. En arrivée, queue effectivement appelée ou attente Access autonome, car la priorité spatiale peut modifier les autres réponses. Accueil planifié seul n'est pas admission. Scope bénéficiaire exact Journey ou Access, pas rôle opérateur. Sortie à la résolution de la réponse propriétaire, expiration/annulation/fin ou absence de relation. Jour J réautorise. | Incident élevé/critique non résolu avec ACTIVITY_OPERATIONS_VIEW ; vraie réponse Operations pour occurrence active autorisée ; sortie si résolu/état temporel terminé ; console Operations/Jour J. | Nouveau lane Profile ; aucun Live inventé à partir d'une date, opt-in préservé dans destination. Test propriétaire `operations/test_personal_now_attention.py`, `core/test_z6_day_of_api.py`, `operations/test_personal_live_eligibility.py`. Les autres conseils spatiaux d'arrivée et actions d'opérateur sur Profile ne sont pas certifiés par ce lot. |
| Recognition : `recognition/selectors.py`, `recognition/api/views.py`, `recognition/views.py`, `docs/architecture/recognition-platform-v1.md` | Proposition exigeant consentement, REQUESTED et consent pending pour bénéficiaire Profile exact ; accepter/refuser via owner ; sortie après décision. | **Proposition exigeant consentement du Space**, mêmes faits owner, direct SPACE_RECOGNITION_SPEND et lens global Space : destination Appuis/Recognition, aucune mutation directe ; sortie après décision ou retrait du droit. | Complète le lane Space manquant (`recognition/test_space_now_attention.py`), Profile existant. Solde/achievement n'est pas en soi une situation. Ne divulgue aucun autre bénéficiaire ni le patrimoine du donateur. |
| Automation : `automation.models.AutomationExecution`, `docs/architecture/domain-events-automation.md` | Pas de producteur autonome propriétaire Profile démontré ; ne pas générer une urgence de chaque échec technique. | Échec réel récent d'une règle scope Space/Activity avec ACTIVITY_MANAGE ; sortie selon fenêtre/état owner ; console automation. | Space raccordé par `space_now_domain_signals.py`, Profile non certifié. |
| Veille : `discovery/watches.py`, `discovery/watch_views.py`, `docs/architecture/g4-watch.md` | Veille active = requête privée rejouable ; pas de comparaison persistée ni scheduler G4. Aucun changement pertinent établi simplement par existence d'une veille. | Aucun fait propriétaire de nouvelle correspondance Space identifié. | Non raccordé à Now : ne pas relancer toutes les veilles à chaque ouverture ni faire croire à une veille automatique. Le propriétaire doit produire un changement établi avant admission. |
| Mandate / Assignment : `authorization/selectors.py`, `journeys/collaboration_models.py`, `docs/architecture/authorization-boundaries.md` | Une responsabilité seule ne vaut ni permission ni action urgente. Une responsabilité déjà portée par Step ou Conversation est contextualisée par son owner. | Mandats restreignent les sources/decisions, responsabilité filtre la vue, pas de carte à partir du seul mandat. | Pas de producteur générique ; une invitation/proposition/revocation contextuelle ne peut devenir attention que par owner et effet établi. |
| Temporalité et situations composées | `spatiotemporal/hazards.py` changements/perte accès/réponse connue, dossier dépendance explicite. Dates incertaines ≠ départ/urgence, aucun délai fictif. | Priorités explicites selon propriétaire et phase `occurrence_live_phase`, échéances paiement/commerce. Composition multi-contextes ne cède jamais de droit. | Existing `core/test_now_m31_backend.py`, `core/test_now_composition.py`, `organizations/test_space_now_domain_signals.py`. Les changements non fournis au propriétaire et la couverture exhaustive des familles restent à qualifier. |

Les autres lanes personnelles explicitement observées : proposition d'action en attente (`social.profile_search.action_proposals_requiring_actor_response`), waitlist proposée et transfert destinataire (ticket owners). Un Bookmark sauvegardé ou Prepared Start sans fait engagé n'est pas automatiquement admis dans Now. Les médias restent liés à une ressource reconnue/autorisé par propriétaire : pas de fichier, secret ou représentation ajoutée dans les trois nouveaux producteurs.

## Trois producteurs ajoutés

- `operations/personal_now_attention.py` : QuerySet ordonné par PK, filtre SQL sur date/phase possible, relation bénéficiaire exacte (Journey ou Access), faits queue active/checkpoint obligatoire non observé/placement actif. L'admission finale confirme phase locale et relation propriétaire ; la règle `_participant_next_action` existante demeure propriétaire du mouvement, et les priorités Access sont conservées. Au lieu d'appeler toute la projection Live avec readiness, capacité, historique complet et éventuelles sources météo, ce lane transmet le sous-ensemble nécessaire à la même règle d'action. En arrivée il retient uniquement queue appelée ou attente Access autonome (priorité avant météo). Lors de Live ces réponses précèdent les conseils spatiaux. Les autres actions restent hors de ce lane. Identité d'Occurrence stable durant attente puis appel ; changement d'état a une clé distincte. Aucun acteur étranger ni opérateur n'est ajouté au Profile.
- `payments/personal_now_attention.py` : obligation distincte d'une Journey, débiteur Profile exact, échéance effectivement arrivée, état PENDING/PROCESSING et mode Makolo fournisseur. Les créateurs et rôles financiers ne deviennent pas débiteurs. Aucun succès, transfert, mutation automatique, ni conséquence d'abonnement inventé ; chaque destination Payments réautorise. Capacité de démarrer un paiement appartient au propriétaire, pas au bouton Now.
- `recognition/space_now_attention.py` : reprend strictement la requête d'inbox du dashboard Recognition Space et le droit direct spend. Ne s'applique pas à un lens sélectionné plus étroit ; aucune projection Profile ne se mêle au Space. Réponse seulement en profondeur propriétaire. Une révocation rend immédiatement inadmissible au prochain read.
- `presentations/now_owner_attention.py` compose deux lanes Profile sans duplication de vérité, génère identités stables et handoff, aucune mutation ni conséquence non établie. Le lane Recognition réutilise la fabrique existante Space du lot B.

## Qualification

Tests nouveaux dans les modules propriétaires. La preuve définitive doit séparer exécution de tests, intégration et recette physique. Aucune base de données de Gilbert, paiement réel, réinitialisation, migration de production, déploiement ni fusion main. Le nombre et le coût global des pages à 10/50/100, les scans supérieurs à la fenêtre, les changements de rôle entre pages et le Web/Flutter sont la responsabilité de la convergence B/C/D/E/F.


### Exécution locale réellement effectuée

SHA code testé : `ed1cceefcb6d786d26a7be4fbd5def335aff901b`. 31 décembre 2026, Python 3.12 / Django 5.2.20, SQLite de test en mémoire, code extrait de la base exacte b821f1a et fichiers nouveaux de ce SHA. Les huit tests ont été exécutés avec schéma des modèles courants et toutes les fonctions de données canoniques `RunPython` des migrations d'autorisation (aucune permission reconstruite à la main). Première exécution au schéma courant sans seed : un test Paiement passe, sept erreurs de préparation faute de rôles système ; la reprise a ajouté les fonctions de données propriétaires sans retirer d'assertion. Résultat de reprise : **8/8 réussis en 9,739 secondes, zéro erreur, zéro ignoré, vérification Django sans anomalie**. Les 404 attendus proviennent de l'accès à la profondeur propriétaire par un autre Profile.

Scénarios effectivement exécutés : (1) vraie entrée en file via owner service, attente, appel, identité stable, accès Jour J autorisé et refus étranger, service + observation du passage sortent de Now ; (2) checklist actuelle n'est pas responsabilité de toute personne ni de l'opérateur non bénéficiaire ; (3) date lointaine/draft/occurrence calme non admises ; (4) priorité Access pending du propriétaire suppressive, aucune fausse instruction checkpoint ; (5) obligation réellement due, détail owner autorisé, étranger refusé, traitement et satisfaction via services dans fixture synthétique ; (6) exclusions autre débiteur, Space, futur, sans échéance, paiement externe et Journey lié ; (7) consentement Space proposé par le service Recognition, tableau/API propriétaire et décision, sortie ; (8) contexte étranger et lens restreint exclus, révocation directe constatée après maintien d'un second propriétaire légitime.

Commande locale équivalente (schéma courant, isolée, migrations historiques **non qualifiées par cette exécution**) :

```python
# Dans le dépôt exact, DJANGO_ENV=test, DJANGO_DATABASE_ENGINE=sqlite,
# DJANGO_SETTINGS_MODULE=config.settings, DATABASE_URL absent.
import django, importlib
from pathlib import Path
from django.conf import settings
from django.apps import apps
from django.db.migrations import RunPython
from django.test.runner import DiscoverRunner
django.setup()
settings.MIGRATION_MODULES = {app.label: None for app in apps.get_app_configs()}
class CurrentSchemaSeededRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        res = super().setup_databases(**kwargs)
        for path in sorted(Path("authorization/migrations").glob("[0-9]*.py")):
            module = importlib.import_module(f"authorization.migrations.{path.stem}")
            for operation in module.Migration.operations:
                if isinstance(operation, RunPython):
                    operation.code(apps, None)
        return res
runner = CurrentSchemaSeededRunner(interactive=False, verbosity=1)
raise SystemExit(bool(runner.run_tests([
    "operations.test_personal_now_attention",
    "payments.test_personal_now_attention",
    "recognition.test_space_now_attention",
])))
```

Extrait exact de la synthèse de sortie :

```text
Ran 8 tests in 9.739s
OK
Destroying test database for alias 'default'...
Found 8 test(s).
System check identified no issues (0 silenced).
```

Le run SQLite normal migré distinct (six premiers tests) a été lancé mais n'a pas encore livré de résultat final au moment de consigner cette preuve. PostgreSQL, convergence des lanes de Now, qualification des 50+ situations et Samsung non attestés par Lot A.

### Approfondissement Access autonome

`operations.occurrence_live._participant_next_action` établit explicitement `participant_access_pending` ou `participant_access_not_yet_valid` lorsque l'Access lui-même appartient au bénéficiaire. Le lien n'exige pas nécessairement une Journey (`profile_is_checkpoint_beneficiary`). L'existence d'une occurrence ni le simple statut PENDING n'accorde un droit valable. Le nouveau lane retenu ne concerne que l'Access **sans Journey**, sans Journey bénéficiaire admissible à la même occurrence, en arrivée/Live, statut PENDING ou fenêtre VALID pas encore ouverte, avec fin non dépassée. Le propriétaire doit encore retourner exactement le motif d'attente. Le futur VALID reste une fenêtre non ouverte, pas un Accès utilisable ; TURN temporel = none. Un Access expiré, annulé, révoqué ou transféré ne devient pas une invitation à régulariser une participation historique. Aucun QR ou secret ni nouvelle autorité, et la profondeur Jour J réautorise la relation canonique. La première extension a passé les 10 tests au schéma courant seedé en 8,519 s ; la dernière précision TURN none et son assertion nécessitent le rejeu exact en cours lors de l'enregistrement. Les preuves distinctes ne constituent pas une certification de la convergence du lot B.

### Rejeu Access final

Commit exact testé : `c4330e912a40efac73ae1e7bf5e87b4ebca31ebe`. Les deux blobs code/test vérifiés à l'identique sur GitHub après enregistrement (respectivement `bbe49f54f4d0d5e9981a79652be4ea6b99bb31a3` et `570d2d8dcd35a78db976f9592161bf327569b033`). Rejeu séparé des six tests Operations au même schéma courant SQLite initialisé et seedé par fonctions de données canoniques : **6/6 réussis en 24,724 secondes**, zéro erreur, zéro ignoré, Django check sans anomalie. Les quatre tests Payments/Recognition inchangés avaient passé la suite précédente de 10. Ne pas additionner ces suites comme des tests indépendants supplémentaires. Cas supplémentaires : Access autonome PENDING réel créé par service sans représentation de credential, attente jusqu'à annulation ; fenêtre future VALID lors de l'arrivée, TURN none et aucun droit utilisable inventé, disparition à ouverture effective et aucune duplication Journey. L'absence d'Access ID dans la situation a été vérifiée, la profondeur propriétaire reste la seule autorité.

```text
Ran 6 tests in 24.724s
OK
Destroying test database for alias 'default'...
Found 6 test(s).
System check identified no issues (0 silenced).
```

La qualification historique SQLite distincte est toujours en initialisation, sans résultat final au moment de ce rejeu. Aucun PostgreSQL ni recette physique n'est attribué à cet essai.
