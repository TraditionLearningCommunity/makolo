"""Deterministic Obtention: published preparation, owner start, pinned facts."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import ActivityStatus, ActivityVisibility, OccurrenceStatus
from activities.services import create_occurrence
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from groups.models import ActivityGroupEligibility, ActivityGroupEligibilityStatus, Group
from journeys.models import Journey
from organizations.models import Organization
from obtention.services import create_obtention, revise_obtention
from preparation.models import ResourceKind, ResourceVisibility
from preparation.services import create_resource, publish_resource
from requirements.contracts import RequirementMode


class ObtentionPreparationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="q04-obt-owner", email="q04-obt-owner@example.test")
        from accounts.models import UserProfile
        UserProfile.objects.update_or_create(user=self.owner, defaults={"public_profile": True, "searchable": True})
        self.beneficiary = User.objects.create_user(username="q04-obt-person", email="q04-obt-person@example.test")
        self.other = User.objects.create_user(username="q04-obt-other", email="q04-obt-other@example.test")
        self.space = Organization.objects.create(name="Q04 collectif", slug="q04-obt-space", created_by=self.owner)
        grant_space_role(profile=self.beneficiary, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner, source="test")
        self.definition = dict(
            title="Kit de formation", targets=[{"title":"Kit", "quantity":"1"}],
            modes=["receive"], result_label="Kit remis",
            status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
            plan_steps=[{"key":"identity","actor_kind":"beneficiary","kind":"action","title":"Confirmer mon identité"}],
            requirements=[{"key":"identity-required","title":"Identité confirmée","description":"Présenter un justificatif.","mode":RequirementMode.ACTION,"step_key":"identity","is_mandatory":True}],
        )
        self.obtention = create_obtention(actor=self.owner, **self.definition)
        self.activity = self.obtention.activity
        now=timezone.now()
        create_occurrence(activity=self.activity, timezone="Africa/Lubumbashi", start_at=now+timedelta(days=1), end_at=now+timedelta(days=2), status=OccurrenceStatus.SCHEDULED)
        for visibility, title in ((ResourceVisibility.PUBLIC,"Guide de préparation"),(ResourceVisibility.PARTICIPANT,"DOCUMENT PRIVE Q04")):
            resource=create_resource(activity=self.activity, actor=self.owner, key=visibility, title=title,
                                     kind=ResourceKind.TEXT, text_content="Lire avant le retrait.", visibility=visibility)
            publish_resource(resource=resource, actor=self.owner)

    def n2(self, web=False):
        return reverse("discovery:possibility-detail" if web else "discovery_api:item-detail",
                       kwargs={"family":"activity","item_id":self.activity.pk})

    def owner_url(self, action="detail", api=False):
        return reverse(("obtention_api:" if api else "obtention:")+action, kwargs={"pk":self.obtention.pk})

    def test_public_conditions_resource_and_exact_owner_action(self):
        self.client.force_login(self.beneficiary)
        response=self.client.get(self.n2())
        self.assertEqual(response.status_code,200,response.content)
        item=response.json()["data"]["item"]; context=item["obtention_context"]
        self.assertEqual(context["activity_id"],str(self.activity.pk))
        self.assertEqual(context["configuration_version"],1)
        self.assertEqual(context["requirements"][0]["title"],"Identité confirmée")
        self.assertNotIn("evaluator_config",context["requirements"][0])
        self.assertNotIn("state",context["requirements"][0])
        self.assertEqual([r["title"] for r in item["resources"]],["Guide de préparation"])
        self.assertContains(self.client.get(item["resources"][0]["read_url"]),"Lire avant le retrait.")
        web=self.client.get(self.n2(web=True))
        self.assertContains(web,"Identité confirmée")
        self.assertContains(web,"Guide de préparation")
        self.assertNotContains(web,"DOCUMENT PRIVE Q04")
        self.assertContains(web,context["links"]["web"])
        owner=self.client.get(context["links"]["web"])
        self.assertContains(owner,"Identité confirmée")
        self.assertIn("no-store",owner["Cache-Control"])
        self.assertIn("no-store",self.client.get(self.owner_url(api=True))["Cache-Control"])
        self.assertContains(owner,'name="configuration_version" value="1"')
        self.assertEqual(Journey.objects.count(),0)
        start=self.client.post(self.owner_url("start"),{"mode":"receive","configuration_version":"1"})
        self.assertEqual(start.status_code,302)
        journey=Journey.objects.get()
        self.assertEqual(journey.beneficiary,self.beneficiary)
        self.assertEqual(journey.obtention_context.configuration.version,1)
        assessment=journey.requirement_assessments.get()
        self.assertEqual(assessment.requirement.key,"identity-required")
        self.assertEqual(assessment.journey_step.title,"Confirmer mon identité")
        self.assertEqual(assessment.state,"unassessed")
        self.assertEqual(start.url,reverse("obtention:journey", kwargs={"pk":journey.pk}))
        self.assertContains(self.client.get(start.url),"Confirmer mon identité")
        # The existing owner API replay and Web replay converge on this Journey.
        replay=self.client.post(self.owner_url("journey-create",api=True),{"mode":"receive","configuration_version":1},content_type="application/json")
        self.assertEqual(replay.status_code,200,replay.content)
        self.assertEqual(replay.json()["id"],str(journey.pk))
        self.assertEqual(self.client.post(self.owner_url("start"),{"mode":"receive","configuration_version":"1"}).url,start.url)
        self.assertEqual(Journey.objects.count(),1)
        next_item=self.client.get(self.n2()).json()["data"]["item"]
        self.assertEqual(next_item["journey_continuation"]["links"]["web"],start.url)
        # The Web context has an explicit supported selector.
        collective_web=self.client.get(self.n2(web=True),{"context":"space","space":self.space.slug})
        self.assertContains(collective_web,"Identité confirmée")
        self.assertNotContains(collective_web,"Préparer ma démarche")
        self.assertNotContains(collective_web,start.url)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(start.url).status_code,404)
        self.assertNotIn("journey_continuation",self.client.get(self.n2()).json()["data"]["item"])
        from journeys.services import create_journey
        from journeys.models import WorkflowKind
        unrelated=create_journey(initiated_by=self.other, beneficiary=self.other,
                                 activity=self.activity, workflow=WorkflowKind.FULFILLMENT)
        self.assertEqual(self.client.get(reverse("obtention:journey",kwargs={"pk":unrelated.pk})).status_code,404)
        self.assertEqual(self.client.get(reverse("obtention_api:journey-detail",kwargs={"pk":unrelated.pk})).status_code,404)


    def test_stale_revision_and_group_gate_never_create_journey(self):
        self.client.force_login(self.beneficiary)
        self.assertContains(self.client.get(self.owner_url()),"Identité confirmée")
        revised=dict(self.definition)
        revised["requirements"]=[{"key":"new-condition","title":"Nouvelle condition","mode":RequirementMode.VERIFICATION}]
        revised["plan_steps"]=[]
        revise_obtention(obtention=self.obtention,actor=self.owner,**revised)
        stale=self.client.post(self.owner_url("journey-create",api=True),{"mode":"receive","configuration_version":1},content_type="application/json")
        self.assertEqual(stale.status_code,400,stale.content)
        self.assertIn("configuration_version",str(stale.json()))
        self.assertEqual(self.client.post(self.owner_url("start"),{"mode":"receive","configuration_version":"1"}).url,self.owner_url())
        self.assertEqual(Journey.objects.count(),0)
        self.assertContains(self.client.get(self.owner_url()),"Nouvelle condition")
        group=Group.objects.create(name="Groupe Q04",space=self.space,created_by=self.owner)
        ActivityGroupEligibility.objects.create(group=group,activity=self.activity,status=ActivityGroupEligibilityStatus.APPROVED,
            requested_by=self.owner,decided_by=self.owner,decided_at=timezone.now())
        self.assertEqual(self.client.get(self.n2()).status_code,404)
        self.assertEqual(self.client.get(self.owner_url()).status_code,404)
        self.assertEqual(self.client.post(self.owner_url("start"),{"mode":"receive","configuration_version":"2"}).status_code,404)
        self.assertEqual(self.client.post(self.owner_url("journey-create",api=True),{"mode":"receive","configuration_version":2},content_type="application/json").status_code,404)
        self.assertEqual(Journey.objects.count(),0)
