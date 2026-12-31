"""Opt-in Now data recipe tests: no actual user database is involved."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from activities.models import Activity, Occurrence
from demo_seed.common import SeedContext, stable_uuid
from demo_seed.mobile_mature_now import (
    NOW_PREFIX, NOW_PROVIDER_SLUG, NOW_SPACE_SLUG,
    collect_mobile_mature_now_report, enrich_mobile_mature_now,
)
from demo_seed.mobile_mature_universe import _principal, _support_users
from journeys.collaboration_models import JourneyArtifact
from journeys.models import Journey, JourneyStatus, WorkflowKind
from journeys.services import cancel_journey, create_journey
from journeys.selectors import now_artifact_previews_for_beneficiary
from operations.occurrence_live import resolve_occurrence_live
from organizations.models import Organization
from payments.models import Payment, PaymentObligation
from social.models import ActionProposal
from conversations.point_models import ConversationPoint


class MobileMatureNowSeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.primary = _principal(SeedContext(
            as_of=timezone.now(), scale="beta", demo_password="Synthetic-only-seed-test",
        ))
        cls.owner, cls.curator = _support_users()
        cls.old_activity = Activity.objects.create(
            owner_profile=cls.primary, created_by=cls.primary,
            title="Engagement préexistant à conserver",
        )
        cls.old_journey = create_journey(
            initiated_by=cls.primary, beneficiary=cls.primary,
            activity=cls.old_activity, workflow=WorkflowKind.REGISTRATION,
        )
        cls.old_journey = cancel_journey(journey=cls.old_journey, actor=cls.primary)
        cls.password = cls.primary.password
        cls.primary, cls.space, cls.created = enrich_mobile_mature_now()
        # The owner storage is deliberately outside MEDIA_ROOT. Remove only
        # the generated files from this test case, not any directory or fixture.
        for artifact in JourneyArtifact.objects.filter(
            journey__activity_id=stable_uuid(f"{NOW_PREFIX}-prepare-0"),
        ):
            cls.addClassCleanup(artifact.file.storage.delete, artifact.file.name)

    def test_owner_facts_additive_and_no_real_payment(self):
        self.assertTrue(self.created)
        provider = Organization.objects.get(slug=NOW_PROVIDER_SLUG)
        self.assertEqual(self.space.slug, NOW_SPACE_SLUG)
        self.assertEqual(self.space.created_by_id, self.primary.pk)
        self.assertGreaterEqual(Journey.objects.filter(
            activity__space=provider, beneficiary=self.primary,
            status__in=[JourneyStatus.CONFIRMED, JourneyStatus.PENDING_APPROVAL],
        ).count(), 50)
        self.assertEqual(ActionProposal.objects.filter(
            client_reference__startswith=f"{NOW_PREFIX}-proposal-",
        ).count(), 12)
        self.assertEqual(ConversationPoint.objects.filter(
            client_reference__startswith=f"{NOW_PREFIX}-point-",
        ).count(), 13)
        self.assertEqual(PaymentObligation.objects.filter(
            payer_space=self.space, source_key__startswith=f"{NOW_PREFIX}-obligation-",
        ).count(), 12)
        media_journey = Journey.objects.get(activity_id=stable_uuid(f"{NOW_PREFIX}-prepare-0"),
                                            beneficiary=self.primary)
        media = list(now_artifact_previews_for_beneficiary(self.primary, [media_journey.pk]))
        self.assertEqual({item.mime_type for item in media}, {"image/png", "application/pdf", "text/plain"})
        self.assertFalse(now_artifact_previews_for_beneficiary(self.owner, [media_journey.pk]).exists())
        live_occurrences = Occurrence.objects.filter(
            activity__space=provider, activity__slug__startswith=f"{NOW_PREFIX}-live-",
        )
        self.assertEqual(sorted(
            resolve_occurrence_live(occurrence=row, actor=self.primary)["next_action"]["type"]
            for row in live_occurrences
        ), ["queue_called", "queue_called", "queue_wait", "queue_wait"])
        self.assertFalse(Payment.objects.filter(
            obligation__payer_space=self.space,
        ).exists())
        self.old_journey.refresh_from_db()
        self.primary.refresh_from_db()
        self.assertEqual(self.old_journey.status, JourneyStatus.CANCELLED)
        self.assertEqual(self.primary.password, self.password)

    def test_retry_does_not_reactivate_recipe_decision(self):
        journey = Journey.objects.get(
            activity_id=stable_uuid(f"{NOW_PREFIX}-prepare-0"), beneficiary=self.primary,
        )
        cancel_journey(journey=journey, actor=self.primary)
        before = (Activity.objects.count(), Journey.objects.count(), ActionProposal.objects.count(),
                  PaymentObligation.objects.count(), ConversationPoint.objects.count())
        _, _, created = enrich_mobile_mature_now(observed_at=timezone.now() + timedelta(days=1))
        self.assertFalse(created)
        journey.refresh_from_db()
        self.assertEqual(journey.status, JourneyStatus.CANCELLED)
        self.assertEqual(before, (
            Activity.objects.count(), Journey.objects.count(), ActionProposal.objects.count(),
            PaymentObligation.objects.count(), ConversationPoint.objects.count(),
        ))

    def test_real_projection_reports_counts_and_explicit_coverage(self):
        report = collect_mobile_mature_now_report(self.primary, self.space)
        for context in ("profile", "space"):
            self.assertGreaterEqual(report[context]["admitted"], 50)
            self.assertGreaterEqual(len(report[context]["families"]), 3)
            self.assertIn(report[context]["coverage"], {"partial", "complete"})
            self.assertEqual(report[context]["terminal"], "end")
            self.assertEqual(report[context]["admitted"], sum(report[context]["families"].values()))
        self.assertEqual(report["profile"]["coverage"], "complete")
        self.assertEqual(report["profile"]["media"], {"image": 1, "pdf": 1, "document": 1})
        # Space producer coverage is independent of the number of cards.
        self.assertEqual(report["space"]["coverage"], "partial")

    @override_settings(IS_DEVELOPMENT=False, IS_TEST=False, IS_E2E=False)
    def test_command_refuses_nonlocal_environment(self):
        with self.assertRaises(CommandError):
            call_command("seed_mobile_mature_demo", as_of="2026-12-31",
                         enrich_now=True, expected_database="irrelevant.sqlite3",
                         stdout=StringIO())
