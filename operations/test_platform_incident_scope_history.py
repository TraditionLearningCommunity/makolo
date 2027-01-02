"""F13/F14/F20: follow canonical incident relations without global private search."""
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, Occurrence, OccurrenceTimingKind
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from events.models import Event, EventStatus, EventVisibility
from operations.incident_services import create_incident
from operations.models import IncidentCategory, OperationsIncident
from organizations.models import Organization


class IncidentScopeHistoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.operator = User.objects.create_user(username="scope-history-operator")
        self.holder = User.objects.create_user(username="scope-history-holder")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.activity = Activity.objects.create(owner_profile=self.holder, title="Activité liée de recette",
                                                description="Contenu privé non projeté", visibility="private")
        self.other_activity = Activity.objects.create(owner_profile=self.holder, title="Activité non liée de recette",
                                                      visibility="private")
        now = timezone.now()
        self.occurrence = Occurrence.objects.create(activity=self.activity, label="Séance liée de recette",
                                                    start_at=now, end_at=now + timedelta(hours=1))
        self.other_occurrence = Occurrence.objects.create(activity=self.activity, label="Autre séance",
                                                          start_at=now + timedelta(days=1),
                                                          end_at=now + timedelta(days=1, hours=1))
        self.linked = create_incident(actor=self.operator, title="Incident lié", category=IncidentCategory.OTHER,
                                      description="Recette synthétique", activity=self.activity,
                                      occurrence=self.occurrence)
        self.other = create_incident(actor=self.operator, title="Incident autre séance",
                                     category=IncidentCategory.OTHER, description="Recette synthétique",
                                     activity=self.activity, occurrence=self.other_occurrence)
        self.unrelated = create_incident(actor=self.operator, title="Incident indépendant",
                                         category=IncidentCategory.OTHER, description="Recette synthétique")
        self.client.force_login(self.operator)
        self.registry = reverse("operations:incidents")

    def test_canonical_context_and_complete_filtered_history(self):
        rows = OperationsIncident.objects.bulk_create([
            OperationsIncident(opened_by=self.operator, title=f"Situation liée {i}",
                               category=IncidentCategory.OTHER, description="Recette synthétique",
                               activity=self.activity, occurrence=self.occurrence)
            for i in range(32)
        ])
        detail = self.client.get(reverse("operations:incident-detail", args=[self.linked.pk]))
        self.assertContains(detail, "Activité liée de recette")
        self.assertContains(detail, "Séance liée de recette")
        self.assertNotContains(detail, "Contenu privé non projeté")
        self.assertContains(detail, f"target_type=occurrence&amp;target_id={self.occurrence.pk}")
        self.assertContains(detail, f"target_type=activity&amp;target_id={self.activity.pk}")
        ids = []
        params = {"target_type": "occurrence", "target_id": str(self.occurrence.pk), "category": "other"}
        for number, length in ((1, 30), (2, 3)):
            page = self.client.get(self.registry, {**params, "page": number})
            self.assertEqual(page.context["page_obj"].paginator.count, 33)
            self.assertEqual(len(page.context["incidents"]), length)
            self.assertIn("no-store", page["Cache-Control"])
            self.assertContains(page, "Activité liée de recette")
            self.assertContains(page, "Séance liée de recette")
            self.assertNotContains(page, "Contenu privé non projeté")
            self.assertNotContains(page, self.other.title)
            self.assertNotContains(page, self.unrelated.title)
            self.assertContains(page, f"target_id={self.occurrence.pk}")
            self.assertContains(page, 'name="target_type" value="occurrence"')
            self.assertContains(page, f'href="{self.registry}?target_type=occurrence&amp;target_id={self.occurrence.pk}"')
            ids.extend(row.pk for row in page.context["incidents"])
        self.assertEqual(set(ids), {self.linked.pk, *[row.pk for row in rows]})
        self.assertEqual(len(ids), len(set(ids)))
        activity = self.client.get(self.registry, {"target_type": "activity", "target_id": self.activity.pk})
        self.assertEqual(activity.context["page_obj"].paginator.count, 34)
        self.assertNotContains(activity, self.unrelated.title)

    def test_invalid_or_unrelated_target_never_broadens_or_loads_other_activity(self):
        for params in (
            {"target_type": "activity"}, {"target_id": self.activity.pk},
            {"target_type": "profile", "target_id": self.holder.pk},
            {"target_type": "occurrence", "target_id": "bad"},
        ):
            page = self.client.get(self.registry, params)
            self.assertTrue(page.context["invalid_filter"])
            self.assertEqual(page.context["page_obj"].paginator.count, 0)
            self.assertNotContains(page, self.linked.title)
        for target in (self.other_activity.pk, uuid4()):
            page = self.client.get(self.registry, {"target_type": "activity", "target_id": target})
            self.assertEqual(page.context["page_obj"].paginator.count, 0)
            self.assertNotContains(page, "Activité non liée de recette")
        self.client.force_login(self.holder)
        self.assertEqual(self.client.get(self.registry, {"target_type": "activity", "target_id": self.activity.pk}).status_code, 403)
        self.client.force_login(self.operator)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(self.registry, {"target_type": "occurrence", "target_id": self.occurrence.pk}).status_code, 403)

    def test_space_investigation_links_to_owner_history(self):
        space = Organization.objects.create(name="Espace incident de recette", created_by=self.holder)
        incident = create_incident(actor=self.operator, title="Incident espace lié", category=IncidentCategory.OTHER,
                                   description="Recette synthétique", organization=space)
        page = self.client.get(reverse("platform_web:investigation-space", args=[space.pk]))
        self.assertContains(page, f"target_type=organization&amp;target_id={space.pk}")
        history = self.client.get(self.registry, {"target_type": "organization", "target_id": space.pk})
        self.assertEqual([row.pk for row in history.context["incidents"]], [incident.pk])


    def test_legacy_event_history_and_date_only_occurrence_keep_exact_scope(self):
        start = timezone.now() + timedelta(days=2)
        event = Event.objects.create(organizer=self.holder, title="Événement de recette",
                                     status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
                                     start_at=start, end_at=start + timedelta(hours=2))
        event_incident = create_incident(actor=self.operator, title="Incident événement lié",
                                         category=IncidentCategory.EVENT, description="Recette synthétique",
                                         event=event)
        page = self.client.get(reverse("platform_web:investigation-event", args=[event.pk]))
        self.assertContains(page, f"target_type=event&amp;target_id={event.pk}")
        history = self.client.get(self.registry, {"target_type": "event", "target_id": event.pk})
        self.assertEqual([row.pk for row in history.context["incidents"]], [event_incident.pk])
        self.assertContains(history, "Événement de recette")

        date_only = Occurrence.objects.create(activity=self.activity, label="Journée de recette",
                                              start_date=start.date(), timing_kind=OccurrenceTimingKind.DATE_ONLY)
        incident = create_incident(actor=self.operator, title="Incident sans heure",
                                   category=IncidentCategory.OTHER, description="Recette synthétique",
                                   activity=self.activity, occurrence=date_only)
        self.assertIsNone(date_only.start_at)
        detail = self.client.get(reverse("operations:incident-detail", args=[incident.pk]))
        self.assertContains(detail, "Journée de recette")
        self.assertNotContains(detail, "à 00:00")
