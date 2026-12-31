"""Additive, one-shot Now qualification dataset using canonical owner services.

No update of the mature universe, passwords, existing permissions or resolved
situations. The two isolated Spaces are the durable marker; retry is read-only.
"""
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.utils import timezone

from activities.models import ActivityStatus, ActivityVisibility, OccurrenceStatus
from activities.services import create_activity, create_occurrence, set_occurrence_live_enabled
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role
from conversations.audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
from conversations.audience_services import add_audience_rule, create_audience_set
from conversations.core_models import ConversationContextKind
from conversations.point_models import ConversationPointKind, ConversationPointResponseMode
from conversations.point_services import create_point
from conversations.services import ensure_context_conversation
from journeys.collaboration_models import JourneyArtifactKind, JourneyAssignmentResponsibility, JourneyStepKind
from journeys.collaboration_services import assign_journey, create_artifact, create_step, mark_ready
from journeys.models import Journey, WorkflowKind
from journeys.services import create_journey, create_request, confirm_journey, submit_journey
from obtention.models import ObtentionModeCode
from obtention.services import activate_obtention_journey, create_obtention, create_obtention_journey
from operations.checkpoint_models import OccurrenceCheckpoint
from operations.checkpoint_services import open_checkpoint
from operations.queue_models import OccurrenceQueue, QueueEligibilityPolicy
from operations.queue_services import call_next, enter_queue
from organizations.models import Organization
from organizations.services import create_organization
from payments.models import PaymentObligationReason, PaymentObligationProcessingMode
from payments.obligation_services import create_payment_obligation
from preparation.models import ResourceKind, ResourceVisibility
from preparation.services import create_resource, publish_resource
from services.models import ServiceKind
from services.services import create_service_details, create_service_journey, submit_service_journey
from social.bilateral_services import create_action_need, create_action_proposal
from social.models import ActionNeedVisibility, ActionNeedIntakePolicy, ActionProposalDirection
from topics.models import ActionMatchKind

from .common import stable_uuid
from .mobile_mature_universe import (MOBILE_MATURE_PERSONAS, MOBILE_MATURE_SUPPORT_USERS, SEED_MARKER, _pdf_bytes, _png_bytes)

NOW_PROVIDER_SLUG = "mature-now-demo-provider"
NOW_SPACE_SLUG = "mature-now-demo-space"
NOW_PREFIX = "mature-now-v1"

# Human-readable distinct synthetic contexts; no real claim or external offer.
TASKS = (
    "Inscription formation", "Préparation entretien", "Dossier de voyage",
    "Réunion de coordination", "Dossier de candidature", "Atelier de pratique",
    "Dossier documentaire", "Préparation de présentation", "Orientation professionnelle",
    "Démarche administrative", "Suivi de formation", "Préparation de projet",
)
REQUESTS = (
    "Atelier de formation", "Inscription à la rencontre", "Réservation de salle",
    "Participation au groupe de travail", "Séance d'accompagnement", "Accueil de stagiaire",
    "Réservation de matériel", "Participation au séminaire", "Rendez-vous de coordination",
    "Accès à l'atelier", "Session de mentorat", "Réservation de créneau",
)


def _persona(key):
    User = get_user_model()
    pk = stable_uuid(f"accounts.user:mobile-mature-{key}")
    expected_email = (MOBILE_MATURE_PERSONAS["primary"] if key == "primary"
                      else MOBILE_MATURE_SUPPORT_USERS[key]["email"])
    account = User.objects.select_for_update().filter(pk=pk, email=expected_email).first()
    if account is None or (account.metadata or {}).get("seed") != SEED_MARKER:
        raise ValidationError("Persona du corpus Mobile Mature introuvable ou non conforme.")
    return account


def _space(key, creator):
    slug = NOW_PROVIDER_SLUG if key == "provider" else NOW_SPACE_SLUG
    return create_organization(
        creator=creator, id=stable_uuid(f"{NOW_PREFIX}-{key}"), slug=slug,
        name=("Atelier Now (recette)" if key == "provider" else "Coordination Now (recette)"),
        description="Corpus fictif réservé à la qualification de Now.",
        country="CD", city="Lubumbashi", public_profile=False, searchable=False,
    )


def _activity(space, actor, family, index, title):
    activity = create_activity(
        created_by=actor, space=space,
        id=stable_uuid(f"{NOW_PREFIX}-{family}-{index}"),
        title=f"{title} · recette {index + 1}",
        slug=f"{NOW_PREFIX}-{family}-{index}",
        short_description="Situation fictive de qualification.",
        status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.UNLISTED,
    )
    grant_activity_role(profile=actor, activity=activity,
                        role=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
                        granted_by=actor, source=NOW_PREFIX)
    return activity


def _confirmed(activity, beneficiary, *, workflow=WorkflowKind.REGISTRATION,
               beneficiary_space=None, actor=None, occurrence=None):
    actor = actor or beneficiary
    journey = create_journey(initiated_by=actor, beneficiary=beneficiary,
                             beneficiary_space=beneficiary_space,
                             activity=activity, workflow=workflow, occurrence=occurrence)
    journey = submit_journey(journey=journey, actor=actor)
    return confirm_journey(journey=journey, actor=actor)


def _pending(activity, beneficiary, *, request_deadline, journey_deadline=None):
    journey = create_journey(
        initiated_by=beneficiary, beneficiary=beneficiary, activity=activity,
        workflow=WorkflowKind.REGISTRATION, expires_at=journey_deadline,
    )
    journey = submit_journey(journey=journey, actor=beneficiary)
    return create_request(
        journey=journey, requester=beneficiary,
        message="Demande synthétique en attente de décision.", expires_at=request_deadline,
    )


def _service(activity, operator, beneficiary):
    grant_activity_role(profile=operator, activity=activity,
                        role=SystemRoleCode.ACTIVITY_SERVICE_MANAGER,
                        granted_by=operator, source=NOW_PREFIX)
    details = create_service_details(activity=activity, actor=operator,
                                     service_kind=ServiceKind.DOCUMENT_SUPPORT)
    journey = create_service_journey(
        service=details, initiated_by=beneficiary, beneficiary=beneficiary,
        objective="Préparer les éléments nécessaires au dossier fictif.",
    )
    return submit_service_journey(journey=journey, actor=beneficiary)


def _personal_steps(provider, owner, primary, at):
    for i in range(24):
        activity = _activity(provider, owner, "prepare", i, TASKS[i % len(TASKS)])
        journey = _service(activity, owner, primary)
        assign_journey(journey=journey, profile=owner, assigned_by=owner,
                       responsibility=JourneyAssignmentResponsibility.LEAD, is_primary=True)
        step = create_step(
            journey=journey, title=("Déposer les pièces du dossier" if i % 2 == 0
                                    else "Préciser le prochain rendez-vous"),
            kind=(JourneyStepKind.DOCUMENT if i % 2 == 0 else JourneyStepKind.MEETING),
            due_at=at - timedelta(hours=2 + i), created_by=owner, position=10,
        )
        mark_ready(step=step, actor=owner)
        if i < 4:
            resource = create_resource(
                activity=activity, actor=owner, key="instructions-recette",
                title="Pièces et préparation", kind=ResourceKind.TEXT,
                text_content="Préparer un document fictif et vérifier la date indiquée.",
                visibility=ResourceVisibility.PARTICIPANT,
            )
            publish_resource(resource=resource, actor=owner)
    for i in range(18):
        activity = _activity(provider, owner, "waiting", i, REQUESTS[i % len(REQUESTS)])
        _pending(activity, primary, request_deadline=None,
                 journey_deadline=at - timedelta(minutes=30 + i))
    for i in range(6):
        # Confirmed Journey without a current attention fact is a negative.
        activity = _activity(provider, owner, "quiet", i, "Préparation sans intervention actuelle")
        _confirmed(activity, primary)


def _personal_conversations(owner, primary):
    conversation = ensure_context_conversation(
        actor=owner, kind=ConversationContextKind.DIRECT,
        direct_profile_a=owner, direct_profile_b=primary,
        purpose_key="now-mature-recipe", separation_reason="Qualification du champ Now",
    )
    audience = create_audience_set(actor=owner, conversation=conversation, label="Destinataires de recette")
    add_audience_rule(
        actor=owner, audience_set=audience,
        operation=ConversationAudienceRuleOperation.INCLUDE,
        kind=ConversationAudienceRuleKind.ALL_CONVERSATION_VIEWERS,
    )
    for i in range(12):
        info = i % 2 == 0
        create_point(
            actor=owner, conversation=conversation,
            kind=ConversationPointKind.INFORMATION if info else ConversationPointKind.QUESTION,
            response_mode=ConversationPointResponseMode.NONE if info else ConversationPointResponseMode.FREE_TEXT,
            title=f"{'Confirmer le nouvel horaire' if info else 'Préciser les besoins matériels'} · recette {i + 1}",
            body="Coordination fictive à traiter dans le cadre de la recette.",
            expected_action_audience=audience, requires_acknowledgement=info,
            client_reference=f"{NOW_PREFIX}-point-{i}",
        )
    create_point(
        actor=owner, conversation=conversation, kind=ConversationPointKind.INFORMATION,
        title="Information sans réponse attendue (contre-exemple)",
        client_reference=f"{NOW_PREFIX}-point-quiet",
    )


def _personal_decisions(primary, candidate):
    # Explicit candidate responses to open needs; no mutation of the Profile's
    # availability or any synthetic OpenTo declaration on its behalf.
    for i in range(12):
        need = create_action_need(
            actor=primary, owner_profile=primary, title=f"Appui projet fictif · recette {i+1}",
            match_kind=ActionMatchKind.COLLABORATE,
            visibility=ActionNeedVisibility.MATCHED, intake_policy=ActionNeedIntakePolicy.OPEN,
        )
        create_action_proposal(
            actor=candidate, need=need, candidate_profile=candidate,
            direction=ActionProposalDirection.CANDIDATE_TO_OWNER,
            message="Proposition synthétique à examiner.",
            client_reference=f"{NOW_PREFIX}-proposal-{i}",
        )


def _personal_obtention(provider, owner, primary):
    for i in range(8):
        title = f"Réception de matériel de formation · recette {i+1}"
        obtention = create_obtention(
            actor=owner, space=provider, title=title,
            targets=[{"title": f"Kit pédagogique fictif {i+1}", "quantity": "1"}],
            modes=[ObtentionModeCode.RECEIVE], result_label="Kit effectivement reçu",
            status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.UNLISTED,
        )
        activate_obtention_journey(
            journey=create_obtention_journey(obtention=obtention, actor=primary,
                                            mode=ObtentionModeCode.RECEIVE),
            actor=primary,
        )


def _personal_live(provider, owner, primary, at):
    # The operational signal is an actual queue entry, not the occurrence
    # merely being current. All dates expire naturally and are never moved on
    # repeat. The fixture is useful only during its declared window.
    for i in range(4):
        activity = _activity(provider, owner, "live", i, "Accueil à l'atelier fictif")
        grant_activity_role(profile=owner, activity=activity,
                            role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER,
                            granted_by=owner, source=NOW_PREFIX)
        occurrence = create_occurrence(
            activity=activity, timezone="Africa/Lubumbashi",
            start_at=at - timedelta(hours=1), end_at=at + timedelta(hours=6),
            status=OccurrenceStatus.SCHEDULED, label="Accueil et orientation",
        )
        occurrence = set_occurrence_live_enabled(occurrence=occurrence, actor=owner, enabled=True)
        _confirmed(activity, primary, occurrence=occurrence)
        checkpoint = OccurrenceCheckpoint.objects.create(
            occurrence=occurrence, key="accueil", label="Accueil",
        )
        open_checkpoint(actor=owner, checkpoint=checkpoint)
        queue = OccurrenceQueue.objects.create(
            occurrence=occurrence, checkpoint=checkpoint, key="orientation", label="Orientation",
            eligibility_policy=QueueEligibilityPolicy.JOURNEY_REQUIRED,
        )
        enter_queue(actor=owner, queue=queue, profile=primary, source=NOW_PREFIX,
                    client_reference=f"{NOW_PREFIX}-queue-{i}")
        if i % 2 == 0:
            call_next(actor=owner, queue=queue)


def _collective(space, primary, candidate, payee, at):
    for i in range(26):
        activity = _activity(space, primary, "request", i, REQUESTS[i % len(REQUESTS)])
        _pending(activity, candidate, request_deadline=None)
    for i in range(20):
        activity = _activity(space, primary, "case", i, TASKS[i % len(TASKS)])
        # A confirmed service case without an assignment is an established
        # manager-attention condition; do not invent an incident.
        _service(activity, primary, candidate)
    for i in range(12):
        activity = _activity(space, primary, "obligation", i, "Règlement d'une prestation fictive")
        journey = _confirmed(activity, None, workflow=WorkflowKind.FULFILLMENT,
                             beneficiary_space=space, actor=primary)
        create_payment_obligation(
            reason=PaymentObligationReason.SERVICE_PROCESS,
            label="Obligation fictive sans encaissement", amount=Decimal("10.00"),
            currency="USD", processing_mode=PaymentObligationProcessingMode.EXTERNAL,
            journey=journey, created_by=primary, payer_space=space, payee_profile=payee,
            due_at=at - timedelta(days=1, minutes=i), source_key=f"{NOW_PREFIX}-obligation-{i}",
        )
    for i in range(6):
        activity = _activity(space, primary, "collective-quiet", i, "Exécution sans alerte")
        _confirmed(activity, candidate)


@transaction.atomic
def enrich_mobile_mature_now(*, observed_at=None):
    """Create the additive scenario once, preserving subsequent recipe choices."""
    observed_at = observed_at or timezone.now()
    primary = _persona("primary")
    owner = _persona("owner")
    candidate = _persona("curator")
    ids = [stable_uuid(f"{NOW_PREFIX}-{key}") for key in ("provider", "space")]
    marked = list(Organization.objects.filter(pk__in=ids).order_by("slug"))
    if marked:
        if len(marked) != 2 or {row.slug for row in marked} != {NOW_PROVIDER_SLUG, NOW_SPACE_SLUG}:
            raise ValidationError("Marqueur du corpus Now incomplet : aucune réparation automatique.")
        expected_owners = {NOW_PROVIDER_SLUG: owner.pk, NOW_SPACE_SLUG: primary.pk}
        if any(row.created_by_id != expected_owners[row.slug] for row in marked):
            raise ValidationError("Marqueur Now d'un propriétaire inattendu.")
        return primary, next(row for row in marked if row.slug == NOW_SPACE_SLUG), False
    if Organization.objects.filter(slug__in=[NOW_PROVIDER_SLUG, NOW_SPACE_SLUG]).exists():
        raise ValidationError("Collision avec un Espace existant : aucune modification.")
    provider = _space("provider", owner)
    collective = _space("space", primary)
    _personal_steps(provider, owner, primary, observed_at)
    _personal_conversations(owner, primary)
    _personal_decisions(primary, candidate)
    _personal_obtention(provider, owner, primary)
    _personal_live(provider, owner, primary, observed_at)
    _collective(collective, primary, candidate, owner, observed_at)
    # Upload real image/PDF/text through the beneficiary artifact owner.  The
    # existing MIME allowlist does not accept audio/video here; don't bypass it.
    journey = Journey.objects.get(activity_id=stable_uuid(f"{NOW_PREFIX}-prepare-0"),
                                  beneficiary=primary)
    media = (
        ("planning.png", "image/png", _png_bytes(NOW_PREFIX), "Repère visuel fictif"),
        ("planning.pdf", "application/pdf",
         _pdf_bytes({"title": "Préparation fictive", "year": observed_at.year, "geo": "Lubumbashi", "state": "ongoing"}),
         "Liste des pièces de recette"),
        ("notes.txt", "text/plain", b"Notes fictives de preparation.", "Notes de préparation"),
    )
    files = []
    try:
        for filename, mime, content, title in media:
            artifact = create_artifact(
                journey=journey, uploaded_by=primary, kind=JourneyArtifactKind.OTHER,
                title=title, uploaded_file=SimpleUploadedFile(filename, content, content_type=mime),
            )
            files.append(artifact.file)
    except Exception:
        for file in files:
            file.storage.delete(file.name)
        raise
    return primary, collective, True


def collect_mobile_mature_now_report(primary, space):
    """Observe admitted Now situations using the real API entry points.

    First-page/owner truncation is reported separately from available facts.
    No monkeypatched limits, fabricated projections or session persistence.
    """
    from rest_framework.test import APIRequestFactory, force_authenticate
    from core.api.personal_views import PersonalNowAPIView
    from organizations.api.space_attention_views import SpaceNowAPIView

    def collect(view, **kwargs):
        factory = APIRequestFactory()
        token = None
        tokens, items = set(), {}
        pages = 0
        coverage = "unknown"
        while True:
            request = factory.get("/", {"continuation": token} if token else {})
            force_authenticate(request, user=primary)
            response = view.as_view()(request, **kwargs)
            if response.status_code != 200:
                raise ValidationError(f"Projection Now indisponible : HTTP {response.status_code}.")
            data = response.data.get("data", response.data)
            pages += 1
            for item in data.get("items", []):
                identity = item["id"]
                if identity in items:
                    raise ValidationError("Situation dupliquée entre acquisitions Now.")
                items[identity] = item
            coverage = data.get("coverage_state", "unknown")
            continuation = data.get("continuation") or {}
            if continuation.get("state") != "more":
                return {"admitted": len(items), "pages": pages, "coverage": coverage,
                        "terminal": continuation.get("state", "not_provided"),
                        "families": dict(Counter(i.get("source", {}).get("kind", "unknown") for i in items.values())),
                        "dimensions": dict(Counter(i.get("dimension", "unknown") for i in items.values())),
                        "media": dict(Counter(m.get("kind", "unknown") for i in items.values() for m in i.get("media_bindings", [])))}
            token = continuation.get("token")
            if not token or token in tokens or pages >= 1000:
                raise ValidationError("Continuation Now manquante, cyclique ou non épuisée.")
            tokens.add(token)

    return {"profile": collect(PersonalNowAPIView),
            "space": collect(SpaceNowAPIView, slug=space.slug)}
