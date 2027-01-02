"""Prepare a new inactive Reward version; owner availability remains separate."""
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
import json

from django import forms
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from authorization.constants import PermissionCode
from operations.services import audit_action

from .governance_services import _reason, _require
from .immutability import REWARD_PROTECTED_FIELDS
from .models import RewardDefinition

COPY_FIELDS = (
    "name", "description", "kind", "fulfillment", "eligibility",
    "beneficiary_allowed", "acceptance_required",
)
TERM_FIELDS = {"points_cost", "stock", "valid_from", "valid_until"}


class ExplicitInstantField(forms.Field):
    widget = forms.TextInput

    def to_python(self, value):
        value = str(value or "").strip()
        if not value:
            return None
        try:
            instant = parse_datetime(value)
        except ValueError:
            instant = None
        if instant is None or timezone.is_naive(instant) or not 16 <= len(value) <= 64:
            raise ValidationError("Indiquez une date, une heure et un fuseau explicites (ISO 8601).")
        return instant


class RewardPreparationForm(forms.Form):
    points_cost = forms.IntegerField(label="Coût en crédits", min_value=1, max_value=2**63-1)
    stock_mode = forms.ChoiceField(label="Stock de cette version", choices=(
        ("bounded", "Quantité définie"), ("unlimited", "Sans plafond de stock"),
    ))
    stock = forms.IntegerField(label="Quantité", required=False, min_value=0, max_value=2**31-1)
    valid_from = ExplicitInstantField(label="Disponible à partir de (ISO 8601, vide = aucune borne)",
                                      required=False, widget=forms.TextInput(attrs={"maxlength": 64}))
    valid_until = ExplicitInstantField(label="Disponible jusqu'au (ISO 8601, vide = aucune borne)",
                                       required=False, widget=forms.TextInput(attrs={"maxlength": 64}))

    @classmethod
    def from_reward(cls, source):
        return cls(initial={
            "points_cost": source.points_cost,
            "stock_mode": "bounded" if source.stock is not None else "unlimited",
            "stock": source.stock,
            "valid_from": source.valid_from.isoformat() if source.valid_from else "",
            "valid_until": source.valid_until.isoformat() if source.valid_until else "",
        })

    def clean(self):
        values = super().clean()
        mode = values.pop("stock_mode", None)
        quantity = values.get("stock")
        if mode == "bounded" and quantity is None:
            self.add_error("stock", "Indiquez la quantité de cette version.")
        elif mode == "unlimited" and quantity is not None:
            self.add_error("stock", "Retirez la quantité pour choisir un stock sans plafond.")
        start, end = values.get("valid_from"), values.get("valid_until")
        if start is not None and end is not None and end <= start:
            self.add_error("valid_until", "La fin doit être postérieure au début.")
        return values


def _fingerprint(source):
    values = {field: getattr(source, field) for field in (
        *REWARD_PROTECTED_FIELDS, "is_active", "updated_at",
    )}
    return sha256(json.dumps(values, cls=DjangoJSONEncoder, sort_keys=True,
                             separators=(",", ":")).encode()).hexdigest()


def reward_preparation_review(*, actor, source):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)
    next_version = RewardDefinition.objects.filter(code=source.code).aggregate(
        version=Max("version"),
    )["version"] + 1
    confirmation = sha256(json.dumps([
        "reward-version-preparation", str(actor.pk), str(source.pk), _fingerprint(source), next_version,
    ], separators=(",", ":")).encode()).hexdigest()
    return {"next_version": next_version, "confirmation": confirmation}


@transaction.atomic
def prepare_reward_version(*, actor, source_id, values, confirmation, reason):
    _require(actor, PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)
    reason = _reason(reason)
    if set(values) != TERM_FIELDS:
        raise ValidationError("Les conditions de la nouvelle version doivent être explicites.")
    if type(values["points_cost"]) is not int or not 1 <= values["points_cost"] <= 2**63-1:
        raise ValidationError("Le coût doit être un entier positif en crédits.")
    if values["stock"] is not None and (type(values["stock"]) is not int or not 0 <= values["stock"] <= 2**31-1):
        raise ValidationError("Le stock doit être une quantité admise ou explicitement sans plafond.")
    if any(value is not None and (not isinstance(value, datetime) or timezone.is_naive(value))
           for value in (values["valid_from"], values["valid_until"])):
        raise ValidationError("Les dates nécessitent un fuseau explicite.")

    # One stable row per code serializes version allocation, even when two
    # operators prepare from different historical versions. Re-read max after
    # taking the family lock. The unique owner constraint is a second guard.
    code = RewardDefinition.objects.filter(pk=source_id).values_list("code", flat=True).first()
    if code is None:
        raise ValidationError("La référence de récompense n'est plus disponible.")
    anchor = RewardDefinition.objects.filter(code=code).order_by("version", "pk").select_for_update().first()
    source = RewardDefinition.objects.filter(pk=source_id).select_for_update().first()
    if anchor is None or source is None or source.code != code:
        raise ValidationError("La famille de récompense a changé. Réexaminez-la.")
    review = reward_preparation_review(actor=actor, source=source)
    if review["confirmation"] != confirmation:
        raise ValidationError("La récompense ou ses versions ont changé. Réexaminez-les.")

    draft = RewardDefinition(
        code=source.code, version=review["next_version"], is_active=False,
        **{field: deepcopy(getattr(source, field)) for field in COPY_FIELDS}, **values,
    )
    try:
        with transaction.atomic():
            draft.save()
    except IntegrityError as exc:
        raise ValidationError("La version n'est plus disponible. Réexaminez la récompense.") from exc
    audit_action(
        actor=actor, action="recognition.reward_version_prepared", target_type="recognition_reward",
        target_id=draft.pk, summary="Nouvelle version de récompense préparée et inactive",
        before={"source_configuration": _fingerprint(source)},
        after={"configuration": _fingerprint(draft), "active": False, "version": draft.version},
        metadata={"reason": reason, "source_reward_id": str(source.pk), "source_version": source.version},
    )
    return draft
