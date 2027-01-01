"""Appuis uses the existing Loyalty owner; tests guard its member handoff."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from organizations.models import Organization
from loyalty.models import (
    LoyaltyAccount,
    LoyaltyProgram,
    LoyaltyTier,
    MembershipPlan,
    MembershipSubscription,
    MembershipStatus,
)


class AppuisProgramDepthAPITests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.member = users.objects.create_user(
            username="loyalty-appuis", password="Test-only-appuis!"
        )
        self.other = users.objects.create_user(
            username="loyalty-outsider", password="Test-only-outsider!"
        )
        self.space = Organization.objects.create(
            name="Collectif Programme", created_by=self.member,
        )
        self.program = LoyaltyProgram.objects.create(
            organization=self.space,
            created_by=self.member,
            name="Parcours fidélité communautaire",
            description="Valorise les participations",
        )
        self.tier = LoyaltyTier.objects.create(
            program=self.program,
            name="ACTIF",
            code="ACTIF",
            threshold_points=50,
            benefits="Accès aux avantages",
        )
        self.plan = MembershipPlan.objects.create(
            program=self.program,
            created_by=self.member,
            name="Adhésion gratuite",
            code="FREE",
            benefits="Participation au programme",
            price=0,
        )
        LoyaltyAccount.objects.create(
            user=self.member, program=self.program,
        )

    @property
    def url(self):
        return "/api/v1/loyalty/me/programs/" + str(self.program.pk) + "/"

    def test_member_reads_real_levels_benefits_and_free_join_capability(self):
        self.client.force_login(self.member)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        program = response.json()["program"]
        self.assertEqual(program["name"], "Parcours fidélité communautaire")
        self.assertEqual(program["tiers"][0]["benefits"], "Accès aux avantages")
        self.assertEqual(
            program["membership_plans"][0]["capabilities"], ["join"]
        )
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_unrelated_profile_cannot_read_private_member_program(self):
        self.client.force_login(self.other)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 404)

    def test_current_membership_prevents_join_action(self):
        MembershipSubscription.objects.create(
            program=self.program, plan=self.plan, user=self.member,
            status=MembershipStatus.ACTIVE,
        )
        self.client.force_login(self.member)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        program_plan = response.json()["program"]["membership_plans"][0]
        self.assertNotIn("join", program_plan.get("capabilities", []))
        self.assertEqual(response.json()["my_membership"]["status"], "active")

    def test_space_management_actions_follow_owner_permission(self):
        self.client.force_login(self.member)
        url = "/api/v1/loyalty/organizations/" + self.space.slug + "/"
        with (
            patch(
                "loyalty.api.views.user_can_view_loyalty_workspace",
                return_value=True,
            ),
            patch(
                "loyalty.api.views.user_can_manage_loyalty_strategy",
                return_value=True,
            ),
        ):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["capabilities"],
            ["create_tier", "create_plan", "create_reward"],
        )

        with (
            patch(
                "loyalty.api.views.user_can_view_loyalty_workspace",
                return_value=True,
            ),
            patch(
                "loyalty.api.views.user_can_manage_loyalty_strategy",
                return_value=False,
            ),
        ):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["capabilities"], [])
        self.assertEqual(response.json()["links"], {})

    def test_owner_refuses_strategy_mutation_without_manage_permission(self):
        self.client.force_login(self.member)
        payload = {
            "program_id": str(self.program.pk),
            "name": "Niveau non autorisé",
            "code": "NO_ACCESS",
            "threshold_points": 75,
        }
        with (
            patch(
                "loyalty.api.views.get_programs_visible_to",
                return_value=LoyaltyProgram.objects.filter(pk=self.program.pk),
            ),
            patch(
                "loyalty.api.views.user_can_manage_loyalty_strategy",
                return_value=False,
            ),
        ):
            response = self.client.post(
                "/api/v1/loyalty/tiers/", payload,
            )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(
            LoyaltyTier.objects.filter(code="NO_ACCESS").exists()
        )


class SpaceLoyaltyCreationTests(TestCase):
    def setUp(self):
        from authorization.constants import SystemRoleCode
        from authorization.platform_services import grant_platform_role
        from authorization.services import grant_space_role
        from rest_framework.test import APIClient

        users = get_user_model()
        self.owner = users.objects.create_user(username="program-creator")
        self.finance = users.objects.create_user(username="program-finance")
        self.marketing = users.objects.create_user(username="program-marketing")
        self.platform = users.objects.create_user(username="program-platform")
        self.space = Organization.objects.create(name="Studio", slug="studio", created_by=self.owner)
        self.other_space = Organization.objects.create(name="Other", created_by=self.owner)
        for space in (self.space, self.other_space):
            grant_space_role(profile=self.owner, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        grant_space_role(profile=self.finance, space=self.space, role=SystemRoleCode.FINANCE,
                         granted_by=self.owner)
        grant_space_role(profile=self.marketing, space=self.space, role=SystemRoleCode.MARKETING,
                         granted_by=self.owner)
        grant_platform_role(profile=self.platform, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.platform)
        self.api = APIClient()
        self.payload = {"organization_id": str(self.space.pk), "name": "Club du Studio",
                        "points_name": "étoiles", "points_per_order": 7, "points_per_ticket": 2,
                        "points_per_checkin": 0, "is_active": True}
        self.path = f"/api/v1/loyalty/programs/?organization={self.space.pk}&scope=space"

    def test_collective_owner_owner_link_create_and_follow_real_program(self):
        self.api.force_authenticate(self.owner)
        workspace = self.api.get(f"/api/v1/organizations/workspaces/{self.space.slug}/")
        self.assertEqual(workspace.status_code, 200)
        module = next(item for item in workspace.data["modules"] if item["key"] == "loyalty")
        self.assertIn("manage", module["capabilities"])
        self.assertEqual(module["links"]["create_program"], self.path)
        self.assertEqual(self.api.get(self.path).data, [])
        response = self.api.post(self.path, self.payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["organization_id"], str(self.space.pk))
        row = LoyaltyProgram.objects.get(organization=self.space)
        self.assertEqual(row.points_per_order, 7)
        self.assertEqual(row.points_per_checkin, 0)
        self.assertEqual(row.created_by, self.owner)
        self.assertEqual(self.api.get(module["links"]["program"]).data["program"]["id"], str(row.pk))
        self.assertEqual(self.api.post(self.path, self.payload, format="json").status_code, 400)
        self.assertEqual(LoyaltyProgram.objects.filter(organization=self.space).count(), 1)

    def test_finance_platform_foreign_and_inactive_program(self):
        for actor in (self.finance, self.platform):
            self.api.force_authenticate(actor)
            self.assertEqual(self.api.get(self.path).status_code, 404)
            self.assertEqual(self.api.post(self.path, self.payload, format="json").status_code, 404)
        self.api.force_authenticate(self.owner)
        foreign = {**self.payload, "organization_id": str(self.other_space.pk)}
        self.assertEqual(self.api.post(self.path, foreign, format="json").status_code, 404)
        existing = LoyaltyProgram.objects.create(organization=self.space, created_by=self.owner,
                                                 name="Ancien programme", is_active=False)
        self.assertEqual(self.api.get(self.path).data[0]["id"], str(existing.pk))
        self.assertEqual(self.api.post(self.path, self.payload, format="json").status_code, 400)
        self.assertEqual(LoyaltyProgram.objects.filter(organization=self.space).count(), 1)


    def test_web_space_entry_creates_uuid_owner_program_and_preserves_creator(self):
        from django.urls import reverse
        self.client.force_login(self.owner)
        hub = self.client.get(f"/spaces/{self.space.slug}/loyalty/", follow=True)
        self.assertEqual(hub.status_code, 200)
        workspace = reverse("loyalty:workspace", args=[self.space.slug])
        self.assertContains(hub, workspace)
        owner_screen = self.client.get(workspace)
        edit = reverse("loyalty:program-edit", args=[self.space.slug])
        self.assertContains(owner_screen, edit)
        form = self.client.get(edit)
        self.assertEqual(form.status_code, 200)
        posted = self.client.post(edit, {
            **{k: v for k, v in self.payload.items() if k != "organization_id"},
            "is_active": "on",
        }, follow=True)
        self.assertEqual(posted.status_code, 200)
        row = LoyaltyProgram.objects.get(organization=self.space)
        self.assertEqual(row.created_by, self.owner)
        self.assertEqual(row.points_per_order, 7)
        self.assertContains(posted, "Club du Studio")
        self.client.force_login(self.marketing)
        edited = self.client.post(edit, {
            **{k: v for k, v in self.payload.items() if k != "organization_id"},
            "name": "Club ajusté", "is_active": "on",
        }, follow=True)
        self.assertContains(edited, "Club ajusté")
        row.refresh_from_db()
        self.assertEqual(row.created_by, self.owner)
        self.assertEqual(row.name, "Club ajusté")
        self.assertEqual(LoyaltyProgram.objects.filter(organization=self.space).count(), 1)
        self.client.force_login(self.finance)
        self.assertEqual(self.client.get(edit).status_code, 403)

    def test_paid_plan_scoped_owner_member_and_finance_continuity(self):
        from django.urls import reverse
        self.api.force_authenticate(self.marketing)
        program = LoyaltyProgram.objects.create(organization=self.space, created_by=self.owner, name="Club")
        url = f"/api/v1/loyalty/organizations/{self.space.slug}/?scope=space"
        owner = self.api.get(url)
        self.assertEqual(owner.status_code, 200)
        self.assertNotIn("my_account", owner.data)
        path = owner.data["links"]["create_plan"]
        payload = {"program_id": str(program.pk), "name": "Premium", "code": "PREMIUM",
                   "price": "25.50", "currency": "CDF", "duration_days": 30}
        created = self.api.post(path, payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["program_id"], str(program.pk))
        self.assertEqual(created.data["price"], "25.50")
        self.assertFalse(created.data["is_free"])
        self.assertEqual(self.api.post(path, payload, format="json").status_code, 400)
        foreign = LoyaltyProgram.objects.create(organization=self.other_space, created_by=self.owner, name="Foreign")
        self.assertEqual(self.api.post(path, {**payload, "program_id": str(foreign.pk)}, format="json").status_code, 404)
        self.api.force_authenticate(self.finance)
        self.assertEqual(self.api.get(url).data["capabilities"], [])
        self.assertEqual(self.api.post(path, {**payload, "code": "DENIED"}, format="json").status_code, 404)
        self.api.force_authenticate(self.platform)
        self.assertEqual(self.api.get(url).status_code, 404)
        self.api.force_authenticate(self.marketing)
        self.space.public_profile = False
        self.space.save(update_fields=["public_profile"])
        member = get_user_model().objects.create_user(username="paid-private-member")
        outsider = get_user_model().objects.create_user(username="paid-private-outsider")
        LoyaltyAccount.objects.create(program=program, user=member)
        self.api.force_authenticate(outsider)
        join = "/api/v1/loyalty/memberships/join/"
        self.assertEqual(self.api.post(join, {"plan_id": created.data["id"]}, format="json").status_code, 403)
        self.assertFalse(MembershipSubscription.objects.filter(user=outsider).exists())
        self.api.force_authenticate(member)
        personal = self.api.get(f"/api/v1/loyalty/me/programs/{program.pk}/")
        self.assertIn("join", personal.data["program"]["membership_plans"][0]["capabilities"])
        terms = {"plan_id": created.data["id"], "expected_price": "25.50",
                 "expected_currency": "CDF", "expected_duration_days": 30}
        stale = self.api.post(join, {**terms, "expected_price": "10.00"}, format="json")
        self.assertEqual(stale.status_code, 400)
        self.assertFalse(MembershipSubscription.objects.filter(user=member).exists())
        pending = self.api.post(join, terms, format="json")
        self.assertEqual(pending.status_code, 201)
        self.assertEqual(pending.data["status"], "pending")
        self.assertEqual(pending.data["price_amount"], "25.50")
        sub = MembershipSubscription.objects.get(pk=pending.data["id"])
        self.assertIsNone(sub.activated_at)
        self.client.force_login(self.marketing)
        self.client.post(reverse("loyalty:membership-activate", args=[sub.pk]))
        sub.refresh_from_db()
        self.assertEqual(sub.status, MembershipStatus.PENDING)
        self.client.force_login(self.finance)
        workspace = self.client.get(reverse("loyalty:workspace", args=[self.space.slug]))
        self.assertContains(workspace, reverse("loyalty:membership-activate", args=[sub.pk]))
        self.client.post(reverse("loyalty:membership-activate", args=[sub.pk]))
        sub.refresh_from_db()
        self.assertEqual(sub.status, MembershipStatus.ACTIVE)
        self.assertEqual(sub.activation_source, "manual")
        self.assertEqual(sub.activated_by, self.finance)
        self.assertEqual((sub.ends_at - sub.starts_at).days, 30)

    def test_web_plan_create_with_owner_promotion_and_duplicate_is_form_error(self):
        from django.urls import reverse
        from promotions.models import Promotion, DiscountType
        program = LoyaltyProgram.objects.create(organization=self.space, created_by=self.owner, name="Club")
        promo = Promotion.objects.create(organization=self.space, created_by=self.owner,
                                         name="Remise", discount_type=DiscountType.PERCENT, discount_value=10)
        foreign = Promotion.objects.create(organization=self.other_space, created_by=self.owner,
                                            name="Etranger", discount_type=DiscountType.PERCENT, discount_value=10)
        path = reverse("loyalty:plan-create", args=[self.space.slug])
        payload = {"name": "Premium", "code": "PREMIUM", "price": "25.50", "currency": "CDF",
                   "duration_days": 30, "points_multiplier": "1.00", "join_bonus_points": 0,
                   "benefit_promotion": str(promo.pk), "is_active": "on"}
        self.client.force_login(self.marketing)
        page = self.client.get(path)
        self.assertEqual(page.status_code, 200)
        posted = self.client.post(path, payload, follow=True)
        self.assertEqual(posted.status_code, 200)
        self.assertEqual(posted.redirect_chain[0][0], reverse("loyalty:workspace", args=[self.space.slug]))
        plan = MembershipPlan.objects.get(program=program)
        self.assertEqual(plan.created_by, self.marketing)
        self.assertEqual(plan.benefit_promotion, promo)
        duplicate = self.client.post(path, payload)
        self.assertEqual(duplicate.status_code, 200)
        self.assertTrue(duplicate.context["form"].errors)
        denied = self.client.post(path, {**payload, "code": "FOREIGN", "benefit_promotion": str(foreign.pk)})
        self.assertEqual(denied.status_code, 200)
        self.assertIn("benefit_promotion", denied.context["form"].errors)
        self.assertEqual(MembershipPlan.objects.filter(program=program).count(), 1)


    def test_space_membership_history_is_minimal_paged_and_owner_scoped(self):
        from django.utils import timezone

        program = LoyaltyProgram.objects.create(organization=self.space, created_by=self.owner, name="Club")
        foreign_program = LoyaltyProgram.objects.create(organization=self.other_space, created_by=self.owner, name="Foreign")
        plan = MembershipPlan.objects.create(program=program, created_by=self.owner, name="Formule", code="VIEW", price=12)
        foreign_plan = MembershipPlan.objects.create(program=foreign_program, created_by=self.owner, name="Foreign", code="VIEW", price=0)
        now = timezone.now()
        rows = MembershipSubscription.objects.bulk_create([
            MembershipSubscription(program=program, plan=plan, user=self.marketing, status=MembershipStatus.CANCELLED)
            for _ in range(51)
        ])
        MembershipSubscription.objects.filter(program=program).update(requested_at=now)
        MembershipSubscription.objects.create(program=foreign_program, plan=foreign_plan, user=self.marketing)
        path = f"/api/v1/loyalty/organizations/{self.space.slug}/programs/{program.pk}/memberships/"
        self.api.force_authenticate(self.owner)
        detail = self.api.get(f"/api/v1/loyalty/organizations/{self.space.slug}/?scope=space")
        self.assertEqual(detail.data["memberships_url"], path)
        first = self.api.get(path)
        self.assertEqual(first.status_code, 200)
        self.assertIn("no-store", first["Cache-Control"])
        self.assertEqual(first.data["organization_id"], str(self.space.pk))
        self.assertEqual(first.data["program_id"], str(program.pk))
        self.assertEqual(len(first.data["results"]), 50)
        cursor = first.data["next_cursor"]
        self.assertTrue(cursor)
        self.assertEqual(set(first.data["results"][0]), {
            "id", "member_name", "plan_name", "status", "requested_at", "starts_at", "ends_at",
        })
        second = self.api.get(path, {"cursor": cursor})
        self.assertEqual(second.status_code, 200)
        self.assertIsNone(second.data["next_cursor"])
        all_ids = [item["id"] for page in (first, second) for item in page.data["results"]]
        self.assertEqual(len(all_ids), 51)
        self.assertEqual(set(all_ids), {str(row.pk) for row in rows})
        self.assertEqual(self.api.get(path, {"cursor": cursor + "x"}).status_code, 400)
        self.assertEqual(self.api.get(path.replace(str(program.pk), str(foreign_program.pk))).status_code, 404)
        self.api.force_authenticate(self.finance)
        self.assertEqual(self.api.get(path).status_code, 200)
        self.assertEqual(self.api.get(path, {"cursor": cursor}).status_code, 400)
        self.api.force_authenticate(self.platform)
        denied = self.api.get(path)
        self.assertEqual(denied.status_code, 404)
        self.assertIn("no-store", denied["Cache-Control"])
        self.api.force_authenticate(self.owner)
        with patch("loyalty.api.views.has_direct_space_permission", return_value=False):
            self.assertEqual(self.api.get(path, {"cursor": cursor}).status_code, 404)
        self.assertEqual(MembershipSubscription.objects.filter(program=program).count(), 51)
