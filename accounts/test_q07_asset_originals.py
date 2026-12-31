"""Q07 preserves the original library-version author, not controller rights."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_plan import (
    _historical_preservations, build_merge_dry_run_plan, record_merge_review_checkpoint,
)
from accounts.models import AccountMergeReviewCheckpoint
from personal_assets.models import PersonalAsset, PersonalAssetUse, PersonalAssetVersion
from personal_assets.services import (
    create_personal_asset, create_personal_asset_version, personal_asset_version_for_download,
)

RELATION = "personal_assets.personalassetversion.created_by"
PASSWORD = "Synthetic-Q07-library-only!"


class AssetOriginalPreservationTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.source = users.objects.create_user(username="q07-asset-source", password=PASSWORD)
        self.target = users.objects.create_user(username="q07-asset-target", password=PASSWORD)
        self.other = users.objects.create_user(username="q07-asset-other", password=PASSWORD)
        self.request = create_merge_request(
            actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD,
        )

    def version(self, *, actor, subject, asset=None):
        asset = asset or create_personal_asset(
            controller=actor, subject_profile=subject, title="PRIVATE synthetic library title",
        )
        return create_personal_asset_version(
            actor=actor, asset=asset,
            uploaded_file=SimpleUploadedFile(
                "private-fixture.pdf", b"%PDF-1.4\nPRIVATE synthetic payload\n%%EOF",
                content_type="application/pdf",
            ),
        )

    def accept(self):
        accept_merge_request(
            actor=self.source, request_id=self.request.pk, password=PASSWORD,
        )

    def plan(self, actor=None):
        return build_merge_dry_run_plan(actor=actor or self.target, request_id=self.request.pk)

    def entry(self, plan):
        return next(x for x in plan["immutable_originals"] if x["relation"] == RELATION)

    def snapshot(self):
        return [list(model.objects.order_by("pk").values()) for model in
                (PersonalAsset, PersonalAssetVersion, PersonalAssetUse)]

    def test_original_author_is_not_a_controller_or_subject_disposition(self):
        original = self.version(actor=self.source, subject=self.other)
        other = self.version(actor=self.other, subject=self.source)
        target = self.version(actor=self.target, subject=self.target)
        before = self.snapshot()
        with self.assertRaises(ValidationError):
            self.plan()
        self.accept()
        plan = self.plan()
        entry = self.entry(plan)
        self.assertEqual(entry["records"], [{
            "record_id": str(original.pk), "original_actor_id": str(self.source.pk),
            "disposition": "retain_original_reference", "rewrite_authorized": False,
        }])
        for value in (other.pk, target.pk, original.asset_id, self.other.pk,
                      original.file.name, original.content_hash, "PRIVATE"):
            self.assertNotIn(str(value), str(entry))
        self.assertFalse(plan["identity"]["common_person_established"])
        self.assertFalse(plan["execution_available"])
        self.assertFalse(plan["final_confirmation_available"])
        self.assertEqual(plan["mutations"], [])
        for actor in (self.source, self.other):
            with self.assertRaises(PermissionDenied):
                self.plan(actor)
        for actor in (self.target, self.other):
            with self.assertRaises(PermissionDenied):
                personal_asset_version_for_download(actor=actor, version_id=original.pk)
        self.assertEqual(personal_asset_version_for_download(
            actor=self.source, version_id=original.pk).pk, original.pk)
        record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        api = APIClient()
        api.force_authenticate(user=self.target)
        response = api.get("/api/v1/accounts/account/merge/preparation/")
        self.assertEqual(response.status_code, 200)
        for value in (original.pk, original.asset_id, original.content_hash, "PRIVATE"):
            self.assertNotIn(str(value), str(response.json()))
        self.assertEqual(before, self.snapshot())
        original.created_by = self.target
        with self.assertRaises(ValidationError):
            original.save()
        with self.assertRaises(ValidationError):
            original.delete()
        original.refresh_from_db()
        self.assertEqual(original.created_by_id, self.source.pk)
        self.assertEqual(before, self.snapshot())

    def test_exact_projection_sql_and_cap(self):
        self.version(actor=self.source, subject=self.other)
        self.accept()
        with CaptureQueriesContext(connection) as captured:
            _historical_preservations([self.source.pk])
        sql = [q["sql"].lower() for q in captured.captured_queries
               if "personal_assets_personalassetversion" in q["sql"].lower()]
        self.assertEqual(len(sql), 1)
        self.assertIn('"created_by_id"', sql[0])
        for field in ('"asset_id"', '"file"', '"content_hash"', '"mime_type"', '"size"',
                      '"source_journey_artifact_id"', '"issued_at"', '"expires_at"'):
            self.assertNotIn(field, sql[0])
        with patch("accounts.merge_plan.MAX_ROWS_PER_OWNER_RELATION", 0):
            plan = self.plan()
            self.assertEqual(self.entry(plan)["status"], "owner_scope_cap_exceeded")
            self.assertEqual(self.entry(plan)["records"], [])
            self.assertIn("historical_original_scope_incomplete", plan["unresolved_owner_decisions"])
            self.assertFalse(plan["execution_available"])

    def test_v6_checkpoint_is_historical_and_new_version_advances_v7(self):
        first_version = self.version(actor=self.source, subject=self.source)
        self.accept()
        old = AccountMergeReviewCheckpoint.objects.create(
            request=self.request, sequence=1, schema_version=6,
            observation_fingerprint="a" * 64,
        )
        first = record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual((first.schema_version, first.sequence), (7, 2))
        self.assertEqual(record_merge_review_checkpoint(
            actor=self.target, request_id=self.request.pk).pk, first.pk)
        self.version(actor=self.source, subject=self.source, asset=first_version.asset)
        after = record_merge_review_checkpoint(actor=self.target, request_id=self.request.pk)
        self.assertEqual((after.schema_version, after.sequence), (7, 3))
        self.assertNotEqual(after.observation_fingerprint, first.observation_fingerprint)
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.sequence, old.observation_fingerprint), (6, 1, "a" * 64))
        self.assertFalse(self.plan()["execution_available"])
