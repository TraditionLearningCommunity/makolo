"""Internal, non-destructive consent services for account consolidation.

A current consent proves control of an account, not sameness of its human
holder. Neither unanimous consent nor this module authorizes reassignment,
permission changes or disabling an account. No public endpoint calls it yet.
"""
import json
from datetime import timedelta
from uuid import UUID

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import AccountMergeParticipant, AccountMergeRequest, AccountMergeStatus
from .merge_security_epoch import (ensure_account_merge_epoch, lock_existing_account_merge_epochs, read_account_merge_epoch)


REQUEST_TTL = timedelta(days=7)
MAX_PARTICIPANTS = 10


def _uuid(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValidationError("Référence de compte ou de demande invalide.") from exc


def _actor_id(actor):
    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied
    return _uuid(actor.pk)


def _lock_users(ids):
    rows = list(
        get_user_model().objects.select_for_update()
        .filter(pk__in=ids).order_by("pk")
    )
    if {row.pk for row in rows} != set(ids):
        raise ValidationError("Un compte de la demande est indisponible.")
    lock_existing_account_merge_epochs(ids)
    return {row.pk: row for row in rows}


def _eligible(user, now):
    # Password-only preparation is deliberately limited. An MFA or technical
    # privileged account must use a separately implemented stronger flow.
    return bool(
        user.is_active and user.username_configured and user.has_usable_password()
        and not user.is_staff and not user.is_superuser and not user.require_2fa
        and not user.groups.exists() and not user.user_permissions.exists()
        and (user.account_locked_until is None or user.account_locked_until <= now)
    )


def _check_eligible(user, now):
    if not _eligible(user, now):
        raise ValidationError("Les conditions de sécurité de ce compte ne sont pas remplies.")


def _reauthenticate(user, password, now):
    _check_eligible(user, now)
    if not password or not user.check_password(password):
        raise ValidationError("Confirmez le mot de passe actuel de votre compte.")


def _fingerprint(request, participant_ids, user):
    # The secret-derived digest binds consent to the fixed scope and the
    # security state. No raw password or password hash is stored in the record.
    payload = [
        str(request.pk), str(request.target_id),
        sorted(str(value) for value in participant_ids),
        str(request.expires_at.isoformat()), str(user.pk),
        user.username, user.username_configured, user.password,
        user.username_changed_at.isoformat() if user.username_changed_at else None,
        user.email, user.email_verified, user.phone, user.phone_verified,
        user.is_active, user.is_staff, user.is_superuser, user.require_2fa,
        user.account_locked_until.isoformat() if user.account_locked_until else None,
        read_account_merge_epoch(user.pk),
        # Existing authentication/recovery bindings; never read provider
        # token or extra_data, and never return raw identifiers to participants.
        list(SocialAccount.objects.filter(user=user).order_by("pk").values_list("pk", "provider", "uid")),
        list(EmailAddress.objects.filter(user=user).order_by("pk").values_list("pk", "email", "verified", "primary")),
    ]
    return salted_hmac(
        "makolo.accounts.merge-consent.v3",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        algorithm="sha256",
    ).hexdigest()


def _record_consent(participant, request, ids, user, now):
    participant.consented_at = now
    participant.consent_revision += 1
    participant.consent_fingerprint = _fingerprint(request, ids, user)
    participant.save(update_fields=["consented_at", "consent_revision", "consent_fingerprint"])


def _check_open(request, now):
    if request.status != AccountMergeStatus.OPEN or request.expires_at <= now:
        raise ValidationError("Cette demande n'est plus disponible.")


@transaction.atomic
def create_merge_request(*, actor, source_user_ids, password):
    """The authenticated actor is the sole possible destination at creation."""
    target_id = _actor_id(actor)
    sources = [_uuid(value) for value in source_user_ids]
    ids = [target_id, *sources]
    if not sources or len(ids) > MAX_PARTICIPANTS or len(set(ids)) != len(ids):
        raise ValidationError("Sélectionnez des comptes distincts (deux à dix comptes).")

    users = _lock_users(ids)
    now = timezone.now()
    _reauthenticate(users[target_id], password, now)
    for user in users.values():
        _check_eligible(user, now)

    # All creation and transition services use the same stable User lock order.
    if AccountMergeRequest.objects.filter(
        status=AccountMergeStatus.OPEN, expires_at__gt=now,
        participants__user_id__in=ids,
    ).exists():
        raise ValidationError("Un des comptes participe déjà à une demande en cours.")

    for user_id in sorted(ids):
        ensure_account_merge_epoch(user_id)
    request = AccountMergeRequest.objects.create(
        target_id=target_id, expires_at=now + REQUEST_TTL,
    )
    AccountMergeParticipant.objects.bulk_create(
        [AccountMergeParticipant(request=request, user_id=value) for value in ids]
    )
    participant = request.participants.get(user_id=target_id)
    _record_consent(participant, request, ids, users[target_id], now)
    return request


def _request_for_actor(actor_id, request_id):
    row = AccountMergeRequest.objects.filter(
        pk=_uuid(request_id), participants__user_id=actor_id,
    ).first()
    if row is None:
        raise PermissionDenied
    return row


def _locked_request(actor_id, request_id):
    # Participant membership is immutable through this service. Lock all
    # accounts first, then the request; this also serializes overlapping creates.
    row = _request_for_actor(actor_id, request_id)
    ids = list(row.participants.values_list("user_id", flat=True))
    if not 2 <= len(ids) <= MAX_PARTICIPANTS or row.target_id not in ids or actor_id not in ids:
        raise ValidationError("La composition de cette demande est invalide.")
    users = _lock_users(ids)
    request = AccountMergeRequest.objects.select_for_update().get(pk=row.pk)
    if (
        request.target_id != row.target_id
        or set(request.participants.values_list("user_id", flat=True)) != set(ids)
    ):
        raise ValidationError("La composition de cette demande a changé.")
    return request, ids, users


def locked_participant_preparation_scope(*, actor, request_id, source_only=False):
    """Participant-owned projection. Caller holds an outer atomic block.

    Unanimous current preparation consent is not proof of human identity or
    authorization to change any owner record.
    """
    actor_id = _actor_id(actor)
    request, ids, users = _locked_request(actor_id, request_id)
    if source_only and request.target_id == actor_id:
        raise PermissionDenied
    now = timezone.now()
    _check_open(request, now)
    participants = list(request.participants.select_for_update().order_by("user_id"))
    if not all(p.consented_at is not None and p.consent_revision > 0
               and _eligible(users[p.user_id], now)
               and constant_time_compare(p.consent_fingerprint, _fingerprint(request, ids, users[p.user_id]))
               for p in participants):
        raise ValidationError("Tous les comptes doivent confirmer la préparation.")
    participant = next(p for p in participants if p.user_id == actor_id)
    return request, participant, users[actor_id], participants


def locked_source_preparation_scope(*, actor, request_id):
    """Existing source-only scope; destination remains excluded."""
    return locked_participant_preparation_scope(actor=actor, request_id=request_id, source_only=True)


@transaction.atomic
def accept_merge_request(*, actor, request_id, password):
    actor_id = _actor_id(actor)
    request, ids, users = _locked_request(actor_id, request_id)
    now = timezone.now()
    _check_open(request, now)
    for user in users.values():
        _check_eligible(user, now)
    _reauthenticate(users[actor_id], password, now)
    ensure_account_merge_epoch(actor_id)
    participant = request.participants.select_for_update().get(user_id=actor_id)
    _record_consent(participant, request, ids, users[actor_id], now)
    return participant


@transaction.atomic
def withdraw_merge_request(*, actor, request_id):
    """Any participant may stop the entire preparation without changing rights."""
    actor_id = _actor_id(actor)
    request, _, users = _locked_request(actor_id, request_id)
    if not users[actor_id].is_active:
        raise PermissionDenied
    if request.status != AccountMergeStatus.OPEN:
        return request
    now = timezone.now()
    _check_open(request, now)
    request.status = (
        AccountMergeStatus.CANCELLED if actor_id == request.target_id
        else AccountMergeStatus.DECLINED
    )
    request.closed_at = now
    request.save(update_fields=["status", "closed_at", "updated_at"])
    return request


def merge_consent_summary(*, actor, request_id):
    """Read-only status; not a plan, authorization, or execution readiness."""
    actor_id = _actor_id(actor)
    request = _request_for_actor(actor_id, request_id)
    if not get_user_model().objects.filter(pk=actor_id, is_active=True).exists():
        raise PermissionDenied
    participants = list(request.participants.select_related("user").order_by("user_id"))
    ids = [participant.user_id for participant in participants]
    now = timezone.now()
    status = request.status
    if status == AccountMergeStatus.OPEN and request.expires_at <= now:
        status = "expired"

    current = sum(
        1 for participant in participants
        if participant.consented_at is not None
        and participant.consent_revision > 0
        and _eligible(participant.user, now)
        and constant_time_compare(
            participant.consent_fingerprint,
            _fingerprint(request, ids, participant.user),
        )
    )
    return {
        "status": status,
        "participant_count": len(participants),
        "current_consent_count": current,
        "all_consents_current": (
            status == AccountMergeStatus.OPEN and len(participants) >= 2
            and request.target_id in ids and current == len(participants)
        ),
        "expires_at": request.expires_at,
    }
