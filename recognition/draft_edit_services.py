"""Owner-backed bounded DRAFT edits; no new rule language or publication."""
from copy import deepcopy
from hashlib import sha256
import json

from django.core.exceptions import ValidationError
from django.db import transaction

from authorization.constants import PermissionCode
from operations.services import audit_action

from .governance_services import (RULE_CONFIGURATION_FIELDS, _reason, _require,
    _policy_simulation_observation, policy_configuration_fingerprint)
from .models import PolicyStatus, RecognitionPolicy, RecognitionRule
from .policy_dsl import decimal_value
from .signal_contracts import NUMBER, NUMERIC_TYPES

POLICY_EDIT_FIELDS = ("name", "description", "standard_window_hours")
RULE_EDIT_FIELDS = ("name", "temporal_profile", "aggregation", "combination", "priority", "enabled")


def rule_has_numeric_constant(rule):
    expression = rule.measure
    return (isinstance(expression, dict) and expression.get("op") == "const"
            and expression.get("type", NUMBER) in NUMERIC_TYPES
            and "value" in expression)


def draft_edit_review(*, actor, policy, rule=None, allow_simulated=False):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    allowed_statuses = {PolicyStatus.DRAFT, PolicyStatus.SIMULATED} if allow_simulated else {PolicyStatus.DRAFT}
    if policy.status not in allowed_statuses:
        raise ValidationError("Cette version ne peut pas être modifiée dans cet atelier.")
    if rule is not None and rule.policy_id != policy.pk:
        raise ValidationError("La règle ne fait pas partie du brouillon.")
    fingerprint, recorded, current = _policy_simulation_observation(policy)
    proof_id = str(recorded.pk) if recorded else None
    confirmation = sha256(json.dumps(
        [str(actor.pk), str(policy.pk), str(rule.pk) if rule else None,
         policy.status, fingerprint, proof_id],
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()
    return {"confirmation": confirmation, "simulation_current": current, "simulation_id": proof_id,
            "configuration_fingerprint": fingerprint}


def draft_edit_confirmation(*, actor, policy, rule=None):
    # Copy/removal stay strictly DRAFT; scalar review opts in separately.
    return draft_edit_review(actor=actor, policy=policy, rule=rule)["confirmation"]


@transaction.atomic
def edit_policy_draft(*, actor, policy_id, rule_id=None, values, confirmation, reason):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    reason = _reason(reason)
    policy = RecognitionPolicy.objects.select_for_update().get(pk=policy_id)
    rule = None
    if rule_id is not None:
        rule = RecognitionRule.objects.filter(policy=policy, pk=rule_id).first()
        if rule is None:
            raise ValidationError("La règle ne fait pas partie du brouillon.")
    reviewed = draft_edit_review(actor=actor, policy=policy, rule=rule, allow_simulated=True)
    current = reviewed["confirmation"]
    if confirmation != current:
        raise ValidationError("Le brouillon a changé depuis son ouverture. Réexaminez-le.")
    fields = RULE_EDIT_FIELDS if rule else POLICY_EDIT_FIELDS
    allowed = set(fields)
    if rule and rule_has_numeric_constant(rule):
        allowed.add("constant_value")
    if set(values) != allowed:
        raise ValidationError("Champs d’édition non admis pour cette définition.")
    obj = rule or policy
    changed = [field for field in fields if getattr(obj, field) != values[field]]
    for field in changed:
        setattr(obj, field, values[field])
    if "constant_value" in allowed:
        value = decimal_value(values["constant_value"])
        if decimal_value(rule.measure["value"]) != value:
            rule.measure = {**deepcopy(rule.measure), "value": str(value)}
            changed.append("measure")
    if not changed:
        raise ValidationError("Aucune modification à enregistrer.")
    # Existing model validation, including the owner's closed Rule DSL and
    # immutable-policy checks, is applied before saving and again by save().
    obj.full_clean()
    obj.save(update_fields=[*changed, "updated_at"])
    after_review = draft_edit_review(actor=actor, policy=policy, rule=rule, allow_simulated=True)
    audit_action(
        actor=actor, action="recognition.policy_draft_edited",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Brouillon {policy.version_key} modifié",
        before={"configuration": current, "configuration_v1": reviewed["configuration_fingerprint"], "status": policy.status,
                "simulation_id": reviewed["simulation_id"], "simulation_current": reviewed["simulation_current"]},
        after={"configuration": after_review["confirmation"], "configuration_v1": after_review["configuration_fingerprint"],
               "status": policy.status,
               "simulation_id": after_review["simulation_id"], "simulation_current": after_review["simulation_current"],
               "changed_fields": changed},
        metadata={"reason": reason, "rule_id": str(rule.pk) if rule else None},
    )
    return policy

def rule_copy_confirmation(*, actor, policy, rule):
    """Separate review purpose; an edit confirmation cannot authorize a copy."""
    reviewed = draft_edit_confirmation(actor=actor, policy=policy, rule=rule)
    return sha256(f"rule-copy:{reviewed}".encode()).hexdigest()


@transaction.atomic
def copy_draft_rule(*, actor, policy_id, source_rule_id, code, name, confirmation, reason):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    reason = _reason(reason)
    policy = RecognitionPolicy.objects.select_for_update().get(pk=policy_id)
    source = policy.rules.filter(pk=source_rule_id).first()
    if source is None:
        raise ValidationError("La règle ne fait pas partie du brouillon.")
    reviewed = rule_copy_confirmation(actor=actor, policy=policy, rule=source)
    if reviewed != confirmation:
        raise ValidationError("Le brouillon a changé depuis son ouverture. Réexaminez-le.")
    before = policy_configuration_fingerprint(policy)
    fields = {field: deepcopy(getattr(source, field)) for field in RULE_CONFIGURATION_FIELDS}
    fields.update(code=code, name=name, enabled=False)
    copy = RecognitionRule(policy=policy, **fields)
    # Canonical model and closed DSL validation including code uniqueness.
    copy.save()
    audit_action(
        actor=actor, action="recognition.policy_rule_copied",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Règle désactivée préparée dans {policy.version_key}",
        before={"configuration": before},
        after={"configuration": policy_configuration_fingerprint(policy), "enabled": False},
        metadata={"reason": reason, "source_rule_id": str(source.pk), "copied_rule_id": str(copy.pk)},
    )
    return copy


def rule_removal_confirmation(*, actor, policy, rule):
    """Review only the removal of this exact rule from this exact DRAFT."""
    reviewed = draft_edit_confirmation(actor=actor, policy=policy, rule=rule)
    return sha256(f"rule-removal:{reviewed}".encode()).hexdigest()


@transaction.atomic
def remove_draft_rule(*, actor, policy_id, rule_id, confirmation, reason):
    from django.db.models import ProtectedError

    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    reason = _reason(reason)
    policy = RecognitionPolicy.objects.select_for_update().get(pk=policy_id)
    rule = policy.rules.filter(pk=rule_id).first()
    if rule is None:
        raise ValidationError("La règle ne fait pas partie du brouillon.")
    # The owner policy lock serializes ordinary rule edits and publication.
    # Revalidate both actor permission and current DRAFT configuration.
    if confirmation != rule_removal_confirmation(actor=actor, policy=policy, rule=rule):
        raise ValidationError("Le brouillon a changé depuis son ouverture. Réexaminez-le.")
    before = policy_configuration_fingerprint(policy)
    removed_id, code, name = rule.pk, rule.code, rule.name
    try:
        # Respect the canonical model guard and every protected historical reference.
        rule.delete()
    except ProtectedError as exc:
        raise ValidationError("Une référence historique protège cette règle. Elle ne peut pas être retirée.") from exc
    audit_action(
        actor=actor, action="recognition.policy_rule_removed",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Règle retirée du brouillon {policy.version_key}",
        before={"configuration": before, "rule_code": code, "rule_name": name},
        after={"configuration": policy_configuration_fingerprint(policy)},
        metadata={"reason": reason, "rule_id": str(removed_id)},
    )
    return policy


def schedule_confirmation_for_review(reviewed):
    """Use the existing reviewed state and bind its date input to the time zone."""
    from django.utils import timezone

    return sha256(json.dumps(["schedule", reviewed["confirmation"], timezone.get_current_timezone_name()],
        separators=(",", ":")).encode("utf-8")).hexdigest()


def draft_schedule_review(*, actor, policy):
    reviewed = draft_edit_review(actor=actor, policy=policy, allow_simulated=True)
    return {**reviewed, "confirmation": schedule_confirmation_for_review(reviewed)}


@transaction.atomic
def edit_policy_requested_start(*, actor, policy_id, effective_from, confirmation, reason):
    """Prepare only the requested start; publication computes the actual boundary."""
    from datetime import datetime
    from django.utils import timezone

    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    reason = _reason(reason)
    policy = RecognitionPolicy.objects.select_for_update().get(pk=policy_id)
    review = draft_schedule_review(actor=actor, policy=policy)
    if confirmation != review["confirmation"]:
        raise ValidationError("La version ou le fuseau horaire a changé. Relisez la préparation.")
    if effective_from is not None and (not isinstance(effective_from, datetime) or timezone.is_naive(effective_from)):
        raise ValidationError("La date souhaitée doit identifier un instant avec son fuseau horaire.")
    if policy.effective_from == effective_from:
        raise ValidationError("La date souhaitée n’a pas changé.")
    before = policy.effective_from.isoformat() if policy.effective_from else None
    policy.effective_from = effective_from
    policy.full_clean()
    policy.save(update_fields=["effective_from", "updated_at"])
    # Fingerprints describe persisted instants, not a transient local offset.
    policy.refresh_from_db()
    after = draft_schedule_review(actor=actor, policy=policy)
    audit_action(actor=actor, action="recognition.policy_requested_start_edited",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Date souhaitée de {policy.version_key} modifiée",
        before={"effective_from": before, "status": policy.status,
            "configuration_v1": review["configuration_fingerprint"],
            "simulation_id": review["simulation_id"], "simulation_current": review["simulation_current"]},
        after={"effective_from": policy.effective_from.isoformat() if policy.effective_from else None, "status": policy.status,
            "configuration_v1": after["configuration_fingerprint"],
            "simulation_id": after["simulation_id"], "simulation_current": after["simulation_current"]},
        metadata={"reason": reason})
    return policy
