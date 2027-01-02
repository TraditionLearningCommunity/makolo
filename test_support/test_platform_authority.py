"""Fixture isolation across normal flush/post_migrate in real TransactionTestCases."""
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase

from authorization.constants import PermissionCode
from authorization.services import can
from test_support.platform_authority import grant_test_platform_permissions


class PlatformAuthorityFixtureTests(TransactionTestCase):
    def assert_fixture(self, username, *codes):
        actor = get_user_model().objects.create_user(username=username)
        for code in codes:
            self.assertFalse(can(actor, code))
        mandate = grant_test_platform_permissions(actor, *codes)
        self.assertEqual(mandate.profile_id, actor.pk)
        for code in codes:
            self.assertTrue(can(actor, code))

    def test_catalog_before_flush(self):
        self.assert_fixture("fixture-platform-catalog", PermissionCode.PLATFORM_SUBSCRIPTIONS_CATALOG_MANAGE)

    def test_grants_after_flush(self):
        self.assert_fixture("fixture-platform-grants", PermissionCode.PLATFORM_SUBSCRIPTIONS_VIEW,
            PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE)

    def test_recognition_after_flush(self):
        self.assert_fixture("fixture-platform-recognition", PermissionCode.PLATFORM_RECOGNITION_ECONOMY_MANAGE)

    def test_reviews_after_flush(self):
        self.assert_fixture("fixture-platform-reviews", PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE)
