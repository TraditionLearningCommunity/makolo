from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request, withdraw_merge_request
from accounts.merge_open_to_choices import own_private_open_to_choices, record_private_open_to_choice
from accounts.merge_plan import build_merge_dry_run_plan, record_merge_review_checkpoint
from accounts.models import AccountMergeOpenToChoice, AccountMergeReviewCheckpoint, UserDevice
from accounts.profile_visibility import replace_profile_visibility
from topics.models import ProfileOpenTo, Topic
from topics.services import replace_profile_open_to

PASSWORD = "Synthetic-open-to-preparation!"
DEVICE = "synthetic-open-to-browser"


class OpenToChoiceTests(TestCase):
    def setUp(self):
        cache.clear()
        users = get_user_model()
        self.source = users.objects.create_user(username="open-to-source", password=PASSWORD)
        self.target = users.objects.create_user(username="open-to-target", password=PASSWORD)
        self.other = users.objects.create_user(username="open-to-other", password=PASSWORD)
        for user in (self.target, self.source):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        # Ordinary owner-created no-topic preference.
        replace_profile_open_to(profile=self.source, kinds=["mentor"], public_kinds=[])
        self.row = ProfileOpenTo.objects.get(profile=self.source)
        self.topic = Topic.objects.create(code="source-only-topic", label="SECRET OpenTo topic")
        self.topic_row = ProfileOpenTo.objects.create(
            profile=self.source, kind="collaborate", topic=self.topic, is_public=False,
        )

    def consent(self):
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def options(self, actor=None):
        return own_private_open_to_choices(actor=actor or self.source, request_id=self.req.pk)

    def option(self, row=None):
        return next(entry for entry in self.options() if entry["open_to_id"] == (row or self.row).pk)

    def record(self, revision, disposition="request_review", actor=None, row=None):
        return record_private_open_to_choice(
            actor=actor or self.source, request_id=self.req.pk, open_to_id=(row or self.row).pk,
            revision=revision, disposition=disposition)

    def plan(self):
        return build_merge_dry_run_plan(actor=self.target, request_id=self.req.pk)

    def test_only_current_active_nondiscoverable_source_preferences(self):
        with self.assertRaises(ValidationError):
            self.options()
        self.consent()
        target_row = ProfileOpenTo.objects.create(profile=self.target, kind="mentor", is_public=False)
        ProfileOpenTo.objects.create(profile=self.source, kind="speak", is_public=True)
        ProfileOpenTo.objects.create(profile=self.source, kind="organize", is_public=False, is_searchable=True)
        ProfileOpenTo.objects.create(profile=self.source, kind="participate", is_public=False, is_active=False)
        self.assertEqual({entry["open_to_id"] for entry in self.options()}, {self.row.pk, self.topic_row.pk})
        self.assertNotIn("fingerprint", self.option())
        for actor in (self.target, self.other):
            with self.assertRaises(PermissionDenied):
                self.options(actor)
            with self.assertRaises(PermissionDenied):
                self.record(self.option()["revision"], actor=actor)
        with self.assertRaises(PermissionDenied):
            self.record(self.option()["revision"], row=target_row)
        with self.assertRaises(ValidationError):
            self.record(self.option()["revision"], "activate")

    def test_opaque_plan_and_distinct_append_only_choices(self):
        self.consent()
        original = list(ProfileOpenTo.objects.order_by("pk").values())
        previous = self.plan()
        old = AccountMergeReviewCheckpoint.objects.create(
            request=self.req, sequence=1, schema_version=5, observation_fingerprint="a" * 64,
        )
        first_revision = self.option()["revision"]
        self.record(first_revision)
        selected = self.option()
        self.assertEqual(selected["disposition"], "request_review")
        with self.assertRaises(ValidationError):
            self.record(first_revision, "exclude")
        self.record(selected["revision"])
        self.assertEqual(AccountMergeOpenToChoice.objects.count(), 1)
        with self.assertRaises(ValidationError):
            self.record("invalid", "exclude")
        changed = self.plan()
        self.assertEqual(changed["schema_version"], 13)
        self.assertNotEqual(previous["observation_fingerprint"], changed["observation_fingerprint"])
        self.assertEqual(set(changed["private_open_to_proposals"]), {"scope_complete", "opaque_revision"})
        self.assertNotIn("request_review", str(changed))
        self.assertNotIn("SECRET OpenTo topic", str(changed))
        self.assertEqual(changed["mutations"], [])
        self.assertFalse(changed["final_confirmation_available"])
        self.assertFalse(changed["execution_available"])
        self.record(selected["revision"], "exclude")
        self.assertEqual(list(AccountMergeOpenToChoice.objects.order_by("sequence").values_list("sequence", flat=True)), [1, 2])
        with self.assertRaises(ValidationError):
            AccountMergeOpenToChoice.objects.first().save()
        latest = record_merge_review_checkpoint(actor=self.target, request_id=self.req.pk)
        self.assertEqual((latest.schema_version, latest.sequence), (13, 2))
        old.refresh_from_db()
        self.assertEqual((old.schema_version, old.sequence, old.observation_fingerprint), (5, 1, "a" * 64))
        self.assertEqual(original, list(ProfileOpenTo.objects.order_by("pk").values()))
        with patch("accounts.merge_open_to_choices.MAX_OPEN_TO", 0):
            self.assertIn("private_open_to_choice_scope_incomplete", self.plan()["unresolved_owner_decisions"])

    def test_visibility_searchability_and_consent_changes_invalidate(self):
        self.consent()
        original = self.option()["revision"]
        self.record(original)
        selected = self.option()["revision"]
        kwargs = {"owner": self.source, "target_kind": "field", "field_key": "open_to"}
        replace_profile_visibility(**kwargs, audiences=[{"kind": "public"}])
        # Explicit per-record policy can publish an otherwise private declaration.
        row_kwargs = {"owner": self.source, "target_kind": "open_to", "open_to": self.row}
        replace_profile_visibility(**row_kwargs, audiences=[{"kind": "public"}])
        self.assertNotIn(self.row.pk, [entry["open_to_id"] for entry in self.options()])
        replace_profile_visibility(**row_kwargs, audiences=[])
        self.assertIsNone(self.option()["disposition"])
        with self.assertRaises(ValidationError):
            self.record(selected)
        revision = self.option()["revision"]
        replace_profile_open_to(profile=self.source, kinds=["mentor"], public_kinds=[], searchable_kinds=["mentor"])
        self.assertNotIn(self.row.pk, [entry["open_to_id"] for entry in self.options()])
        with self.assertRaises(PermissionDenied):
            self.record(revision)
        replace_profile_open_to(profile=self.source, kinds=["mentor"], public_kinds=[])
        self.assertIsNone(self.option()["disposition"])
        self.record(self.option()["revision"])
        self.consent()
        self.assertIsNone(self.option()["disposition"])
        withdraw_merge_request(actor=self.source, request_id=self.req.pk)
        with self.assertRaises(ValidationError):
            self.options()

    def test_web_source_choice_and_no_cross_account_disclosure(self):
        self.consent()
        client = Client()
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        path = reverse("account:merge-preparation")
        response = client.get(path)
        self.assertContains(response, "SECRET OpenTo topic")
        self.assertContains(response, "Vos disponibilités non publiques")
        choice = self.option(self.topic_row)
        data = {"action": "open-to-choice", "request_id": self.req.pk,
                "profile": self.source.pk, "open_to_id": self.topic_row.pk,
                "revision": choice["revision"], "disposition": "request_review"}
        self.assertEqual(client.post(path, data).status_code, 302)
        self.assertEqual(AccountMergeOpenToChoice.objects.count(), 1)
        for actor in (self.target, self.other):
            client.force_login(actor)
            self.assertNotContains(client.get(path), "SECRET OpenTo topic")
            self.assertNotContains(client.get(path), "Vos disponibilités non publiques")
            self.assertEqual(client.post(path, {**data, "profile": actor.pk}).status_code, 403)
        client.force_login(self.source)
        client.cookies.pop(DEVICE_COOKIE_NAME, None)
        self.assertNotContains(client.get(path), "Vos disponibilités non publiques")
        self.assertEqual(client.post(path, data).status_code, 403)
        self.assertEqual(AccountMergeOpenToChoice.objects.count(), 1)
