"""Actor context and territory of readiness remain independent owner facts."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from access.models import AccessStatus, AccessUse
from access.services import issue_access
from activities.models import Activity, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization


class ActorScopedReadinessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="scope536-owner")
        self.actor = User.objects.create_user(username="scope536-multi")
        self.outside = User.objects.create_user(username="scope536-outsider")
        self.space = Organization.objects.create(name="Organisation porteuse", slug="scope536-owner-space", created_by=self.owner)
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.other = Organization.objects.create(name="Organisation bénéficiaire", slug="scope536-beneficiary-space", created_by=self.actor)
        self.activity = Activity.objects.create(space=self.space, created_by=self.owner, title="Occurrence partagée")
        self.occurrence = Occurrence.objects.create(activity=self.activity, status=OccurrenceStatus.SCHEDULED,
            start_at=timezone.now()-timedelta(minutes=5), end_at=timezone.now()+timedelta(hours=1), live_enabled=True)
        self.journey = Journey.objects.create(initiated_by=self.actor, beneficiary=self.actor,
            activity=self.activity, occurrence=self.occurrence, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED)
        self.access = issue_access(beneficiary=self.actor, activity=self.activity, occurrence=self.occurrence, journey=self.journey)
        self.mandate = grant_activity_role(profile=self.actor, activity=self.activity, role=SystemRoleCode.ACTIVITY_OPERATIONS_MANAGER, granted_by=self.owner)
        self.readiness = reverse("operations_api:occurrence-readiness", args=[self.occurrence.pk])
        self.day = reverse("operations_api:occurrence-experience-day-of", args=[self.occurrence.pk])
        self.live = reverse("operations_api:occurrence-experience-live", args=[self.occurrence.pk])
        self.client.force_login(self.actor)

    def projection(self, path=None, space=None):
        response = self.client.get(path or self.day, {"actor_space": space.pk} if space else {})
        self.assertEqual(response.status_code, 200)
        return response.json()["data"]

    @staticmethod
    def readiness_depth(projection):
        return next(item for item in projection["depths"] if item["kind"] == "readiness")

    def test_personal_and_space_do_not_mix_participation_in_day_of_or_live(self):
        for path in (self.day, self.live):
            personal = self.projection(path)
            self.assertTrue(personal["relations"]["participant"])
            self.assertTrue(personal["relations"]["organizer"])
            self.assertIn("participant", personal["sections"])
            collective = self.projection(path, self.space)
            self.assertFalse(collective["relations"]["participant"])
            self.assertNotIn("participant", collective["sections"])
            self.assertNotIn("participant", {item["territory"] for item in collective["depths"]})
            self.assertNotIn("participant", {item["territory"] for item in collective["actions"]})
            self.assertTrue(collective["relations"]["organizer"])
            self.assertNotIn(str(self.access.pk), str(collective))
        personal = self.client.get(reverse("core:participant-occurrence-day-of", args=[self.occurrence.pk]))
        self.assertEqual(personal.status_code, 200)
        self.assertTrue(personal.context["projection"]["relations"]["participant"])
        collective = self.client.get(reverse("organizations:space-occurrence-day-of", args=[self.space.slug, self.occurrence.pk]))
        self.assertEqual(collective.status_code, 200)
        self.assertNotIn("participant", collective.context["projection"]["sections"])

    def test_web_readiness_rows_follow_personal_or_organizer_depth(self):
        personal = self.client.get(reverse("core:participant-occurrence-depth", args=[self.occurrence.pk, "readiness"]))
        self.assertEqual(personal.status_code, 200)
        self.assertEqual(personal.context["depth"]["territory"], "participant")
        keys = {row["key"] for row in personal.context["rows"]}
        self.assertIn("operations.access.me", keys)
        self.assertNotIn("operations.authority", keys)
        self.assertContains(personal, "Votre accès est exploitable.")
        collective = self.client.get(reverse("organizations:space-occurrence-depth", args=[self.space.slug, self.occurrence.pk, "readiness"]))
        self.assertEqual(collective.status_code, 200)
        self.assertEqual(collective.context["depth"]["territory"], "organizer")
        keys = {row["key"] for row in collective.context["rows"]}
        self.assertIn("operations.authority", keys)
        self.assertNotIn("operations.access.me", keys)
        self.assertNotContains(collective, "Votre accès est exploitable.")

    def test_scoped_api_readiness_preserves_legacy_and_rejects_mismatched_context(self):
        legacy = self.client.get(self.readiness)
        self.assertEqual(legacy.status_code, 200)
        self.assertNotEqual(legacy.json()["perspective"], "participant")
        personal_depth = self.readiness_depth(self.projection())
        self.assertEqual(personal_depth["read_path"], self.readiness)
        personal = self.client.get(personal_depth["scoped_read_path"])
        self.assertEqual(personal.status_code, 200)
        self.assertEqual(personal.json()["perspective"], "participant")
        self.assertIn("no-store", personal["Cache-Control"])
        keys = {row["key"] for row in personal.json()["contributors"]}
        self.assertIn("operations.access.me", keys)
        self.assertNotIn("operations.authority", keys)
        collective_depth = self.readiness_depth(self.projection(space=self.space))
        self.assertEqual(collective_depth["read_path"], self.readiness)
        collective = self.client.get(collective_depth["scoped_read_path"])
        self.assertEqual(collective.status_code, 200)
        self.assertIn("operations.authority", {row["key"] for row in collective.json()["contributors"]})
        self.assertNotIn("operations.access.me", {row["key"] for row in collective.json()["contributors"]})
        self.assertEqual(collective.json()["territory"], "organizer")
        self.assertEqual(collective.json()["actor_space_id"], str(self.space.pk))
        self.assertIn("no-store", collective["Cache-Control"])
        # Cumulative personal organizer territory remains independently available.
        personal_org = self.client.get(self.readiness, {"territory": "organizer"})
        self.assertEqual(personal_org.status_code, 200)
        self.assertIn("operations.authority", {row["key"] for row in personal_org.json()["contributors"]})
        for params in ({"territory":"participant","actor_space":self.space.pk},
                       {"territory":"organizer","actor_space":self.other.pk},
                       {"territory":"platform"}, {"territory":"invented"},
                       {"territory":"organizer","actor_space":"wrong"}):
            self.assertEqual(self.client.get(self.readiness, params).status_code, 404)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(personal_depth["scoped_read_path"]).status_code, 404)
        self.assertEqual(self.client.get(collective_depth["scoped_read_path"]).status_code, 404)

    def test_revocation_keeps_participant_and_removes_space_readiness(self):
        revoke_mandate(mandate=self.mandate, actor=self.owner)
        personal = self.projection()
        self.assertTrue(personal["relations"]["participant"])
        self.assertFalse(personal["relations"]["organizer"])
        self.assertEqual(self.client.get(self.day, {"actor_space":self.space.pk}).status_code, 404)
        self.assertEqual(self.client.get(self.readiness, {"territory":"organizer", "actor_space":self.space.pk}).status_code,404)
        self.assertEqual(self.client.get(self.readiness, {"territory":"participant"}).status_code,200)
        self.access.refresh_from_db()
        self.assertEqual(self.access.status, AccessStatus.VALID)
        self.assertFalse(AccessUse.objects.exists())

    def test_space_actor_does_not_inherit_platform_authority(self):
        staff = get_user_model().objects.create_superuser(username="scope536-staff", email="scope536-staff@example.test", password="SyntheticPass2026!")
        grant_activity_role(profile=staff, activity=self.activity, role=SystemRoleCode.ACTIVITY_SCANNER, granted_by=self.owner)
        self.client.force_login(staff)
        personal = self.projection()
        self.assertTrue(personal["relations"]["platform"])
        platform_depth = self.readiness_depth(personal)
        self.assertEqual(platform_depth["territory"], "platform")
        platform_readiness = self.client.get(platform_depth["scoped_read_path"])
        self.assertEqual(platform_readiness.status_code, 200)
        self.assertEqual(platform_readiness.json()["territory"], "platform")
        collective = self.projection(space=self.space)
        self.assertFalse(collective["relations"]["platform"])
        self.assertNotIn("platform", collective["sections"])
        self.assertNotIn("organizer", collective["sections"])
        self.assertNotIn("operations_manage", collective["capabilities"])
        self.assertIn("scanner", collective["capabilities"])
        self.assertNotIn("readiness", {item["kind"] for item in collective["depths"]})
        self.assertEqual(self.client.get(self.readiness, {"territory":"platform", "actor_space":self.space.pk}).status_code,404)

    def test_beneficiary_space_has_own_journey_not_viewers_personal_right(self):
        grant_space_role(profile=self.actor, space=self.other, role=SystemRoleCode.SPACE_OWNER, granted_by=self.actor)
        institutional = Journey.objects.create(initiated_by=self.actor, beneficiary_space=self.other,
            activity=self.activity, occurrence=self.occurrence, workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED)
        selected = self.projection(space=self.other)
        self.assertTrue(selected["relations"]["institutional_beneficiary"])
        self.assertFalse(selected["relations"]["participant"])
        self.assertFalse(selected["relations"]["organizer"])
        self.assertEqual([row["id"] for row in selected["sections"]["institutional"]], [str(institutional.pk)])
        self.assertNotIn(str(self.access.pk), str(selected))
        self.assertEqual(self.client.get(self.readiness, {"territory":"participant", "actor_space":self.other.pk}).status_code,404)
