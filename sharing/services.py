from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from authorization.services import has_platform_authority
from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence
from discovery.search import get_public_occurrence
from domain_events.contracts import DomainEventType
from groups.community_services import profile_is_eligible_for_activity
from organizations.models import SpaceLifecycle
from notifications.models import NotificationCategory, NotificationKind
from notifications.services import create_notification
from opportunities.selectors import published_opportunities

from .analytics import emit_share_event
from .models import (
    ActivityShareSubject,
    OpportunityShareSubject,
    ShareDelivery,
    ShareEnvelope,
    ShareIntent,
    ShareLink,
    ShareStatus,
    ShareSubjectType,
)


ACTIVITY_INTENTS = {ShareIntent.VIEW, ShareIntent.PARTICIPATE}
OPPORTUNITY_INTENTS = {ShareIntent.VIEW, ShareIntent.START_JOURNEY}
TOKEN_BYTES = 32
DIRECT_DUPLICATE_WINDOW = timedelta(seconds=30)


class ShareUnavailable(Exception):
    pass


@dataclass(frozen=True)
class CreatedShare:
    envelope: ShareEnvelope
    raw_token: str


@dataclass(frozen=True)
class CreatedDirectShare:
    envelope: ShareEnvelope
    delivery: ShareDelivery


def token_digest(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def share_public_url(raw_token: str) -> str:
    return f"{settings.MAKOLO_PUBLIC_BASE_URL}{reverse('sharing:landing', kwargs={'token': raw_token})}"


def share_qr_url(raw_token: str) -> str:
    return f"{settings.MAKOLO_PUBLIC_BASE_URL}{reverse('sharing:qr', kwargs={'token': raw_token})}"


def _validate_expiry(expires_at):
    if expires_at is not None and expires_at <= timezone.now():
        raise ValidationError({"expires_at": "L’expiration doit être future."})


def _public_activities():
    return Activity.objects.filter(
        status=ActivityStatus.PUBLISHED,
        visibility=ActivityVisibility.PUBLIC,
    ).filter(Q(space__isnull=True) | Q(space__lifecycle=SpaceLifecycle.ACTIVE)).exclude(space__verification_status="suspended")


def _create_envelope(*, created_by, subject_type, intent, expires_at=None):
    _validate_expiry(expires_at)
    return ShareEnvelope.objects.create(
        created_by=created_by,
        subject_type=subject_type,
        intent=intent,
        expires_at=expires_at,
    )


def _attach_link(envelope):
    raw_token = secrets.token_urlsafe(TOKEN_BYTES)
    ShareLink.objects.create(envelope=envelope, token_hash=token_digest(raw_token))
    return raw_token


def _validate_activity(*, activity, occurrence, intent, created_by, recipient_user=None):
    if intent not in ACTIVITY_INTENTS:
        raise ValidationError({"intent": "Cette intention n’est pas supportée pour une Activity."})
    if intent == ShareIntent.PARTICIPATE and occurrence is None:
        raise ValidationError({"intent": "Participer exige une Occurrence précise."})
    if occurrence is not None and occurrence.activity_id != activity.pk:
        raise ValidationError({"occurrence": "L’Occurrence doit appartenir à l’Activity partagée."})
    if (
        not _public_activities().filter(pk=activity.pk).exists()
        or not profile_is_eligible_for_activity(created_by, activity)
        or not profile_is_eligible_for_activity(recipient_user, activity)
    ):
        raise ValidationError("Cette Activity n’est pas partageable.")
    if occurrence is not None:
        try:
            public_occurrence = get_public_occurrence(occurrence.pk)
        except Occurrence.DoesNotExist as exc:
            raise ValidationError("Cette Occurrence n’est pas partageable.") from exc
        if public_occurrence.activity_id != activity.pk:
            raise ValidationError({"occurrence": "Le contexte Activity/Occurrence est incohérent."})
        occurrence = public_occurrence
    return occurrence


def _create_activity_envelope(*, created_by, activity, occurrence=None, intent=ShareIntent.VIEW, expires_at=None):
    if not getattr(created_by, "is_authenticated", False) or not created_by.is_active:
        raise PermissionDenied("Un Profil actif et authentifié est requis.")
    occurrence = _validate_activity(activity=activity, occurrence=occurrence, intent=intent, created_by=created_by)
    envelope = _create_envelope(
        created_by=created_by,
        subject_type=ShareSubjectType.ACTIVITY,
        intent=intent,
        expires_at=expires_at,
    )
    ActivityShareSubject.objects.create(envelope=envelope, activity=activity, occurrence=occurrence)
    return envelope


def _validate_opportunity(*, opportunity_revision, intent):
    if intent not in OPPORTUNITY_INTENTS:
        raise ValidationError({"intent": "Cette intention n’est pas supportée pour une Opportunity."})
    opportunity = published_opportunities().filter(pk=opportunity_revision.opportunity_id).first()
    if opportunity is None or opportunity.current_revision_id != opportunity_revision.pk:
        raise ValidationError("Seule la révision publiée courante peut être partagée.")


def _create_opportunity_envelope(*, created_by, opportunity_revision, intent=ShareIntent.VIEW, expires_at=None):
    _validate_opportunity(opportunity_revision=opportunity_revision, intent=intent)
    envelope = _create_envelope(
        created_by=created_by,
        subject_type=ShareSubjectType.OPPORTUNITY,
        intent=intent,
        expires_at=expires_at,
    )
    OpportunityShareSubject.objects.create(envelope=envelope, opportunity_revision=opportunity_revision)
    return envelope


def _emit_created(envelope, *, channel):
    emit_share_event(
        event_type=DomainEventType.SHARE_CREATED,
        envelope=envelope,
        idempotency_suffix="created",
        channel=channel,
    )


@transaction.atomic
def create_activity_share(*, created_by, activity, occurrence=None, intent=ShareIntent.VIEW, expires_at=None):
    envelope = _create_activity_envelope(
        created_by=created_by,
        activity=activity,
        occurrence=occurrence,
        intent=intent,
        expires_at=expires_at,
    )
    raw_token = _attach_link(envelope)
    _emit_created(envelope, channel="external_link")
    return CreatedShare(envelope=envelope, raw_token=raw_token)


@transaction.atomic
def create_opportunity_share(*, created_by, opportunity_revision, intent=ShareIntent.VIEW, expires_at=None):
    envelope = _create_opportunity_envelope(
        created_by=created_by,
        opportunity_revision=opportunity_revision,
        intent=intent,
        expires_at=expires_at,
    )
    raw_token = _attach_link(envelope)
    _emit_created(envelope, channel="external_link")
    return CreatedShare(envelope=envelope, raw_token=raw_token)


def _validate_direct_participants(*, created_by, recipient):
    if not getattr(created_by, "is_authenticated", False) or not created_by.is_active:
        raise PermissionDenied("Un Profil actif et authentifié est requis.")
    try:
        sender_profile = created_by.profile
    except UserProfile.DoesNotExist as exc:
        raise PermissionDenied("Le Profil expéditeur est indisponible.") from exc
    if recipient is None or not recipient.user.is_active:
        raise ValidationError({"recipient": "Ce Profil n’est pas disponible."})
    if sender_profile.pk == recipient.pk:
        raise ValidationError({"recipient": "Vous ne pouvez pas vous partager ce contenu à vous-même."})
    return sender_profile


def _sender_name(user):
    return user.full_name or user.username or "Une personne"


def _delivery_message(envelope):
    if envelope.subject_type == ShareSubjectType.OPPORTUNITY:
        return "opportunité"
    if envelope.subject_type == ShareSubjectType.JOURNEY:
        return "parcours"
    return "activité"


def _create_delivery(*, envelope, recipient):
    delivery = ShareDelivery.objects.create(envelope=envelope, recipient=recipient)
    if envelope.subject_type == ShareSubjectType.JOURNEY:
        message = f"{_sender_name(envelope.created_by)} vous permet de repartir de son parcours."
    elif envelope.subject_type == ShareSubjectType.PASSPORT:
        message = f"{_sender_name(envelope.created_by)} vous a partagé son Passeport Makolo."
    elif envelope.subject_type == ShareSubjectType.SPACE_DOCUMENT:
        message = f"{_sender_name(envelope.created_by)} vous a partagé un document."
    else:
        message = f"{_sender_name(envelope.created_by)} vous a partagé une {_delivery_message(envelope)}."
    create_notification(
        recipient=recipient.user,
        kind=NotificationKind.SYSTEM,
        category=NotificationCategory.SERVICE,
        title="Un partage Makolo pour vous",
        message=message,
        action_url=reverse("sharing:delivery", kwargs={"delivery_id": delivery.pk}),
        dedup_key=f"sharing-delivery:{delivery.pk}",
        metadata={"share_delivery_id": str(delivery.pk)},
        queue_email=False,
    )
    emit_share_event(
        event_type=DomainEventType.SHARE_DELIVERED,
        envelope=envelope,
        idempotency_suffix=f"delivered:{delivery.pk}",
        recipient_id=recipient.pk,
        channel="direct_makolo" if envelope.subject_type != ShareSubjectType.JOURNEY else "journey_reuse",
    )
    return delivery


def _recent_duplicate_delivery(*, created_by, recipient, subject_type, intent, activity_id=None, occurrence_id=None, revision_id=None, journey_id=None):
    cutoff = timezone.now() - DIRECT_DUPLICATE_WINDOW
    qs = ShareDelivery.objects.select_related("envelope").filter(
        recipient=recipient,
        delivered_at__gte=cutoff,
        envelope__created_by=created_by,
        envelope__subject_type=subject_type,
        envelope__intent=intent,
        envelope__status=ShareStatus.ACTIVE,
    )
    if subject_type == ShareSubjectType.ACTIVITY:
        qs = qs.filter(envelope__activity_subject__activity_id=activity_id, envelope__activity_subject__occurrence_id=occurrence_id)
    elif subject_type == ShareSubjectType.OPPORTUNITY:
        qs = qs.filter(envelope__opportunity_subject__opportunity_revision_id=revision_id)
    elif subject_type == ShareSubjectType.JOURNEY:
        qs = qs.filter(envelope__journey_subject__source_journey_id=journey_id)
    return qs.order_by("-delivered_at").first()


@transaction.atomic
def create_direct_activity_share(*, created_by, recipient, activity, occurrence=None, intent=ShareIntent.VIEW, expires_at=None):
    _validate_direct_participants(created_by=created_by, recipient=recipient)
    occurrence = _validate_activity(activity=activity, occurrence=occurrence, intent=intent,
                                    created_by=created_by, recipient_user=recipient.user)
    duplicate = _recent_duplicate_delivery(
        created_by=created_by,
        recipient=recipient,
        subject_type=ShareSubjectType.ACTIVITY,
        intent=intent,
        activity_id=activity.pk,
        occurrence_id=occurrence.pk if occurrence else None,
    )
    if duplicate:
        return CreatedDirectShare(envelope=duplicate.envelope, delivery=duplicate)
    envelope = _create_envelope(created_by=created_by, subject_type=ShareSubjectType.ACTIVITY, intent=intent, expires_at=expires_at)
    ActivityShareSubject.objects.create(envelope=envelope, activity=activity, occurrence=occurrence)
    _emit_created(envelope, channel="direct_makolo")
    return CreatedDirectShare(envelope=envelope, delivery=_create_delivery(envelope=envelope, recipient=recipient))


@transaction.atomic
def create_direct_opportunity_share(*, created_by, recipient, opportunity_revision, intent=ShareIntent.VIEW, expires_at=None):
    _validate_direct_participants(created_by=created_by, recipient=recipient)
    _validate_opportunity(opportunity_revision=opportunity_revision, intent=intent)
    duplicate = _recent_duplicate_delivery(
        created_by=created_by,
        recipient=recipient,
        subject_type=ShareSubjectType.OPPORTUNITY,
        intent=intent,
        revision_id=opportunity_revision.pk,
    )
    if duplicate:
        return CreatedDirectShare(envelope=duplicate.envelope, delivery=duplicate)
    envelope = _create_envelope(created_by=created_by, subject_type=ShareSubjectType.OPPORTUNITY, intent=intent, expires_at=expires_at)
    OpportunityShareSubject.objects.create(envelope=envelope, opportunity_revision=opportunity_revision)
    _emit_created(envelope, channel="direct_makolo")
    return CreatedDirectShare(envelope=envelope, delivery=_create_delivery(envelope=envelope, recipient=recipient))


def resolve_share_link(raw_token: str):
    link = ShareLink.objects.select_related("envelope").filter(token_hash=token_digest(raw_token)).first()
    if link is None or not link.envelope.is_active_at():
        raise ShareUnavailable
    return link.envelope


def resolve_activity_share_subject(envelope, *, recipient_user=None):
    if envelope.subject_type != ShareSubjectType.ACTIVITY:
        raise ShareUnavailable
    try:
        subject = envelope.activity_subject
    except ActivityShareSubject.DoesNotExist as exc:
        raise ShareUnavailable from exc
    if subject.activity_id is None:
        raise ShareUnavailable
    activity = _public_activities().filter(pk=subject.activity_id).first()
    if activity is None or not profile_is_eligible_for_activity(recipient_user, activity):
        raise ShareUnavailable
    occurrence = None
    if subject.occurrence_id is not None:
        try:
            occurrence = get_public_occurrence(subject.occurrence_id)
        except Occurrence.DoesNotExist as exc:
            raise ShareUnavailable from exc
        if occurrence.activity_id != activity.pk:
            raise ShareUnavailable
    return subject, activity, occurrence


def resolve_opportunity_share_subject(envelope):
    if envelope.subject_type != ShareSubjectType.OPPORTUNITY:
        raise ShareUnavailable
    try:
        subject = envelope.opportunity_subject
    except OpportunityShareSubject.DoesNotExist as exc:
        raise ShareUnavailable from exc
    shared_revision = subject.opportunity_revision
    if shared_revision is None:
        raise ShareUnavailable
    opportunity = published_opportunities().filter(pk=shared_revision.opportunity_id).first()
    if opportunity is None or opportunity.current_revision_id is None:
        raise ShareUnavailable
    return subject, opportunity, shared_revision, opportunity.current_revision


def resolve_delivery_for_recipient(*, delivery_id, user, mark_opened=False):
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        raise PermissionDenied("Authentification requise.")
    try:
        profile = user.profile
    except UserProfile.DoesNotExist as exc:
        raise PermissionDenied("Profil indisponible.") from exc
    delivery = (
        ShareDelivery.objects.select_related("envelope", "recipient", "recipient__user", "envelope__created_by")
        .filter(pk=delivery_id, recipient=profile)
        .first()
    )
    if delivery is None:
        raise PermissionDenied("Ce partage n’est pas disponible pour ce compte.")
    if not delivery.envelope.is_active_at():
        raise ShareUnavailable
    if delivery.envelope.subject_type == ShareSubjectType.ACTIVITY:
        resolve_activity_share_subject(delivery.envelope, recipient_user=user)
    elif delivery.envelope.subject_type == ShareSubjectType.OPPORTUNITY:
        resolve_opportunity_share_subject(delivery.envelope)
    elif delivery.envelope.subject_type == ShareSubjectType.JOURNEY:
        from .journey_reuse import resolve_journey_share_subject
        resolve_journey_share_subject(delivery.envelope)
    elif delivery.envelope.subject_type == ShareSubjectType.PASSPORT:
        from .models import PassportShareSubject
        from .passport_documents import snapshot_payload_is_intact
        try:
            snapshot = delivery.envelope.passport_subject.snapshot
        except PassportShareSubject.DoesNotExist as exc:
            raise ShareUnavailable from exc
        if snapshot.is_revoked or snapshot.variant == "complete" or not snapshot_payload_is_intact(snapshot):
            raise ShareUnavailable
    elif delivery.envelope.subject_type == ShareSubjectType.SPACE_DOCUMENT:
        from .models import SpaceDocumentShareSubject
        try:
            version = delivery.envelope.space_document_subject.version
        except SpaceDocumentShareSubject.DoesNotExist as exc:
            raise ShareUnavailable from exc
        if version.document.archived_at is not None:
            raise ShareUnavailable
    else:
        raise ShareUnavailable
    if mark_opened and delivery.opened_at is None:
        now = timezone.now()
        if ShareDelivery.objects.filter(pk=delivery.pk, opened_at__isnull=True).update(opened_at=now):
            emit_share_event(
                event_type=DomainEventType.SHARE_OPENED,
                envelope=delivery.envelope,
                idempotency_suffix=f"opened:{delivery.pk}",
                recipient_id=profile.pk,
            )
        delivery.opened_at = now
    return delivery


@transaction.atomic
def accept_share_delivery(*, delivery_id, user):
    delivery = resolve_delivery_for_recipient(delivery_id=delivery_id, user=user)
    if delivery.envelope.subject_type == ShareSubjectType.JOURNEY:
        raise ValidationError("Utilisez l’acceptation Journey dédiée pour ce partage.")
    if delivery.declined_at:
        raise ValidationError("Ce partage a déjà été ignoré.")
    if delivery.accepted_at is None:
        delivery.accepted_at = timezone.now()
        delivery.save(update_fields=["accepted_at"])
        emit_share_event(
            event_type=DomainEventType.SHARE_ACCEPTED,
            envelope=delivery.envelope,
            idempotency_suffix=f"accepted:{delivery.pk}",
            recipient_id=delivery.recipient_id,
        )
    return delivery


@transaction.atomic
def decline_share_delivery(*, delivery_id, user):
    delivery = resolve_delivery_for_recipient(delivery_id=delivery_id, user=user)
    if delivery.accepted_at:
        raise ValidationError("Ce partage a déjà été utilisé.")
    if delivery.declined_at is None:
        delivery.declined_at = timezone.now()
        delivery.save(update_fields=["declined_at"])
        emit_share_event(
            event_type=DomainEventType.SHARE_DECLINED,
            envelope=delivery.envelope,
            idempotency_suffix=f"declined:{delivery.pk}",
            recipient_id=delivery.recipient_id,
        )
    return delivery


@transaction.atomic
def revoke_share_link(*, envelope, actor=None):
    if actor is not None:
        allowed = bool(
            getattr(actor, "is_authenticated", False)
            and (
                envelope.created_by_id == actor.pk
                or has_platform_authority(actor)
            )
        )
        if not allowed:
            raise PermissionDenied("Vous ne pouvez pas révoquer ce partage.")
    if envelope.status == ShareStatus.REVOKED:
        return envelope
    envelope.status = ShareStatus.REVOKED
    envelope.revoked_at = timezone.now()
    envelope.save(update_fields=["status", "revoked_at", "updated_at"])
    emit_share_event(
        event_type=DomainEventType.SHARE_REVOKED,
        envelope=envelope,
        idempotency_suffix="revoked",
    )
    return envelope
