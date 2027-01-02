"""Recognition-owned, permissioned policy workflow for Makolo Platform.

Admin remains an emergency/technical fallback. Platform never performs raw policy
CRUD and never treats a simulation preview as publication.
"""
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from math import ceil

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from authorization.constants import PermissionCode
from authorization.services import can
from operations.models import OperationsAuditLog
from operations.services import audit_action

from .models import PolicyStatus, RecognitionCursor, RecognitionPolicy, RecognitionRule
from .simulation import simulate_policy


def _require(actor, code):
    if not getattr(actor, "is_authenticated", False) or not can(actor, code):
        raise PermissionDenied("Autorité Recognition requise.")


def _boundary(*, cursor, target):
    if cursor is None:
        return target
    window = timedelta(hours=cursor.window_size_hours)
    if target <= cursor.last_completed_end:
        return cursor.last_completed_end + window
    steps = max(1, ceil((target - cursor.last_completed_end).total_seconds() / window.total_seconds()))
    return cursor.last_completed_end + window * steps


def _reason(value):
    result = (value or "").strip()
    if not 5 <= len(result) <= 2000:
        raise ValidationError("Une raison explicite de 5 à 2000 caractères est obligatoire.")
    return result


RULE_CONFIGURATION_FIELDS = (
    "code", "name", "signal_kind", "channel", "scope", "conditions", "measure",
    "normalization", "temporal_profile", "aggregation", "curve", "modulators",
    "outcome_identity", "attribution", "combination", "priority", "enabled",
)


def policy_configuration_fingerprint(policy):
    """Identify the exact owner configuration used by the existing simulation."""
    policy_fields = (
        "code", "version", "name", "description", "effective_from", "effective_until",
        "parameters", "standard_window_hours", "updated_at",
    )
    rule_fields = (
        "id", "code", "name", "signal_kind", "channel", "scope", "conditions",
        "measure", "normalization", "temporal_profile", "aggregation", "curve",
        "modulators", "outcome_identity", "attribution", "combination", "priority",
        "enabled", "updated_at",
    )
    def exact_values(row):
        return {name: value.isoformat() if isinstance(value, datetime) else value for name, value in row.items()}

    configuration = {
        "policy": exact_values({name: getattr(policy, name) for name in policy_fields}),
        "rules": [exact_values(row) for row in policy.rules.order_by("pk").values(*rule_fields)],
    }
    encoded = json.dumps(configuration, cls=DjangoJSONEncoder, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def _latest_simulation_record(policy):
    return OperationsAuditLog.objects.filter(
        action="recognition.policy_simulated", target_type="recognition_policy", target_id=str(policy.pk),
    ).order_by("-created_at", "-pk").first()


def _safe_window_date(value):
    if not isinstance(value, str):
        return None
    try:
        return parse_datetime(value)
    except (ValueError, TypeError):
        return None


def _policy_simulation_observation(policy):
    """Exact configuration and latest owner simulation, not a publication right."""
    fingerprint = policy_configuration_fingerprint(policy)
    recorded = _latest_simulation_record(policy)
    metadata = recorded.metadata if recorded and isinstance(recorded.metadata, dict) else {}
    current = bool(policy.status == PolicyStatus.SIMULATED and recorded
                   and metadata.get("configuration_v1") == fingerprint)
    return fingerprint, recorded, current


def policy_publication_review(*, actor, policy):
    """Bind publication to the specific latest simulation examined by this actor.

    The rolling observation window may change without a configuration edit.
    A fresh confirmation must therefore identify the audit record as well as
    the configuration. Only aggregate evidence needed for publication is
    exposed; no signal/contributor payload or audit access is granted.
    """
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
    fingerprint, recorded, current = _policy_simulation_observation(policy)
    metadata = recorded.metadata if recorded and isinstance(recorded.metadata, dict) else {}
    proof_id = str(recorded.pk) if current else None
    confirmation = sha256(json.dumps(
        [str(actor.pk), str(policy.pk), fingerprint, proof_id],
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()
    summary = {key: None for key in ("signals", "matches", "objects", "projected_credits")}
    if current and isinstance(recorded.after, dict):
        for key in ("signals", "matches", "objects", "projected_credits"):
            value = recorded.after.get(key)
            if type(value) is int and value >= 0:
                summary[key] = value
    return {
        "confirmation": confirmation,
        "current": current,
        "simulation_audit_id": proof_id,
        "configuration_fingerprint": fingerprint,
        "recorded_at": recorded.created_at if current else None,
        "starts_at": _safe_window_date(metadata.get("window_start")) if current else None,
        "ends_at": _safe_window_date(metadata.get("window_end")) if current else None,
        "summary": summary,
    }


@transaction.atomic
def record_policy_simulation(*, actor, policy_id, expected_status, expected_configuration, reason):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    reason = _reason(reason)
    policy = RecognitionPolicy.objects.select_for_update().get(pk=policy_id)
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    if policy.status != expected_status or policy.status not in {PolicyStatus.DRAFT, PolicyStatus.SIMULATED}:
        raise ValidationError("Cette Policy a changé ; actualisez-la avant de simuler.")
    now = timezone.now()
    fingerprint = policy_configuration_fingerprint(policy)
    if expected_configuration != fingerprint:
        raise ValidationError("La configuration a changé. Actualisez-la avant de simuler.")
    starts_at = now - timedelta(days=30)
    snapshot = simulate_policy(policy=policy, starts_at=starts_at, ends_at=now)
    if fingerprint != policy_configuration_fingerprint(policy):
        raise ValidationError("La configuration a changé pendant la simulation. Recommencez.")
    # The simulation is a preview, never a publication. Record the eligible state
    # only after the full owner simulation succeeds.
    RecognitionPolicy.objects.filter(pk=policy.pk).update(status=PolicyStatus.SIMULATED)
    audit_action(
        actor=actor, action="recognition.policy_simulated",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Simulation de {policy.version_key} enregistrée",
        before={"status": expected_status},
        after={
            "status": PolicyStatus.SIMULATED,
            **{key: snapshot[key] for key in ("signals", "matches", "objects", "projected_credits")
               if key in snapshot},
        },
        metadata={
            "reason": reason, "window_days": 30, "window_start": starts_at.isoformat(),
            "window_end": now.isoformat(), "configuration_v1": fingerprint,
        },
    )
    return snapshot


@transaction.atomic
def publish_policy_for_actor(*, actor, policy_id, expected_status, expected_configuration, reason):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
    reason = _reason(reason)
    # Serialise competing publications for all Recognition policies.
    list(RecognitionPolicy.objects.order_by("pk").select_for_update().values_list("pk", flat=True))
    policy = RecognitionPolicy.objects.get(pk=policy_id)
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_PUBLISH)
    if policy.status != expected_status or policy.status != PolicyStatus.SIMULATED:
        raise ValidationError("Cette Policy doit être simulée et son état vérifié avant publication.")
    review = policy_publication_review(actor=actor, policy=policy)
    if not review["current"]:
        raise ValidationError("La simulation enregistrée ne correspond pas à la configuration actuelle. Relancez la simulation avant de publier.")
    if expected_configuration != review["confirmation"]:
        raise ValidationError("La simulation ou la configuration a changé depuis votre confirmation. Vérifiez la simulation actuelle avant de publier.")
    now = timezone.now()
    cursor = RecognitionCursor.objects.select_for_update().filter(pk="recognition-v1").first()
    desired = policy.effective_from or now
    old_status = policy.status
    if cursor is not None:
        effective_from = _boundary(cursor=cursor, target=max(now, desired))
        next_status = PolicyStatus.SCHEDULED
    elif desired > now:
        effective_from = desired
        next_status = PolicyStatus.SCHEDULED
    else:
        effective_from = now
        next_status = PolicyStatus.ACTIVE

    if policy.effective_until and policy.effective_until <= effective_from:
        raise ValidationError("La fin de validité doit être postérieure à la prise d’effet calculée.")

    if next_status == PolicyStatus.ACTIVE:
        RecognitionPolicy.objects.filter(status=PolicyStatus.ACTIVE).exclude(pk=policy.pk).update(
            status=PolicyStatus.SUPERSEDED, effective_until=now
        )
    RecognitionPolicy.objects.filter(pk=policy.pk).update(
        status=next_status, effective_from=effective_from
    )
    audit_action(
        actor=actor, action="recognition.policy_published" if next_status == PolicyStatus.ACTIVE else "recognition.policy_scheduled",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Recognition {policy.version_key} : {next_status}",
        before={"status": old_status, "effective_from": policy.effective_from.isoformat() if policy.effective_from else None},
        after={"status": next_status, "effective_from": effective_from.isoformat()},
        metadata={
            "reason": reason,
            "simulation_audit_id": review["simulation_audit_id"],
            "configuration_v1": review["configuration_fingerprint"],
        },
    )
    return {"status": next_status, "effective_from": effective_from}


PREPARABLE_POLICY_STATUSES = frozenset({
    PolicyStatus.SCHEDULED, PolicyStatus.ACTIVE, PolicyStatus.SUPERSEDED, PolicyStatus.RETIRED,
})


def policy_draft_preparation_review(*, actor, source):
    """Describe a new draft, not a scheduled or effective policy."""
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    if source.status not in PREPARABLE_POLICY_STATUSES:
        raise ValidationError("Seule une version publiée ou historique peut servir de référence.")
    latest = RecognitionPolicy.objects.filter(code=source.code).aggregate(latest=Max("version"))["latest"]
    next_version = latest + 1
    if next_version > 2147483647:
        raise ValidationError("La limite des numéros de version est atteinte.")
    fingerprint = policy_configuration_fingerprint(source)
    confirmation = sha256(json.dumps(
        [str(actor.pk), str(source.pk), source.status, fingerprint, next_version],
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()
    return {"next_version": next_version, "confirmation": confirmation,
            "rule_count": source.rules.count()}


@transaction.atomic
def prepare_policy_draft(*, actor, source_id, confirmation, reason):
    """Clone a reviewed immutable version as a new, unplanned draft."""
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    reason = _reason(reason)
    # Same deterministic lock order as publication, before inspecting source/versions.
    list(RecognitionPolicy.objects.order_by("pk").select_for_update().values_list("pk", flat=True))
    source = RecognitionPolicy.objects.get(pk=source_id)
    review = policy_draft_preparation_review(actor=actor, source=source)
    if review["confirmation"] != confirmation:
        raise ValidationError("La référence ou le prochain numéro de version a changé. Réexaminez le brouillon.")
    try:
        with transaction.atomic():
            draft = RecognitionPolicy.objects.create(
                code=source.code, version=review["next_version"], name=source.name,
                description=source.description, parameters=deepcopy(source.parameters),
                standard_window_hours=source.standard_window_hours, status=PolicyStatus.DRAFT,
            )
            for rule in source.rules.all():
                RecognitionRule.objects.create(policy=draft, **{
                    field: deepcopy(getattr(rule, field)) for field in RULE_CONFIGURATION_FIELDS
                })
    except IntegrityError as exc:
        raise ValidationError("Le numéro de version a changé. Réexaminez le brouillon.") from exc
    audit_action(
        actor=actor, action="recognition.policy_draft_prepared",
        target_type="recognition_policy", target_id=draft.pk,
        summary=f"Brouillon {draft.version_key} préparé à partir de {source.version_key}",
        before={"source_version": source.version_key, "source_status": source.status},
        after={"status": PolicyStatus.DRAFT, "version": draft.version_key,
               "rule_count": review["rule_count"]},
        metadata={"reason": reason, "source_policy_id": str(source.pk)},
    )
    return draft


def reward_family_availability_review(*, actor, reward, activate, at=None):
    """Review current and projected owner catalogue selection, not holder eligibility."""
    from .models import RewardDefinition
    from .selectors import reward_family_candidate, reward_in_catalogue_period

    _require(actor, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)
    at = at or timezone.now()
    family = list(RewardDefinition.objects.filter(code=reward.code).order_by("version", "pk").values(
        "id", "version", "name", "is_active", "points_cost", "stock", "valid_from", "valid_until", "updated_at",
    ))
    current = reward_family_candidate(code=reward.code, at=at)
    projected = reward_family_candidate(code=reward.code, at=at, toggle_id=reward.pk, activate=activate)
    target_in_period = reward_in_catalogue_period(reward=reward, at=at)
    # The clock itself is not hashed: time crossing a relevant boundary changes
    # the actual current/projected selection or the target's period status.
    confirmation = sha256(json.dumps([
        "reward-family-availability", str(actor.pk), str(reward.pk), activate, family,
        str(current.pk) if current else None, str(projected.pk) if projected else None,
        target_in_period,
    ], cls=DjangoJSONEncoder, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"current": current, "projected": projected, "target_in_period": target_in_period,
            "observed_at": at, "confirmation": confirmation}


@transaction.atomic
def change_recognition_definition_availability(
    *, actor, kind, definition_id, expected_version, activate, reason, expected_family_review=None,
):
    """Safely pause/resume a governed definition, never edit ledger or fulfillment.

    Recognition remains the domain owner; publishing a policy and changing
    Reward/Achievement availability are different workflows.
    """
    from .models import AchievementDefinition, RewardDefinition
    options = {
        "reward": (RewardDefinition, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE),
        "achievement": (AchievementDefinition, PermissionCode.PLATFORM_RECOGNITION_ACHIEVEMENTS_MANAGE),
    }
    if kind not in options:
        raise ValidationError("Type de gouvernance Recognition non disponible.")
    model, permission = options[kind]
    _require(actor, permission)
    reason = _reason(reason)
    if kind == "reward":
        # The preparation workflow locks the family's earliest row first.
        # Use the same order and hold the existing family rows for the review.
        code = model.objects.filter(pk=definition_id).values_list("code", flat=True).first()
        if code is None:
            raise ValidationError("Cette récompense n’est plus disponible.")
        family = list(model.objects.select_for_update().filter(code=code).order_by("version", "pk"))
        obj = next((row for row in family if str(row.pk) == str(definition_id)), None)
        if obj is None:
            raise ValidationError("La famille de récompenses a changé.")
    else:
        obj = model.objects.select_for_update().get(pk=definition_id)
    _require(actor, permission)
    if obj.updated_at.isoformat() != expected_version:
        raise ValidationError("Cette définition a changé depuis son ouverture.")
    if obj.is_active == activate:
        raise ValidationError("La définition possède déjà cette disponibilité.")
    if kind == "reward" and expected_family_review is not None:
        review = reward_family_availability_review(actor=actor, reward=obj, activate=activate)
        if review["confirmation"] != expected_family_review:
            raise ValidationError("La sélection de la famille a changé. Réexaminez la conséquence avant de décider.")
    before = obj.is_active
    obj.is_active = activate
    obj.save(update_fields=["is_active", "updated_at"])
    audit_action(
        actor=actor,
        action=f"recognition.{kind}.{'activate' if activate else 'pause'}",
        target_type=f"recognition_{kind}", target_id=obj.pk,
        summary=f"Disponibilité Recognition {kind} modifiée",
        before={"active": before}, after={"active": obj.is_active},
        metadata={"reason": reason},
    )
    return obj


@transaction.atomic
def configure_credit_valuation(
    *, actor, expected_version, amount_per_credit, currency, activate, reason,
):
    """Audit an opt-in, server-owned indication; never authorize a payout."""
    from .models import RecognitionCreditValuation

    _require(actor, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)
    reason = _reason(reason)
    currency = (currency or "").strip().upper()
    try:
        per_credit = Decimal(str(amount_per_credit).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError("Montant par crédit non valide.") from exc
    if not per_credit.is_finite() or per_credit <= 0 or per_credit.as_tuple().exponent < -8:
        raise ValidationError("Valeur positive avec au maximum 8 décimales requise.")
    if per_credit >= Decimal("10000000000"):
        raise ValidationError("La valeur par crédit dépasse la limite autorisée.")
    if not (len(currency) == 3 and currency.isalpha() and currency.isascii()):
        raise ValidationError("La devise ISO doit avoir trois lettres.")

    current = RecognitionCreditValuation.objects.select_for_update().filter(pk=1).first()
    version = str(current.version) if current is not None else "0"
    if str(expected_version) != version:
        raise ValidationError("La configuration a changé ; actualisez avant de modifier.")
    before = {
        "active": current.is_active if current is not None else False,
        "currency": current.currency if current is not None else None,
        "amount_per_credit": str(current.amount_per_credit) if current is not None else None,
    }
    if current is None:
        current = RecognitionCreditValuation(pk=1)
    current.currency = currency
    current.amount_per_credit = per_credit
    current.is_active = bool(activate)
    current.version = int(version) + 1
    try:
        current.save()
    except IntegrityError as exc:
        raise ValidationError(
            "La configuration a changé ; actualisez avant de modifier."
        ) from exc
    audit_action(
        actor=actor,
        action="recognition.credit_valuation_configured",
        target_type="recognition_credit_valuation", target_id=str(current.pk),
        summary="Valorisation Recognition configurée",
        before=before,
        after={
            "active": current.is_active,
            "currency": current.currency,
            "amount_per_credit": str(current.amount_per_credit),
            "version": current.version,
        },
        metadata={"reason": reason},
    )
    return current
