"""Scoped Activity/Occurrence continuation to the existing incident owner."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, Occurrence, OccurrenceTimingKind
from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from events.models import Event
from operations.incident_services import create_incident
from operations.models import IncidentCategory
from organizations.models import Organization


class InvestigationContinuationTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="investigation-continuation")
        self.holder = get_user_model().objects.create_user(username="continuation-holder")
        self.mandate = grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.space = Organization.objects.create(name="Espace de recette", created_by=self.holder)
        self.other = Organization.objects.create(name="Espace distinct", created_by=self.holder)
        self.client.force_login(self.operator)

    def test_activity_continuation_and_events_are_scoped_and_actionable(self):
        activities = Activity.objects.bulk_create([
            Activity(space=self.space, title=f"Activité synthétique {i:02d}", slug=f"recipe-{i}", visibility="private",
                     description="Description privée non projetée") for i in range(35)
        ])
        unrelated = Activity.objects.create(space=self.other, title="Autre activité non liée",
                                            visibility="private")
        personal = Activity.objects.create(owner_profile=self.holder, title="Activité personnelle non liée")
        now = timezone.now()
        events = [
            Event.objects.create(title=f"Événement synthétique {i:02d}", organizer=self.holder,
                                 organization=self.space, start_at=now + timedelta(days=i))
            for i in range(32)
        ]
        foreign_event = Event.objects.create(title="Événement autre espace", organizer=self.holder,
                                             organization=self.other, start_at=now)
        incident = create_incident(actor=self.operator, title="Incident lié activité", category=IncidentCategory.OTHER,
                                   description="Recette", activity=activities[-1])
        create_incident(actor=self.operator, title="Incident étranger", category=IncidentCategory.OTHER,
                        description="Recette", activity=unrelated)
        url = reverse("platform_web:investigation-space", args=[self.space.pk])
        activity_ids, event_ids, query_counts = [], [], []
        # Warm unrelated permission/template caches before comparing page sizes.
        self.client.get(url)
        for number in range(1, 4):
            with CaptureQueriesContext(connection) as captured:
                response = self.client.get(url, {"activity_page": number, "event_page": min(number, 2)})
            query_counts.append(len(captured))
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(response.context["activity_page"].paginator.count, 67)
            self.assertEqual(response.context["event_page"].paginator.count, 32)
            self.assertNotContains(response, unrelated.title)
            self.assertNotContains(response, personal.title)
            self.assertNotContains(response, foreign_event.title)
            self.assertNotContains(response, "Description privée non projetée")
            activity_ids.extend(item.pk for item in response.context["activity_rows"])
            if number <= 2:
                event_ids.extend(item.pk for item in response.context["event_rows"])
            for item in response.context["activity_rows"]:
                self.assertIn("description", item.get_deferred_fields())
            for item in response.context["event_rows"]:
                self.assertIn("description", item.activity.get_deferred_fields())
                self.assertFalse(getattr(item.activity, "_prefetched_objects_cache", {}))
        self.assertLessEqual(max(query_counts) - min(query_counts), 4,
                             "La projection ne doit pas requêter chaque Activity ou Event.")
        self.assertCountEqual(activity_ids, [row.pk for row in activities] + [event.activity_id for event in events])
        self.assertCountEqual(event_ids, [event.pk for event in events])
        detail = self.client.get(url, {"activity_page": 2, "event_page": 2})
        self.assertContains(detail, reverse("platform_web:space-decision", args=[self.space.pk]))
        self.assertContains(detail, "activity_page=3&amp;event_page=2")
        self.assertContains(detail, f"target_type=activity&amp;target_id={activities[-1].pk}")
        register = self.client.get(reverse("operations:incidents"), {
            "target_type": "activity", "target_id": activities[-1].pk})
        self.assertEqual([row.pk for row in register.context["incidents"]], [incident.pk])
        self.assertNotContains(register, "Incident étranger")

    def test_occurrence_continuation_and_date_only_scope(self):
        start = timezone.now() + timedelta(days=1)
        event = Event.objects.create(title="Événement de recette", organizer=self.holder,
                                     organization=self.space, start_at=start)
        others = Event.objects.create(title="Événement distinct", organizer=self.holder,
                                      organization=self.other, start_at=start)
        foreign = Occurrence.objects.create(activity=others.activity, label="Séance étrangère",
            start_date=start.date(), timing_kind=OccurrenceTimingKind.DATE_ONLY)
        rows = [
            Occurrence.objects.create(activity=event.activity, label=f"Séance {i:02d}",
                start_date=start.date() + timedelta(days=i), timing_kind=OccurrenceTimingKind.DATE_ONLY)
            for i in range(35)
        ]
        linked = create_incident(actor=self.operator, title="Incident sans heure", category=IncidentCategory.OTHER,
            description="Recette", activity=event.activity, occurrence=rows[0])
        create_incident(actor=self.operator, title="Autre séance de recette", category=IncidentCategory.OTHER,
            description="Recette", activity=event.activity, occurrence=rows[-1])
        url = reverse("platform_web:investigation-event", args=[event.pk])
        ids, query_counts = [], []
        self.client.get(url)
        for number in (1, 2):
            with CaptureQueriesContext(connection) as captured:
                response = self.client.get(url, {"occurrence_page": number})
            query_counts.append(len(captured))
            self.assertEqual(response.context["occurrence_page"].paginator.count,
                             event.activity.occurrences.count())
            self.assertNotContains(response, foreign.label)
            self.assertContains(response, "heure non fixée")
            self.assertNotContains(response, "à 00:00")
            ids.extend(item.pk for item in response.context["occurrence_rows"])
        self.assertLessEqual(max(query_counts) - min(query_counts), 4,
                             "La projection ne doit pas requêter chaque Occurrence.")
        self.assertCountEqual(ids, list(event.activity.occurrences.values_list("pk", flat=True)))
        last = self.client.get(url, {"occurrence_page": 2})
        self.assertContains(last, f"target_type=occurrence&amp;target_id={rows[0].pk}")
        history = self.client.get(reverse("operations:incidents"), {
            "target_type": "occurrence", "target_id": rows[0].pk})
        self.assertEqual([row.pk for row in history.context["incidents"]], [linked.pk])

    def test_owner_register_and_investigation_require_same_operator_authority(self):
        curator = get_user_model().objects.create_user(username="investigation-limited")
        grant_platform_role(profile=curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        url = reverse("platform_web:investigation-space", args=[self.space.pk])
        self.client.force_login(curator)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(reverse("operations:incidents"),
            {"target_type": "activity", "target_id": self.space.pk}).status_code, 403)
        self.client.force_login(self.operator)
        revoke_mandate(mandate=self.mandate)
        self.assertEqual(self.client.get(url).status_code, 403)
