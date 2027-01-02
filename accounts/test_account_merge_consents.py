from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.merge_consents import (
    accept_merge_request,
    create_merge_request,
    merge_consent_summary,
    withdraw_merge_request,
)
from accounts.models import AccountMergeRequest, AccountMergeStatus


PASSWORD = "Local-merge-test-password-2026!"


class AccountMergeConsentTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.target = User.objects.create_user(username="merge-target", password=PASSWORD)
        self.source = User.objects.create_user(username="merge-source", password=PASSWORD)
        self.third = User.objects.create_user(username="merge-third", password=PASSWORD)
        self.outsider = User.objects.create_user(username="merge-outsider", password=PASSWORD)

    def create(self, *sources):
        return create_merge_request(
            actor=self.target, source_user_ids=[user.pk for user in sources], password=PASSWORD,
        )

    def summary(self, request):
        return merge_consent_summary(actor=self.target, request_id=request.pk)

    def accept(self, actor, request):
        return accept_merge_request(actor=actor, request_id=request.pk, password=PASSWORD)

    def test_three_accounts_consent_independently_without_verified_contacts(self):
        request = self.create(self.source, self.third)
        self.assertEqual(self.summary(request)["current_consent_count"], 1)
        self.accept(self.source, request)
        self.assertFalse(self.summary(request)["all_consents_current"])
        self.accept(self.third, request)
        self.assertTrue(self.summary(request)["all_consents_current"])
        self.assertEqual(self.summary(request)["status"], AccountMergeStatus.OPEN)
        for user in (self.target, self.source, self.third):
            user.refresh_from_db()
            self.assertTrue(user.is_active)
            self.assertFalse(user.email_verified)
        self.assertEqual(self.source.username, "merge-source")

    def test_outsider_cannot_read_accept_or_withdraw(self):
        request = self.create(self.source)
        for operation in (
            lambda: merge_consent_summary(actor=self.outsider, request_id=request.pk),
            lambda: self.accept(self.outsider, request),
            lambda: withdraw_merge_request(actor=self.outsider, request_id=request.pk),
        ):
            with self.assertRaises(PermissionDenied):
                operation()

    def test_wrong_password_does_not_record_consent(self):
        request = self.create(self.source)
        with self.assertRaises(ValidationError):
            accept_merge_request(actor=self.source, request_id=request.pk, password="wrong")
        self.assertEqual(self.summary(request)["current_consent_count"], 1)

    def test_invalid_creation_has_no_side_effect(self):
        for sources in ([], [self.target.pk], [self.source.pk, self.source.pk]):
            with self.assertRaises(ValidationError):
                create_merge_request(actor=self.target, source_user_ids=sources, password=PASSWORD)
        with self.assertRaises(ValidationError):
            create_merge_request(actor=self.target, source_user_ids=[self.source.pk], password="wrong")
        self.assertFalse(AccountMergeRequest.objects.exists())

    def test_overlapping_open_requests_are_rejected(self):
        self.create(self.source)
        with self.assertRaises(ValidationError):
            create_merge_request(actor=self.third, source_user_ids=[self.source.pk], password=PASSWORD)
        self.assertEqual(AccountMergeRequest.objects.count(), 1)

    def test_withdrawal_is_terminal_and_releases_overlap(self):
        request = self.create(self.source)
        self.accept(self.source, request)
        declined = withdraw_merge_request(actor=self.source, request_id=request.pk)
        self.assertEqual(declined.status, AccountMergeStatus.DECLINED)
        self.assertFalse(self.summary(request)["all_consents_current"])
        with self.assertRaises(ValidationError):
            self.accept(self.source, request)
        retry = self.create(self.source)
        self.assertNotEqual(retry.pk, request.pk)

    def test_expiry_stops_consent_and_releases_overlap(self):
        request = self.create(self.source)
        AccountMergeRequest.objects.filter(pk=request.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.summary(request)["status"], "expired")
        self.assertFalse(self.summary(request)["all_consents_current"])
        with self.assertRaises(ValidationError):
            self.accept(self.source, request)
        self.create(self.source)

    def test_security_change_invalidates_previous_consent(self):
        request = self.create(self.source)
        self.accept(self.source, request)
        self.assertTrue(self.summary(request)["all_consents_current"])
        self.source.set_password("New-local-password-2026!")
        self.source.save(update_fields=["password"])
        self.assertFalse(self.summary(request)["all_consents_current"])
        accept_merge_request(
            actor=self.source, request_id=request.pk, password="New-local-password-2026!",
        )
        self.assertTrue(self.summary(request)["all_consents_current"])

    def test_ineligible_accounts_are_not_accepted_by_password_only(self):
        for field in ("is_staff", "is_superuser", "require_2fa"):
            setattr(self.source, field, True)
            self.source.save(update_fields=[field])
            with self.assertRaises(ValidationError):
                self.create(self.source)
            setattr(self.source, field, False)
            self.source.save(update_fields=[field])
        self.source.is_active = False
        self.source.save(update_fields=["is_active"])
        with self.assertRaises(ValidationError):
            self.create(self.source)
