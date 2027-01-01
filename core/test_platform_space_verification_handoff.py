"""An Organization identity review is never confused with its lifecycle."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from authorization.services import grant_space_role, revoke_mandate
from organizations.models import Organization
from trust.models import VerificationClaimType, VerificationClaim
from trust.services import request_verification, decide_verification


class SpaceVerificationHandoffTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="space-identity-owner")
        self.reviewer = User.objects.create_user(username="space-identity-reviewer")
        self.mandate = grant_platform_role(profile=self.reviewer, role=SystemRoleCode.PLATFORM_ADMIN)
        self.space = Organization.objects.create(name="Espace homonyme", slug="identity-a", created_by=self.owner)
        self.homonym = Organization.objects.create(name="Espace homonyme", slug="identity-b", created_by=self.owner)
        self.empty = Organization.objects.create(name="Espace sans demande", created_by=self.owner)
        for space in (self.space, self.homonym, self.empty):
            grant_space_role(profile=self.owner, space=space, role=SystemRoleCode.SPACE_OWNER)
        self.client.force_login(self.reviewer)
        self.url = reverse("platform_web:trust")

    def identity_claim(self, space):
        return request_verification(actor=self.owner, subject_space=space,
                                    claim_type=VerificationClaimType.ORGANIZATION_IDENTITY)

    def params(self, space):
        return {"kind": "verification", "subject_space": str(space.pk)}

    def test_exact_subject_and_identity_only_reachable_from_operations(self):
        claim = self.identity_claim(self.space)
        other = self.identity_claim(self.homonym)
        contact = request_verification(actor=self.owner, subject_space=self.space,
                                       claim_type=VerificationClaimType.CONTACT)
        private = request_verification(actor=self.owner, subject_profile=self.owner,
                                       claim_type=VerificationClaimType.PROFILE_IDENTITY)
        post_count = VerificationClaim.objects.count()
        link = self.url + "?kind=verification&amp;subject_space=" + str(self.space.pk)
        lifecycle = reverse("platform_web:space-decision", args=[self.space.pk])
        for page_url in (reverse("platform_web:operations"), reverse("operations:organizations"),
                         reverse("platform_web:investigation-space", args=[self.space.pk])):
            page = self.client.get(page_url)
            self.assertContains(page, link)
            self.assertContains(page, lifecycle)
        page = self.client.get(self.url, self.params(self.space))
        self.assertIn("no-store", page["Cache-Control"])
        self.assertEqual(len(page.context["trust_lanes"]), 1)
        self.assertEqual([item.pk for item in page.context["trust_lanes"][0]["page"]], [claim.pk])
        visible = page.context["trust_lanes"][0]["page"][0]
        self.assertTrue({"decision_note_private", "requested_by_id", "reviewed_by_id"}.issubset(
            visible.get_deferred_fields()))
        for excluded in (other, contact, private):
            self.assertNotContains(page, reverse("platform_web:trust-case", args=["verification", excluded.pk]))
        self.assertContains(page, reverse("platform_web:trust-case", args=["verification", claim.pk]))
        empty = self.client.get(self.url, self.params(self.empty))
        self.assertContains(empty, "Aucune demande correspondant à cette identité")
        self.assertEqual(empty.context["trust_lanes"][0]["page"].paginator.count, 0)
        absent = self.client.get(self.url, {"kind": "verification", "subject_space": str(uuid4())})
        self.assertEqual(absent.context["trust_lanes"][0]["page"].paginator.count, 0)
        self.assertEqual(absent.status_code, 200)
        self.assertEqual(VerificationClaim.objects.count(), post_count)

    def test_history_continuation_keeps_same_identity_scope_and_no_private_notes(self):
        ids = set()
        for i in range(41):
            claim = self.identity_claim(self.space)
            decide_verification(claim=claim, actor=self.reviewer, verified=False,
                                reason_code="fixture", private_note="Private note for synthetic identity")
            ids.add(claim.pk)
        other = self.identity_claim(self.homonym)
        decide_verification(claim=other, actor=self.reviewer, verified=False, reason_code="fixture")
        seen = set()
        for number, length in ((1, 40), (2, 1)):
            page = self.client.get(self.url, {**self.params(self.space), "scope": "history", "page": number})
            rows = page.context["trust_lanes"][0]["page"]
            self.assertEqual(len(rows), length)
            self.assertEqual(rows.paginator.count, 41)
            self.assertEqual(len(seen & {row.pk for row in rows}), 0)
            seen.update(row.pk for row in rows)
            self.assertContains(page, "subject_space=" + str(self.space.pk))
            self.assertNotContains(page, "Private note for synthetic identity")
            self.assertNotContains(page, str(other.pk))
        self.assertEqual(seen, ids)

    def test_malformed_context_never_broadens_and_revoked_reviewer_refused(self):
        self.identity_claim(self.space)
        for params in ({"kind": "verification", "subject_space": "invalid"},
                       {"kind": "report", "subject_space": str(self.space.pk)}):
            page = self.client.get(self.url, params)
            self.assertContains(page, "Périmètre non reconnu")
            self.assertEqual(page.context["trust_lanes"][0]["page"].paginator.count, 0)
        revoke_mandate(mandate=self.mandate, actor=self.reviewer)
        self.assertEqual(self.client.get(self.url, self.params(self.space)).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.url, self.params(self.space)).status_code, 403)

    def test_trust_only_role_can_read_exact_identity_but_not_operations(self):
        claim = self.identity_claim(self.space)
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_TRUST_REVIEW,
        ).delete()
        page = self.client.get(self.url, self.params(self.space))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, reverse("platform_web:trust-case", args=["verification", claim.pk]))
        self.assertEqual(self.client.get(reverse("operations:organizations")).status_code, 403)
        self.assertEqual(self.client.get(reverse("platform_web:operations")).status_code, 403)
