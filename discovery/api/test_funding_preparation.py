"""Q04: published contribution terms, Preparation resources, exact Payment owner."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from activities.models import ActivityStatus, ActivityVisibility
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from funding.models import FundingContribution
from funding.selectors import funding_progress
from funding.services import create_funding, create_funding_contribution, update_funding
from groups.models import (
    ActivityGroupEligibility, ActivityGroupEligibilityStatus, Group, GroupMembership, GroupMembershipStatus,
)
from organizations.models import Organization
from payments.models import Payment, PaymentObligation
from preparation.models import ResourceKind, ResourceVisibility
from preparation.services import create_resource, publish_resource


class FundingPreparationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="q04-fin-owner", email="q04-fin-owner@example.test")
        self.member = User.objects.create_user(username="q04-fin-member", email="q04-fin-member@example.test")
        self.other = User.objects.create_user(username="q04-fin-other", email="q04-fin-other@example.test")
        UserProfile.objects.update_or_create(user=self.owner, defaults={"public_profile":True,"searchable":True})
        self.space = Organization.objects.create(name="Q04 Funding Space", slug="q04-funding-space", created_by=self.owner)
        grant_space_role(profile=self.member, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner, source="test")
        now = timezone.now()
        self.config = dict(title="Financer une préparation", short_description="Acquérir du matériel.",
            currency="USD",target_amount=Decimal("100.00"),minimum_contribution=Decimal("5.00"),
            maximum_contribution=Decimal("25.00"),opens_at=now-timedelta(days=1),closes_at=now+timedelta(days=2),
            status=ActivityStatus.PUBLISHED,visibility=ActivityVisibility.PUBLIC)
        self.funding = create_funding(actor=self.owner, **self.config)
        self.activity = self.funding.activity
        for visibility,title,text in ((ResourceVisibility.PUBLIC,"Guide de contribution","Lire les conditions de la collecte."),
                                      (ResourceVisibility.RESTRICTED,"SECRET FINANCEMENT","Information confidentielle.")):
            resource=create_resource(actor=self.owner,activity=self.activity,key=visibility,title=title,
                kind=ResourceKind.TEXT,text_content=text,visibility=visibility)
            publish_resource(resource=resource,actor=self.owner)

    def detail(self, web=False):
        return reverse("discovery:possibility-detail" if web else "discovery_api:item-detail",
                       kwargs={"family":"funding_activity","item_id":self.activity.pk})

    def owner_url(self, action="detail", api=False):
        return reverse(("funding_api:" if api else "funding:")+action,kwargs={"pk":self.funding.pk})

    def post_api(self, amount="10.00", currency="USD", ref="q04-funding-reference"):
        return self.client.post(self.owner_url("contribute",api=True),
            {"amount":amount,"expected_currency":currency,"client_reference":ref},content_type="application/json")

    def test_read_conditions_and_public_resource_then_contribute_owner(self):
        response=self.client.get(self.detail())
        self.assertEqual(response.status_code,200,response.content)
        item=response.json()["data"]["item"]; context=item["funding_context"]
        self.assertEqual(context["funding_id"],str(self.funding.pk))
        self.assertEqual(context["minimum_contribution"],"5.00")
        self.assertEqual(context["maximum_contribution"],"25.00")
        self.assertEqual(context["currency"],"USD")
        self.assertTrue(context["closes_at_label"])
        self.assertEqual([r["title"] for r in item["resources"]],["Guide de contribution"])
        self.assertContains(self.client.get(item["resources"][0]["read_url"]),"Lire les conditions de la collecte.")
        web=self.client.get(self.detail(web=True))
        self.assertContains(web,"Conditions de contribution")
        self.assertContains(web,"Minimum : 5.00 USD")
        self.assertContains(web,"Guide de contribution")
        self.assertNotContains(web,"SECRET FINANCEMENT")
        self.assertContains(web,context["links"]["web"])
        self.assertContains(self.client.get(context["links"]["web"]),"Se connecter pour contribuer")
        self.assertEqual(FundingContribution.objects.count(),0)
        self.client.force_login(self.member)
        owner=self.client.get(context["links"]["web"])
        self.assertContains(owner,'name="expected_currency" value="USD"')
        self.assertContains(owner,"Maximum")
        self.assertIn("no-store",owner["Cache-Control"])
        native=self.client.get(self.owner_url("public-detail",api=True)).json()
        self.assertEqual(native["minimum_contribution"],context["minimum_contribution"])
        self.assertEqual(native["closes_at"],context["closes_at"])
        self.assertEqual(native["remaining_amount"],"100.00")
        self.assertTrue(native["operator_name"])
        bad=self.client.post(self.owner_url("contribute"),{"amount":"4.00","expected_currency":"USD","client_reference":"invalid"})
        self.assertEqual(bad.status_code,302)
        self.assertEqual(FundingContribution.objects.count(),0)
        result=self.client.post(self.owner_url("contribute"),{"amount":"10.00","expected_currency":"USD","client_reference":"q04-funding-reference"})
        self.assertEqual(result.status_code,302)
        contribution=FundingContribution.objects.get()
        self.assertEqual(contribution.amount,Decimal("10.00"))
        self.assertEqual(contribution.currency,"USD")
        self.assertEqual(contribution.contributor_profile,self.member)
        self.assertEqual(contribution.payment_obligation.payer_profile,self.member)
        self.assertEqual(result.url,reverse("payments:obligation-start",kwargs={"obligation_pk":contribution.payment_obligation_id}))
        with override_settings(PAYMENTS_SANDBOX_ENABLED=False):
            start=self.client.get(result.url)
            self.assertContains(start,"Retour au financement")
            self.assertContains(start,self.owner_url())
            self.assertContains(start,"Aucun service de paiement")
            self.assertNotContains(start,"Continuer le paiement")
        with override_settings(PAYMENTS_SANDBOX_ENABLED=True):
            self.assertContains(self.client.get(result.url),"Continuer le paiement")
        self.assertEqual(contribution.payment_obligation.status,"pending")
        self.assertEqual(funding_progress(self.funding).raised_amount,Decimal("0.00"))
        self.assertEqual(Payment.objects.count(),0)
        replay=self.post_api()
        self.assertEqual(replay.status_code,201,replay.content)
        self.assertEqual(replay.json()["payment_obligation_id"],str(contribution.payment_obligation_id))
        self.assertEqual(FundingContribution.objects.count(),1)
        self.assertEqual(PaymentObligation.objects.count(),1)
        collective=self.client.get(self.detail(web=True),{"context":"space","space":self.space.slug})
        self.assertContains(collective,"Conditions de contribution")
        self.assertNotContains(collective,context["links"]["web"])
        self.client.force_login(self.other)
        self.assertIsNone(self.client.get(self.owner_url("contribute",api=True),{"client_reference":"q04-funding-reference"}).json()["contribution"])
        self.assertEqual(self.client.get(f"/api/v1/payments/obligations/{contribution.payment_obligation_id}/").status_code,404)
        self.assertEqual(self.client.get(result.url).status_code,404)

    def test_displayed_currency_is_checked_before_obligation_and_cannot_mix_progress(self):
        self.client.force_login(self.member)
        self.assertContains(self.client.get(self.owner_url()),'name="expected_currency" value="USD"')
        update_funding(actor=self.owner,funding=self.funding,**{**self.config,"currency":"EUR"})
        stale=self.post_api()
        self.assertEqual(stale.status_code,400,stale.content)
        self.assertIn("expected_currency",str(stale.json()))
        stale_web=self.client.post(self.owner_url("contribute"),{"amount":"10.00","expected_currency":"USD","client_reference":"stale-web"})
        self.assertEqual(stale_web.url,self.owner_url())
        self.assertEqual(FundingContribution.objects.count(),0)
        self.assertEqual(PaymentObligation.objects.count(),0)
        self.assertContains(self.client.get(self.owner_url()),'name="expected_currency" value="EUR"')
        fresh=self.post_api(currency="EUR")
        self.assertEqual(fresh.status_code,201,fresh.content)
        with self.assertRaises(ValidationError):
            update_funding(actor=self.owner,funding=self.funding,**self.config)
        self.funding.refresh_from_db()
        self.assertEqual(self.funding.currency,"EUR")
        self.funding.currency="USD"
        with self.assertRaises(ValidationError):
            self.funding.save()
        self.assertEqual(FundingContribution.objects.get().currency,"EUR")
        self.assertEqual(PaymentObligation.objects.get().currency,"EUR")
        self.assertEqual(Payment.objects.count(),0)

    def test_group_and_owner_visibility_gates_apply_at_every_public_entry(self):
        group=Group.objects.create(owner_profile=self.owner,created_by=self.owner,name="Q04 membres")
        ActivityGroupEligibility.objects.create(group=group,activity=self.activity,status=ActivityGroupEligibilityStatus.APPROVED,
            requested_by=self.owner,decided_by=self.owner,decided_at=timezone.now())
        membership=GroupMembership.objects.create(group=group,profile=self.member)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.detail()).status_code,200)
        self.assertEqual(self.client.get(self.owner_url()).status_code,200)
        self.assertEqual(self.client.get(self.owner_url("public-detail",api=True)).status_code,200)
        membership.status=GroupMembershipStatus.SUSPENDED;membership.save(update_fields=["status"])
        for url in (self.detail(),self.owner_url(),self.owner_url("public-detail",api=True)):
            self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.client.post(self.owner_url("contribute"),{"amount":"10.00","expected_currency":"USD"}).status_code,404)
        self.assertEqual(self.post_api().status_code,404)
        with self.assertRaises(PermissionDenied):
            create_funding_contribution(funding=self.funding,actor=self.member,amount="10.00",expected_currency="USD")
        membership.status=GroupMembershipStatus.ACTIVE;membership.save(update_fields=["status"])
        UserProfile.objects.filter(user=self.owner).update(public_profile=False)
        self.assertEqual(self.client.get(self.owner_url()).status_code,404)
        self.assertEqual(self.client.get(self.detail()).status_code,404)
        self.assertEqual(self.client.get(self.owner_url("public-detail",api=True)).status_code,404)
        self.assertEqual(FundingContribution.objects.count(),0)
        self.assertEqual(PaymentObligation.objects.count(),0)
