from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request
from accounts.merge_interest_choices import own_private_interest_choices, record_private_interest_choice
from accounts.models import AccountMergeInterestChoice, UserDevice
from accounts.profile_visibility import replace_profile_visibility
from topics.models import ProfileInterest, Topic
from topics.services import set_profile_interest_visibility

PASSWORD = "Synthetic-Q07-only-password!"
DEVICE = "synthetic-merge-choice-browser"


class InterestChoiceTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source = User.objects.create_user(username="interest-source", password=PASSWORD)
        self.target = User.objects.create_user(username="interest-target", password=PASSWORD)
        self.outside = User.objects.create_user(username="interest-outside", password=PASSWORD)
        for user in (self.source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password=PASSWORD)
        self.topic = Topic.objects.create(code="secret-topic", label="SECRET source-only")
        self.row = ProfileInterest.objects.create(profile=self.source, topic=self.topic, is_public=False)

    def consent(self):
        accept_merge_request(actor=self.source, request_id=self.req.pk, password=PASSWORD)

    def options(self):
        return own_private_interest_choices(actor=self.source, request_id=self.req.pk)

    def record(self, revision, disposition="request_private", actor=None, interest_id=None):
        return record_private_interest_choice(
            actor=actor or self.source, request_id=self.req.pk, interest_id=interest_id or self.row.pk,
            revision=revision, disposition=disposition)

    def test_consent_and_private_source_only(self):
        with self.assertRaises(ValidationError):
            self.options()
        self.consent()
        entry = self.options()[0]
        self.assertEqual(entry["label"], "SECRET source-only")
        self.assertNotIn("fingerprint", entry)
        for user in (self.target, self.outside):
            with self.assertRaises(PermissionDenied):
                own_private_interest_choices(actor=user, request_id=self.req.pk)
            with self.assertRaises(PermissionDenied):
                self.record(entry["revision"], actor=user)
        target_row = ProfileInterest.objects.create(profile=self.target, topic=self.topic, is_public=False)
        with self.assertRaises(PermissionDenied):
            self.record(entry["revision"], interest_id=target_row.pk)

    def test_append_only_versions_and_no_owner_mutation(self):
        self.consent()
        first = self.options()[0]
        self.record(first["revision"])
        second = self.options()[0]
        self.assertEqual(second["disposition"], "request_private")
        self.assertNotEqual(first["revision"], second["revision"])
        with self.assertRaises(ValidationError):
            self.record(first["revision"], "exclude")
        self.record(second["revision"])
        self.assertEqual(AccountMergeInterestChoice.objects.count(), 1)
        self.record(second["revision"], "exclude")
        self.assertEqual(AccountMergeInterestChoice.objects.count(), 2)
        self.assertEqual(list(AccountMergeInterestChoice.objects.order_by("sequence").values_list("sequence", flat=True)), [1, 2])
        choice = AccountMergeInterestChoice.objects.first()
        with self.assertRaises(ValidationError):
            choice.save()
        self.row.refresh_from_db()
        self.assertFalse(self.row.is_public)
        self.assertEqual(self.row.profile_id, self.source.pk)
        self.assertFalse(ProfileInterest.objects.filter(profile=self.target).exists())

    def test_legacy_visibility_roundtrip_invalidates_choice_and_noop_does_not(self):
        self.consent()
        self.record(self.options()[0]["revision"])
        selected = self.options()[0]
        set_profile_interest_visibility(profile=self.source, public_topic_ids=[])
        self.assertEqual(selected, self.options()[0])
        set_profile_interest_visibility(profile=self.source, public_topic_ids=[self.topic.pk])
        self.assertEqual(self.options(), [])
        set_profile_interest_visibility(profile=self.source, public_topic_ids=[])
        self.assertIsNone(self.options()[0]["disposition"])
        with self.assertRaises(ValidationError):
            self.record(selected["revision"])

    def test_effective_policy_roundtrip_and_noop(self):
        self.consent()
        set_profile_interest_visibility(profile=self.source, public_topic_ids=[self.topic.pk])
        kwargs = {"owner": self.source, "target_kind": "field", "field_key": "interests"}
        replace_profile_visibility(**kwargs, audiences=[])
        self.record(self.options()[0]["revision"])
        first = self.options()[0]
        replace_profile_visibility(**kwargs, audiences=[])
        self.assertEqual(first, self.options()[0])
        replace_profile_visibility(**kwargs, audiences=[{"kind":"public"}])
        self.assertEqual(self.options(), [])
        replace_profile_visibility(**kwargs, audiences=[])
        self.assertIsNone(self.options()[0]["disposition"])
        with self.assertRaises(ValidationError):
            self.record(first["revision"])

    def test_reconsent_or_security_change_invalidates_proposal(self):
        self.consent()
        self.record(self.options()[0]["revision"])
        old = self.options()[0]
        self.consent()
        self.assertIsNone(self.options()[0]["disposition"])
        with self.assertRaises(ValidationError):
            self.record(old["revision"])
        self.target.set_password("changed-password")
        self.target.save(update_fields=["password"])
        with self.assertRaises(ValidationError):
            self.options()

    def test_choice_has_separate_budget_from_password_attempts(self):
        self.consent()
        path = reverse("account:merge-preparation")
        client = Client()
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        for _ in range(10):
            self.assertEqual(client.post(path, {
                "action": "consent", "request_id": self.req.pk, "profile": self.source.pk,
                "password": "incorrect",
            }).status_code, 400)
        self.assertEqual(client.post(path, {
            "action": "consent", "request_id": self.req.pk, "profile": self.source.pk,
            "password": PASSWORD,
        }).status_code, 429)
        entry = self.options()[0]
        self.assertEqual(client.post(path, {
            "action": "interest-choice", "request_id": self.req.pk, "profile": self.source.pk,
            "interest_id": self.row.pk, "revision": entry["revision"], "disposition": "exclude",
        }).status_code, 302)
        self.assertEqual(self.options()[0]["disposition"], "exclude")

    def test_web_csrf_scope_and_destination_non_disclosure(self):
        self.consent()
        path = reverse("account:merge-preparation")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        response = client.get(path)
        self.assertContains(response, "SECRET source-only")
        entry = self.options()[0]
        payload = {"action":"interest-choice", "request_id":self.req.pk, "profile":self.source.pk,
                   "interest_id": self.row.pk, "revision": entry["revision"], "disposition":"exclude"}
        self.assertEqual(client.post(path, payload).status_code, 403)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertEqual(client.post(path, payload, HTTP_X_CSRFTOKEN=token).status_code, 302)
        self.assertEqual(self.options()[0]["disposition"], "exclude")
        client.force_login(self.target)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        response = client.get(path)
        self.assertNotContains(response, self.topic.label)
        self.assertNotContains(response, str(self.row.pk))
        self.assertNotContains(response, "Vos intérêts non publics")
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertEqual(client.post(path, {**payload, "profile":self.target.pk},
                                     HTTP_X_CSRFTOKEN=token).status_code, 403)
        self.assertEqual(AccountMergeInterestChoice.objects.count(), 1)



@skipUnless(connection.vendor == "postgresql", "PostgreSQL row-lock qualification")
class ConcurrentInterestChoiceTests(TransactionTestCase):
    serialized_rollback = True

    def test_same_revision_two_concurrent_posts_only_one_choice(self):
        User = get_user_model()
        source = User.objects.create_user(username="race-source", password=PASSWORD)
        target = User.objects.create_user(username="race-target", password=PASSWORD)
        req = create_merge_request(actor=target, source_user_ids=[source.pk], password=PASSWORD)
        accept_merge_request(actor=source, request_id=req.pk, password=PASSWORD)
        topic = Topic.objects.create(code="race-interest", label="Race Interest")
        interest = ProfileInterest.objects.create(profile=source, topic=topic, is_public=False)
        revision = own_private_interest_choices(actor=source, request_id=req.pk)[0]["revision"]
        barrier = Barrier(2)

        def attempt(disposition):
            close_old_connections()
            try:
                actor = User.objects.get(pk=source.pk)
                barrier.wait(timeout=10)
                try:
                    record_private_interest_choice(actor=actor, request_id=req.pk,
                        interest_id=interest.pk, revision=revision, disposition=disposition)
                except ValidationError:
                    return "stale"
                return "recorded"
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(attempt, "exclude")
            second = executor.submit(attempt, "request_private")
            self.assertCountEqual([first.result(timeout=20), second.result(timeout=20)],
                                  ["stale", "recorded"])
        self.assertEqual(AccountMergeInterestChoice.objects.count(), 1)
        self.assertEqual(AccountMergeInterestChoice.objects.get().sequence, 1)
        interest.refresh_from_db()
        self.assertEqual(interest.profile_id, source.pk)
        self.assertFalse(ProfileInterest.objects.filter(profile=target).exists())
