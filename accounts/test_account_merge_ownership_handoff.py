from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.merge_consents import accept_merge_request, create_merge_request, withdraw_merge_request
from accounts.merge_ownership_handoff import own_ownership_handoff
from accounts.models import UserDevice
from authorization.constants import SystemRoleCode
from authorization.models import Mandate
from groups.models import Group, GroupStatus
from groups.services import create_group, archive_group, transfer_personal_group_ownership
from notifications.models import Notification
from organizations.services import create_organization

PASSWORD = "Synthetic-Q07-owner-handoff!"
DEVICE = "q07-owner-handoff-browser"


class OwnershipHandoffTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.source = User.objects.create_user(username="handoff-source", password=PASSWORD)
        self.other_source = User.objects.create_user(username="handoff-other-source", password=PASSWORD)
        self.target = User.objects.create_user(username="handoff-target", password=PASSWORD)
        self.outside = User.objects.create_user(username="handoff-outsider", password=PASSWORD)
        for user in (self.source, self.other_source, self.target):
            UserDevice.objects.create(user=user, device_key_hash=_hash_device_key(DEVICE),
                                      device_name="Synthetic browser", device_type="web")
        self.req = create_merge_request(actor=self.target,
            source_user_ids=[self.source.pk, self.other_source.pk], password=PASSWORD)
        self.group = create_group(actor=self.source, name="SECRET source personal Group")
        self.space = create_organization(creator=self.source, name="SECRET source Space")
        self.other_group = create_group(actor=self.other_source, name="SECRET other Group")
        self.other_space = create_organization(creator=self.other_source, name="SECRET other Space")

    def consent(self):
        for user in (self.source, self.other_source):
            accept_merge_request(actor=user, request_id=self.req.pk, password=PASSWORD)

    def handoff(self, actor=None):
        return own_ownership_handoff(actor=actor or self.source, request_id=self.req.pk)

    def test_only_current_source_authority_and_no_mutation(self):
        with self.assertRaises(ValidationError):
            self.handoff()
        self.consent()
        before = (list(Mandate.objects.order_by("pk").values()),
                  list(Group.objects.order_by("pk").values()), Notification.objects.count())
        result = self.handoff()
        self.assertEqual(result["groups"], [{
            "label": self.group.name, "url": reverse("groups:detail", kwargs={"slug":self.group.slug}),
            "transfer_review": True, "archive_review": True,
        }])
        self.assertEqual(result["spaces"], [{
            "label": self.space.name,
            "url": reverse("organizations:console-team", kwargs={"slug":self.space.slug}),
        }])
        self.assertFalse(result["execution_available"])
        self.assertNotIn(self.other_group.name, str(result))
        self.assertNotIn(self.other_space.name, str(result))
        for user in (self.target, self.outside):
            with self.assertRaises(PermissionDenied):
                self.handoff(user)
        self.assertEqual(before, (list(Mandate.objects.order_by("pk").values()),
            list(Group.objects.order_by("pk").values()), Notification.objects.count()))

    def test_expired_owner_and_archived_group_are_not_handoffs(self):
        self.consent()
        archived = create_group(actor=self.source, name="Archived source Group")
        archive_group(actor=self.source, group=archived)
        Mandate.objects.filter(profile=self.source, group=self.group).update(
            valid_until=timezone.now() - timedelta(seconds=1))
        Mandate.objects.filter(profile=self.source, space=self.space,
                               role__code=SystemRoleCode.SPACE_OWNER).update(
            valid_until=timezone.now() - timedelta(seconds=1))
        result = self.handoff()
        self.assertEqual(result["groups"], [])
        self.assertEqual(result["spaces"], [])
        self.assertTrue(result["group_authority_review"])
        self.assertNotIn(self.group.name, str(result))
        self.assertNotIn(self.space.name, str(result))
        self.assertNotIn(archived.name, str(result))

    def test_over_cap_is_explicit_and_no_truncated_links(self):
        self.consent()
        with patch("accounts.merge_ownership_handoff.MAX_SCOPES", 0):
            result = self.handoff()
        self.assertTrue(result["groups_incomplete"])
        self.assertTrue(result["spaces_incomplete"])
        self.assertEqual(result["groups"], [])
        self.assertEqual(result["spaces"], [])

    def test_real_web_owner_handoff_and_stale_route_rechecks(self):
        self.consent()
        client = Client()
        client.force_login(self.source)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        prep = reverse("account:merge-preparation")
        group_url = reverse("groups:detail", kwargs={"slug": self.group.slug})
        space_url = reverse("organizations:console-team", kwargs={"slug": self.space.slug})
        page = client.get(prep)
        self.assertContains(page, self.group.name)
        self.assertContains(page, self.space.name)
        self.assertContains(page, group_url)
        self.assertContains(page, space_url)
        self.assertNotContains(page, self.other_group.name)
        self.assertNotContains(page, self.other_space.name)
        self.assertIn("no-store", page.headers["Cache-Control"])
        self.assertEqual(client.get(group_url).status_code, 200)
        self.assertEqual(client.get(space_url).status_code, 200)
        # Explicit independent Groups action; no merge endpoint executes it.
        transfer_personal_group_ownership(actor=self.source, group=self.group, new_owner=self.outside)
        self.assertNotContains(client.get(prep), self.group.name)
        self.assertIn(client.get(group_url).status_code, (403, 404))
        client.force_login(self.target)
        client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        page = client.get(prep)
        for private_label in (self.group.name, self.space.name, self.other_group.name, self.other_space.name):
            self.assertNotContains(page, private_label)
        self.assertNotContains(page, "Vos responsabilités de propriétaire")
        self.assertEqual(self.req.status, "open")
        self.group.refresh_from_db()
        self.assertEqual(self.group.owner_profile_id, self.outside.pk)
        self.assertEqual(self.group.status, GroupStatus.ACTIVE)

    def test_withdrawal_and_security_change_stop_owner_projection(self):
        self.consent()
        self.target.set_password("new-secret-synthetic!")
        self.target.save(update_fields=["password"])
        with self.assertRaises(ValidationError):
            self.handoff()
        accept_merge_request(actor=self.target, request_id=self.req.pk, password="new-secret-synthetic!")
        self.assertTrue(self.handoff()["groups"])
        withdraw_merge_request(actor=self.other_source, request_id=self.req.pk)
        with self.assertRaises(ValidationError):
            self.handoff()
