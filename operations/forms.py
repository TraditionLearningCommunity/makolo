from django import forms
from django.contrib.auth import get_user_model

from activities.models import Activity, Occurrence
from events.models import Event
from organizations.models import SpaceLifecycle

from .models import OperationsIncident


User = get_user_model()


class OperationsIncidentCreateForm(forms.ModelForm):
    class Meta:
        model = OperationsIncident
        fields = [
            "title",
            "category",
            "severity",
            "organization",
            "activity",
            "occurrence",
            "event",
            "description",
            "assigned_to",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = User.objects.filter(is_staff=True, is_active=True).order_by("email")
        self.fields["activity"].queryset = Activity.objects.select_related("space").order_by("space__name", "title")
        self.fields["occurrence"].queryset = Occurrence.objects.select_related("activity", "activity__space").order_by("-start_at")
        self.fields["event"].queryset = Event.objects.select_related("organization", "activity").order_by("-created_at")


class OperationsIncidentUpdateForm(forms.ModelForm):
    expected_version = forms.CharField(max_length=100, widget=forms.HiddenInput())

    class Meta:
        model = OperationsIncident
        fields = ["status", "severity", "assigned_to", "resolution"]
        widgets = {"resolution": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = User.objects.filter(is_staff=True, is_active=True).order_by("email")
        if self.instance.updated_at is not None:
            self.initial.setdefault("expected_version", self.instance.updated_at.isoformat())


class OrganizationReviewForm(forms.Form):
    status = forms.ChoiceField(choices=SpaceLifecycle.choices)
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), max_length=2000)


class EventModerationForm(forms.Form):
    ACTIONS = [
        ("unlist", "Retirer de la découverte publique"),
        ("private", "Rendre privé"),
        ("cancel", "Annuler l'événement"),
        ("restore_public", "Restaurer la visibilité publique"),
    ]
    action = forms.ChoiceField(choices=ACTIONS)
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), max_length=2000)
