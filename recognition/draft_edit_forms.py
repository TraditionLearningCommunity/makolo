"""Only owner-supported scalar configuration; existing DSL objects stay protected."""
from django import forms
from django.core.exceptions import ValidationError

from .draft_edit_services import POLICY_EDIT_FIELDS, RULE_EDIT_FIELDS, rule_has_numeric_constant
from .models import RecognitionPolicy, RecognitionRule
from .policy_dsl import ALLOWED_AGGREGATIONS, decimal_value


class DraftPolicyForm(forms.ModelForm):
    class Meta:
        model = RecognitionPolicy
        fields = POLICY_EDIT_FIELDS
        labels = {"name": "Nom", "description": "Description", "standard_window_hours": "Fenêtre standard (heures)"}


class DraftRuleForm(forms.ModelForm):
    aggregation = forms.ChoiceField(label="Agrégation", choices=[(x, x) for x in sorted(ALLOWED_AGGREGATIONS)])

    class Meta:
        model = RecognitionRule
        fields = RULE_EDIT_FIELDS
        labels = {"name": "Nom de la règle", "temporal_profile": "Profil temporel",
                  "combination": "Combinaison", "priority": "Priorité", "enabled": "Activée"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if rule_has_numeric_constant(self.instance):
            self.fields["constant_value"] = forms.CharField(label="Valeur constante de la mesure",
                max_length=120, initial=str(self.instance.measure["value"]))

    def clean(self):
        cleaned = super().clean()
        if "constant_value" in self.fields and "constant_value" in cleaned:
            try:
                decimal_value(cleaned["constant_value"])
            except ValidationError as exc:
                self.add_error("constant_value", exc)
        return cleaned


class DraftRuleCopyForm(forms.Form):
    code = forms.SlugField(label="Code distinct de la nouvelle règle", max_length=100)
    name = forms.CharField(label="Nom de la nouvelle règle", max_length=180)


class DraftPolicyScheduleForm(forms.Form):
    mode = forms.ChoiceField(label="Date souhaitée", choices=(
        ("date", "Choisir une date et une heure"),
        ("automatic", "Laisser la publication déterminer la première prise d’effet possible"),
    ), widget=forms.RadioSelect)
    effective_from = forms.DateTimeField(label="Date et heure locales", required=False,
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M:%S", attrs={"type": "datetime-local", "step": "1"}))

    def clean_effective_from(self):
        import re
        raw = self.data.get("effective_from") or ""
        # The HTML input is local time in the explicitly displayed time zone.
        # Offsets supplied through a different input format are not accepted.
        if raw and not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?", raw):
            raise ValidationError("Saisissez la date et l’heure dans le fuseau affiché.")
        return self.cleaned_data["effective_from"]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("mode") == "date" and not cleaned.get("effective_from"):
            self.add_error("effective_from", "Indiquez la date et l’heure souhaitées.")
        if cleaned.get("mode") == "automatic" and cleaned.get("effective_from"):
            self.add_error("effective_from", "Laissez la date vide pour une prise d’effet automatique.")
        return cleaned
