"""Real Platform moderation-route continuation, independent of mutation policy."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from authorization.services import revoke_mandate
from events.models import Event, EventStatus, EventVisibility
from organizations.models import Organization
from operations.models import ModerationCase, ModerationStatus, ModerationTarget
from operations.selectors import get_operations_organizations


class ModerationQueueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.operator = user.objects.create_user(
            username="moderation-operator", first_name="Fixture", last_name="Operator",
            email="moderation-secret@example.test",
        )
        cls.mandate = grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        cls.staff = user.objects.create_user(username="technical-only", is_staff=True)
        cls.curator = user.objects.create_user(username="curator-only")
        grant_platform_role(profile=cls.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        cls.organization = Organization.objects.create(
            name="Fixture moderation organisation", slug="fixture-moderation-org", created_by=cls.operator,
        )
        now = timezone.now()
        cls.event = Event.objects.create(
            organizer=cls.operator, organization=cls.organization, title="Fixture event unique",
            status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
            start_at=now + timedelta(days=1), end_at=now + timedelta(days=1, hours=1),
        )
        cls.active = ModerationCase.objects.bulk_create([
            ModerationCase(
                target_type=ModerationTarget.ORGANIZATION, organization=cls.organization,
                status=ModerationStatus.OPEN, reason=f"Fixture dossier {n:03}", opened_by=cls.operator,
            ) for n in range(105)
        ])
        ModerationCase.objects.filter(pk__in=[case.pk for case in cls.active]).update(created_at=now)
        cls.reviewing = ModerationCase.objects.create(
            target_type=ModerationTarget.ORGANIZATION, organization=cls.organization,
            status=ModerationStatus.REVIEWING, reason="Fixture review", opened_by=cls.operator,
        )
        cls.historical = ModerationCase.objects.create(
            target_type=ModerationTarget.EVENT, event=cls.event, organization=cls.organization,
            status=ModerationStatus.ACTIONED, reason="Fixture completed", outcome="Fixture decision",
            opened_by=cls.operator, closed_at=now,
        )
        cls.missing = ModerationCase.objects.create(
            target_type=ModerationTarget.EVENT, status=ModerationStatus.DISMISSED,
            reason="Fixture missing target", opened_by=cls.operator, closed_at=now,
        )

    def setUp(self):
        self.url = reverse("operations:moderation")
        self.client.force_login(self.operator)

    def test_full_continuation_and_exact_source_filter(self):
        seen = []
        for number in range(1, 5):
            response = self.client.get(self.url, {"status": "open", "target": "organization", "q": "Fixture moderation", "page": number})
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertContains(response, 'hx-history="false"')
            self.assertContains(response, reverse("platform_web:operations"))
            self.assertNotContains(response, self.operator.email)
            self.assertEqual(response.context["page_obj"].paginator.count, 105)
            seen.extend(case.pk for case in response.context["cases"])
            if number == 1:
                self.assertContains(response, "status=open&amp;target=organization&amp;q=Fixture+moderation&amp;page=2")
            if number == 4:
                self.assertFalse(response.context["page_obj"].has_next())
                self.assertEqual(len(response.context["cases"]), 15)
        self.assertEqual(len(seen), 105)
        self.assertEqual(len(set(seen)), 105)
        self.assertEqual(set(seen), {case.pk for case in self.active})

    def test_default_and_historical_targets_and_canonical_investigation(self):
        default = self.client.get(self.url)
        self.assertEqual(default.context["page_obj"].paginator.count, 106)
        all_cases = self.client.get(self.url, {"status": "all"})
        self.assertEqual(all_cases.context["page_obj"].paginator.count, 108)
        event = self.client.get(self.url, {"status": "actioned", "target": "event", "q": "Fixture event"})
        self.assertEqual([row.pk for row in event.context["cases"]], [self.historical.pk])
        target_url = reverse("platform_web:investigation-event", args=[self.event.pk])
        self.assertContains(event, target_url)
        self.assertEqual(self.client.get(target_url).status_code, 200)
        organization = self.client.get(self.url, {"status": "reviewing"})
        target_url = reverse("platform_web:investigation-space", args=[self.organization.pk])
        self.assertContains(organization, target_url)
        self.assertEqual(self.client.get(target_url).status_code, 200)
        self.assertContains(event, "Fixture decision")
        missing = self.client.get(self.url, {"status": "dismissed"})
        self.assertContains(missing, "Cible indisponible")
        self.assertNotContains(missing, "Examiner la cible")
        self.assertEqual(ModerationCase.objects.count(), 108)

    def test_invalid_filter_and_restricted_link_and_revocation(self):
        for params in ({"status": "fake"}, {"target": "fake"}, {"q": "x" * 101}):
            response = self.client.get(self.url, params)
            self.assertContains(response, "Critères non valides")
            self.assertEqual(response.context["cases"], [])
        with patch("operations.views.get_operations_organizations", return_value=get_operations_organizations(self.operator).none()):
            response = self.client.get(self.url, {"status": "reviewing"})
        self.assertEqual(len(response.context["cases"]), 1)
        self.assertNotContains(response, "Examiner la cible")
        for actor in (self.staff, self.curator):
            self.client.force_login(actor)
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.operator)
        revoke_mandate(mandate=self.mandate, actor=self.operator)
        self.assertEqual(self.client.get(self.url, {"page": 2}).status_code, 403)
        self.assertEqual(self.client.get(reverse("platform_web:investigation-space", args=[self.organization.pk])).status_code, 403)
