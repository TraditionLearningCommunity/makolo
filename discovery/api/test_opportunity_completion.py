"""Q04: owner facts and deterministic Opportunity-to-Service continuity."""
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, ActivityStatus, ActivityVisibility
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from geography.models import Zone
from groups.models import ActivityGroupEligibility, ActivityGroupEligibilityStatus, Group
from journeys.models import Journey
from opportunities.models import (
    Opportunity, OpportunityKind, OpportunityPublicationStatus, OpportunityRequirement,
    OpportunityRequirementKind, OpportunityRevision, OpportunitySource,
    OpportunitySourceType, OpportunityZone, OpportunityZoneRole,
)
from organizations.models import Organization
from services.models import OpportunityPolicy, ServiceDetails, ServiceKind, ServiceIntakeQuestion, ServiceIntakeQuestionType


class OpportunityCompletionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="q04-owner", email="q04-owner@example.test")
        self.user = User.objects.create_user(username="q04-user", email="q04-user@example.test")
        self.other = User.objects.create_user(username="q04-other", email="q04-other@example.test")
        self.space = Organization.objects.create(name="Q04 Space", slug="q04-space", created_by=self.owner)
        grant_space_role(profile=self.user, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        self.now = timezone.now()
        self.opp, self.revision = self._opportunity("Q04 Bourse", published=True)
        self.draft, _ = self._opportunity("Q04 Secret", published=False)
        self.future, _ = self._opportunity("Q04 Future", opens=self.now + timedelta(days=3))
        self.closed, _ = self._opportunity("Q04 Fermée", deadline=self.now - timedelta(days=1))
        self.service = self._service("Q04 Assistance")
        self.private = self._service("Q04 Privé", visibility=ActivityVisibility.PRIVATE)
        self.incompatible = self._service("Q04 Sans opportunité", policy=OpportunityPolicy.NONE)
        self.gated = self._service("Q04 Groupe")
        group = Group.objects.create(name="Q04 groupe", space=self.space, created_by=self.owner)
        ActivityGroupEligibility.objects.create(
            group=group, activity=self.gated.activity, status=ActivityGroupEligibilityStatus.APPROVED,
            requested_by=self.owner, decided_by=self.owner, decided_at=self.now,
        )

    def _opportunity(self, title, *, published=True, opens=None, deadline=None):
        opp = Opportunity.objects.create(kind=OpportunityKind.SCHOLARSHIP, created_by=self.owner)
        revision = OpportunityRevision.objects.create(
            opportunity=opp, version=1, title=title, issuer_name="Fondation Q04", timezone="Africa/Lubumbashi",
            opens_at=opens or self.now - timedelta(days=3),
            deadline_at=deadline or self.now + timedelta(days=10),
            application_instructions="Déposer le dossier chez son émetteur.",
            remote_allowed=True, created_by=self.owner,
        )
        OpportunityRequirement.objects.create(
            revision=revision, kind=OpportunityRequirementKind.DOCUMENT,
            title="Diplôme publié", description="Joindre une copie officielle.",
            is_mandatory=True,
        )
        OpportunitySource.objects.create(
            opportunity=opp, source_type=OpportunitySourceType.OFFICIAL,
            source_name="Source Q04", url="https://example.test/q04",
        )
        if title == "Q04 Bourse":
            zone = Zone.objects.create(name="Lubumbashi", country_code="CD")
            OpportunityZone.objects.create(revision=revision, zone=zone, role=OpportunityZoneRole.LOCATION)
            zone = Zone.objects.create(name="Kinshasa", country_code="CD")
            OpportunityZone.objects.create(revision=revision, zone=zone, role=OpportunityZoneRole.ELIGIBILITY)
        if published:
            OpportunityRevision.objects.filter(pk=revision.pk).update(published_at=self.now)
            Opportunity.objects.filter(pk=opp.pk).update(
                current_revision=revision, publication_status=OpportunityPublicationStatus.PUBLISHED,
                published_at=self.now,
            )
        return opp, revision

    def _service(self, title, *, policy=OpportunityPolicy.REQUIRED, visibility=ActivityVisibility.PUBLIC):
        activity = Activity.objects.create(
            space=self.space, created_by=self.owner, title=title,
            status=ActivityStatus.PUBLISHED, visibility=visibility,
        )
        return ServiceDetails.objects.create(activity=activity, service_kind=ServiceKind.APPLICATION_SUPPORT,
                                             opportunity_policy=policy)

    def _detail_url(self, opportunity=None, *, web=False):
        return reverse("discovery:possibility-detail" if web else "discovery_api:item-detail",
                       kwargs={"family": "opportunity", "item_id": (opportunity or self.opp).pk})

    def _detail(self, opportunity=None, params=None):
        response = self.client.get(self._detail_url(opportunity), params or {})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("no-store", response["Cache-Control"])
        return response.json()["data"]["item"]

    def test_browse_without_query_and_public_facts(self):
        response = self.client.get(reverse("discovery_api:items"))
        self.assertEqual(response.status_code, 200)
        rows = response.json()["data"]["results"]
        ids = {r["identity"]["resource"]["id"] for r in rows if r["identity"]["family"] == "opportunity"}
        self.assertEqual(ids, {str(self.opp.pk), str(self.future.pk)})
        item = self._detail()
        facts = item["opportunity_context"]
        self.assertEqual(facts["revision_id"], str(self.revision.pk))
        self.assertEqual(facts["requirements"][0]["state"], "unknown")
        self.assertTrue(facts["requirements"][0]["mandatory"])
        self.assertIn("copie officielle", facts["requirements"][0]["description"])
        self.assertEqual(facts["assistance_services"], [])
        self.assertNotIn("journey_continuation", item)
        self.assertEqual(item["resources"][0]["external_url"], "https://example.test/q04")
        self.assertEqual(self.client.get(self._detail_url(self.draft)).status_code, 404)

    def test_location_filter_uses_actual_published_location_not_eligibility(self):
        def opportunities_at(place):
            response = self.client.get(reverse("discovery_api:items"), {"place": place})
            self.assertEqual(response.status_code, 200)
            return {r["identity"]["resource"]["id"] for r in response.json()["data"]["results"]
                    if r["identity"]["family"] == "opportunity"}
        self.assertEqual(opportunities_at("Lubumbashi"), {str(self.opp.pk)})
        self.assertEqual(opportunities_at("Kinshasa"), set())

    def test_multiple_matching_opportunities_do_not_choose_one_silently(self):
        self._opportunity("Q04 Bourse jumelle")
        response = self.client.get(reverse("discovery:home"), {"q": "Q04 Bourse"})
        self.assertContains(response, "Q04 Bourse jumelle")
        self.assertNotContains(response, "Q04 Assistance")  # no text match and no unique context

    def test_precise_context_and_owner_journey_resume(self):
        self.client.force_login(self.user)
        item = self._detail()
        self.assertEqual(len(item["opportunity_context"]["assistance_services"]), 1)
        service = item["opportunity_context"]["assistance_services"][0]
        self.assertEqual(service["id"], str(self.service.pk))
        self.assertEqual(parse_qs(urlsplit(service["links"]["native"]).query), {"opportunity": [str(self.opp.pk)]})
        self.assertFalse(Journey.objects.filter(beneficiary=self.user).exists())
        self.assertNotIn("journey_continuation", item)
        web = self.client.get(self._detail_url(web=True))
        self.assertContains(web, "Diplôme publié")
        self.assertContains(web, "Obligatoire")
        self.assertContains(web, "Préparer ma démarche")
        self.assertContains(web, "Déposer le dossier")
        self.assertContains(web, "Source Q04")
        self.assertNotContains(web, "Q04 Privé")
        self.assertNotContains(web, "Q04 Groupe")
        self.assertNotContains(web, "Q04 Sans opportunité")
        start = self.client.get(service["links"]["web"])
        self.assertEqual(start.status_code, 200)
        self.assertEqual(start.context["initial_opportunity"].pk, self.opp.pk)
        endpoint = reverse("services-api:start", kwargs={"pk": self.service.pk})
        choices = self.client.get(endpoint, {"opportunity": self.opp.pk}).json()["opportunities"]["results"]
        self.assertEqual([candidate["id"] for candidate in choices], [str(self.opp.pk)])
        created = self.client.post(endpoint, {"opportunity": str(self.opp.pk), "objective": "Déposer un dossier"},
                                   content_type="application/json", HTTP_IDEMPOTENCY_KEY="q04-start-operation-key")
        self.assertEqual(created.status_code, 201, created.content)
        journey = Journey.objects.get(pk=created.json()["journey"]["id"])
        self.assertEqual(journey.service_context.opportunity_id, self.opp.pk)
        self.assertEqual(journey.service_context.opportunity_revision_id, self.revision.pk)
        detail = self._detail()
        handoff = detail["journey_continuation"]
        self.assertEqual(handoff["resource"]["id"], str(journey.pk))
        assessment = journey.service_context.requirement_assessments.get()
        self.assertEqual(detail["opportunity_context"]["requirements"][0]["state"], assessment.status)
        self.assertEqual(detail["opportunity_context"]["requirements"][0]["assessment_label"], assessment.get_status_display())
        self.assertContains(self.client.get(reverse("opportunities:detail", args=[self.opp.pk])),
                            "Reprendre ma démarche")
        self.assertContains(self.client.get(self._detail_url(web=True)), "Reprendre ma démarche")
        self.client.force_login(self.other)
        outsider = self._detail()
        self.assertNotIn("journey_continuation", outsider)
        self.assertEqual(outsider["opportunity_context"]["requirements"][0]["state"], "unknown")

    def test_personal_service_intake_is_reachable_and_submitted_once(self):
        question = ServiceIntakeQuestion.objects.create(
            service=self.service, key="motivation", prompt="Pourquoi cette démarche ?",
            question_type=ServiceIntakeQuestionType.SHORT_TEXT, is_required=True,
        )
        self.client.force_login(self.user)
        start = reverse("services-api:start", kwargs={"pk": self.service.pk})
        created = self.client.post(start, {"opportunity": str(self.opp.pk)}, content_type="application/json",
                                   HTTP_IDEMPOTENCY_KEY="q04-intake-operation-key")
        self.assertEqual(created.status_code, 201, created.content)
        journey = Journey.objects.get(pk=created.json()["journey"]["id"])
        intake = reverse("services-api:personal-intake", kwargs={"pk": journey.pk})
        personal = self.client.get(reverse("personal-detail-projections:journey-detail", kwargs={"pk": journey.pk}))
        self.assertEqual(personal.status_code, 200)
        self.assertIn("answer_intake", personal.json()["data"]["capabilities"])
        self.assertEqual(personal.json()["data"]["links"]["intake"], intake)
        self.assertContains(self.client.get(reverse("core:participant-journey-detail", kwargs={"pk": journey.pk})),
                            "Compléter ma demande")
        details = self.client.get(intake).json()
        self.assertTrue(details["can_edit"])
        self.assertEqual(details["questions"][0]["label"], question.prompt)
        missing = self.client.post(intake, {"answers": {}, "submit": True}, content_type="application/json")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(Journey.objects.get(pk=journey.pk).status, "draft")
        blank = self.client.post(intake, {"answers": {str(question.pk): "   "}, "submit": True},
                                 content_type="application/json")
        self.assertEqual(blank.status_code, 400)
        self.assertFalse(journey.service_intake_answers.exists())
        malformed = self.client.post(intake, {"answers": {}, "submit": 1}, content_type="application/json")
        self.assertEqual(malformed.status_code, 400)
        answers = {str(question.pk): "Préparer le dossier"}
        saved = self.client.post(intake, {"answers": answers}, content_type="application/json")
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertTrue(saved.json()["can_edit"])
        self.assertEqual(self.client.get(intake).json()["questions"][0]["value"], answers[str(question.pk)])
        web_intake = reverse("services:intake", kwargs={"pk": journey.pk})
        self.assertContains(self.client.get(web_intake), "Préparer le dossier")
        self.assertEqual(self.client.post(web_intake, {"action": "save", f"question_{question.pk}": "Modifié sur Web"}).status_code, 302)
        self.assertEqual(self.client.get(intake).json()["questions"][0]["value"], "Modifié sur Web")
        submitted = self.client.post(intake, {"answers": answers, "submit": True}, content_type="application/json")
        self.assertEqual(submitted.status_code, 200, submitted.content)
        self.assertFalse(submitted.json()["can_edit"])
        journey.refresh_from_db()
        self.assertNotEqual(journey.status, "draft")
        replay = self.client.post(intake, {"answers": answers, "submit": True}, content_type="application/json")
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertEqual(journey.transitions.filter(reason="service_intake_submitted").count(), 1)
        self.assertEqual(self.client.post(intake, {"answers": {str(question.pk): "Autre texte"}, "submit": True},
                                          content_type="application/json").status_code, 400)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(intake).status_code, 404)
        self.assertEqual(self.client.post(intake, {"answers": {}, "submit": True}, content_type="application/json").status_code, 404)

    def test_context_gates_and_invalid_selection(self):
        self.client.force_login(self.user)
        future = self._detail(self.future)
        self.assertEqual(future["opportunity_context"]["assistance_services"], [])
        self.assertGreater(len(future["opportunity_context"]["requirements"]), 0)
        collective = self._detail(params={"context": "space", "space": self.space.slug})
        self.assertEqual(collective["opportunity_context"]["assistance_services"], [])
        self.assertNotIn("journey_continuation", collective)
        endpoint = reverse("services-api:start", kwargs={"pk": self.service.pk})
        self.assertEqual(self.client.get(endpoint, {"opportunity": self.draft.pk}).status_code, 400)
        self.assertEqual(self.client.get(endpoint, {"opportunity": "invalid"}).status_code, 400)
        incompatible = reverse("services-api:start", kwargs={"pk": self.incompatible.pk})
        self.assertEqual(self.client.get(incompatible, {"opportunity": self.opp.pk}).status_code, 400)
        catalog = self.client.get(reverse("services:list"), {"opportunity": self.opp.pk})
        self.assertEqual(catalog.status_code, 200)
        self.assertContains(catalog, self.service.activity.title)
        self.assertNotContains(catalog, self.gated.activity.title)
        self.assertEqual(self.client.get(reverse("services:list"), {"opportunity": "invalid"}).status_code, 404)
