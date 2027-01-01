"""Owner-backed bounded DRAFT edits; no new rule language or publication."""
from copy import deepcopy
from hashlib import sha256
import json

from django.core.exceptions import ValidationError
from django.db import transaction

from authorization.constants import PermissionCode
from operations.services import audit_action

from .governance_services import RULE_CONFIGURATION_FIELDS, _reason, _require, policy_configuration_fingerprint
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


def draft_edit_confirmation(*, actor, policy, rule=None):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_POLICY_MANAGE)
    if policy.status != PolicyStatus.DRAFT:
        raise ValidationError("Seul un brouillon peut être modifié dans cet atelier.")
    if rule is not None and rule.policy_id != policy.pk:
        raise ValidationError("La règle ne fait pas partie du brouillon.")
    return sha256(json.dumps(
        [str(actor.pk), str(policy.pk), str(rule.pk) if rule else None,
         policy_configuration_fingerprint(policy)],
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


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
    current = draft_edit_confirmation(actor=actor, policy=policy, rule=rule)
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
    audit_action(
        actor=actor, action="recognition.policy_draft_edited",
        target_type="recognition_policy", target_id=policy.pk,
        summary=f"Brouillon {policy.version_key} modifié",
        before={"configuration": current},
        after={"configuration": draft_edit_confirmation(actor=actor, policy=policy, rule=rule),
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
