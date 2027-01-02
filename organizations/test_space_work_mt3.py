"""MT3 — Generic/Community N2 navigation and real owner-backed N3 handoffs."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from activities.models import Activity, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role, grant_space_role, revoke_mandate
from groups.models import Group, GroupMembership
from funding.models import FundingDetails
from funding.services import can_manage_funding
from journeys.models import (
    Journey, JourneyRequest, JourneyStatus, RequestPurpose, WorkflowKind,
)
from organizations.models import Organization, SpaceArchetype
from services.models import ServiceDetails, ServiceJourneyContext, ServiceKind


class SpaceWorkG1DepthTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="mt3-owner", password="x")
        self.outsider = User.objects.create_user(username="mt3-outsider", password="x")
        self.space = Organization.objects.create(
            name="Actions du quartier", slug="mt3-actions",
            created_by=self.owner, archetype=SpaceArchetype.COMMUNITY,
        )
        grant_space_role(
            profile=self.owner, space=self.space,
            role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner,
        )
        self.client.force_login(self.owner)

    def activity(self, title="Nettoyage du quartier", status="published"):
        return Activity.objects.create(
            title=title, status=status,
            created_by=self.owner, space=self.space,
        )

    def occurrence(self, activity, label="Action terrain", days=4):
        return Occurrence.objects.create(
            activity=activity, label=label,
            start_at=timezone.now() + timedelta(days=days),
            status=OccurrenceStatus.SCHEDULED,
        )

    def depth_url(self, kind, pk, **params):
        from urllib.parse import urlencode
        url = reverse(
            "organizations:space-work-depth",
            kwargs={"slug": self.space.slug, "kind": kind, "owner_id": pk},
        )
        return url + (f"?{urlencode(params)}" if params else "")

    def test_initiative_root_opens_real_n2_and_its_occurrence(self):
        initiative = self.activity()
        action = self.occurrence(initiative)
        root = self.client.get(reverse(
            "organizations:space-work", kwargs={"slug": self.space.slug},
        ))
        self.assertEqual(root.status_code, 200)
        chapters = {section["key"]: section for section in root.context["work_sections"]}
        item = next(
            row for row in chapters["activities"]["items"]
            if row["source"]["id"] == str(initiative.pk)
        )
        self.assertIn("/work/activity/", item["owner_url"])
        self.assertIn("from=activities", item["owner_url"])
        response = self.client.get(item["owner_url"])
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Les actions de cette initiative")
        self.assertContains(response, "Nettoyage du quartier")
        self.assertContains(response, "Action terrain")
        self.assertNotContains(response, "Aucune action datée")
        self.assertEqual(
            response.context["work_depth"]["identity"],
            f"activity:{initiative.pk}",
        )
        action_link = response.context["work_depth"]["related"][0]["url"]
        selected = self.client.get(action_link)
        self.assertEqual(selected.status_code, 200)
        self.assertContains(selected, "Action terrain")
        self.assertContains(selected, "Retour à l’initiative")
        self.assertEqual(
            selected.context["work_depth"]["back_url"],
            item["owner_url"],
        )
        self.assertEqual(
            selected.context["work_depth"]["parent_url"],
            item["owner_url"],
        )

    def test_generic_uses_common_shell_but_activity_language(self):
        self.space.archetype = SpaceArchetype.GENERIC
        self.space.save(update_fields=["archetype", "updated_at"])
        activity = self.activity("Atelier pratique")
        response = self.client.get(self.depth_url("activity", activity.pk))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Les réalisations de cette activité")
        self.assertContains(response, "Atelier pratique")
        self.assertNotContains(response, "Les actions de cette initiative")
        self.assertContains(response, "Gérer l’activité")
        self.assertContains(response, "Gérer les ressources")
        self.assertIn("/preparation/manage/activity/", str(response.content))

    def test_durable_initiative_has_honest_calm_state_and_no_fictional_event(self):
        initiative = self.activity("Programme de mentorat")
        group = Group.objects.create(
            name="Bénévoles du quartier", space=self.space, created_by=self.owner,
        )
        response = self.client.get(self.depth_url("activity", initiative.pk))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aucune action programmée.")
        self.assertNotContains(response, "Bénévoles du quartier")
        self.assertEqual(response.context["work_depth"]["related"], [])
        self.assertNotIn("funding", str(response.context["work_depth"]))
        self.assertTrue(group.pk)

    def test_funding_n3_only_for_existing_authorized_initiative(self):
        initiative = self.activity("Soutien au quartier")
        before = self.client.get(self.depth_url("activity", initiative.pk))
        self.assertEqual(before.status_code, 200)
        self.assertNotContains(before, "Gérer le financement")
        funding = FundingDetails.objects.create(activity=initiative)
        allowed = can_manage_funding(self.owner, funding)
        after = self.client.get(self.depth_url("activity", initiative.pk))
        self.assertEqual(after.status_code, 200)
        if allowed:
            self.assertContains(after, "Gérer le financement")
            self.assertContains(after, reverse("funding:manage", kwargs={"pk": funding.pk}))
        else:
            self.assertNotContains(after, "Gérer le financement")

    def test_occurrence_n2_shows_parent_and_only_phase_authorized_day_of(self):
        initiative = self.activity()
        later = self.occurrence(initiative, days=6)
        response = self.client.get(self.depth_url(
            "occurrence", later.pk, **{"from": "upcoming"},
        ))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Action terrain")
        self.assertContains(response, "Nettoyage du quartier")
        self.assertEqual(response.context["work_depth"]["actions"], [])
        self.assertIn("#work-upcoming", response.context["work_depth"]["back_url"])
        self.assertTrue(response.context["work_depth"]["parent_url"])

        arriving = Occurrence.objects.create(
            activity=initiative, label="Action immédiate",
            start_at=timezone.now() + timedelta(minutes=10),
            end_at=timezone.now() + timedelta(hours=2),
            status=OccurrenceStatus.SCHEDULED,
        )
        enabled = self.client.get(self.depth_url("occurrence", arriving.pk))
        self.assertEqual(enabled.status_code, 200)
        actions = enabled.context["work_depth"]["actions"]
        self.assertTrue(any(a["label"] == "Ouvrir Jour J" for a in actions))

    def test_occurrences_are_paginated_and_each_link_rechecks_owner(self):
        initiative = self.activity()
        for index in range(15):
            self.occurrence(
                initiative, label=f"Action {index:02}", days=index + 1,
            )
        first = self.client.get(self.depth_url("activity", initiative.pk))
        self.assertEqual(len(first.context["work_depth"]["related"]), 12)
        next_page = first.context["work_depth"]["next_page_url"]
        self.assertIsNotNone(next_page)
        self.assertIn("page=2", next_page)
        second = self.client.get(next_page)
        self.assertEqual(len(second.context["work_depth"]["related"]), 3)
        self.assertIsNone(second.context["work_depth"]["next_page_url"])
        self.assertIsNotNone(second.context["work_depth"]["previous_page_url"])

        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(next_page).status_code, 404)
        self.assertEqual(
            self.client.get(first.context["work_depth"]["related"][0]["url"]).status_code,
            404,
        )

    def test_activity_limited_mandate_denies_foreign_and_revoked_depths(self):
        allowed = self.activity("Initiative accessible")
        foreign = self.activity("Initiative protégée")
        actor = User.objects.create_user(username="mt3-scoped", password="x")
        mandate = grant_activity_role(
            profile=actor, activity=allowed,
            role_code=SystemRoleCode.ACTIVITY_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_login(actor)
        context = {"responsibility": f"mandate:{mandate.pk}"}
        available = self.client.get(
            self.depth_url("activity", allowed.pk, **context),
        )
        self.assertEqual(available.status_code, 200)
        self.assertContains(available, "Initiative accessible")
        self.assertNotContains(available, "Initiative protégée")
        self.assertEqual(
            self.client.get(self.depth_url("activity", foreign.pk, **context)).status_code,
            404,
        )
        self.assertEqual(self.client.get(
            self.depth_url("activity", allowed.pk, responsibility="mandate:bad")
        ).status_code, 404)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(
            self.client.get(self.depth_url("activity", allowed.pk, **context)).status_code,
            404,
        )

    def test_community_membership_does_not_grant_n2_authority(self):
        initiative = self.activity()
        group = Group.objects.create(
            name="Collectif", space=self.space, created_by=self.owner,
        )
        GroupMembership.objects.create(group=group, profile=self.outsider)
        self.client.force_login(self.outsider)
        self.assertEqual(
            self.client.get(self.depth_url("activity", initiative.pk)).status_code,
            404,
        )

    def test_cross_space_and_other_archetypes_do_not_gain_g1_depth(self):
        activity = self.activity()
        foreign = Organization.objects.create(
            name="Autre Space", slug="mt3-foreign", created_by=self.owner,
        )
        extra = Activity.objects.create(
            title="Autre", space=foreign, created_by=self.owner,
        )
        self.assertEqual(
            self.client.get(self.depth_url("activity", extra.pk)).status_code,
            404,
        )
        for archetype in (SpaceArchetype.EDUCATION, SpaceArchetype.MEDIA):
            self.space.archetype = archetype
            self.space.save(update_fields=["archetype", "updated_at"])
            self.assertEqual(
                self.client.get(self.depth_url("activity", activity.pk)).status_code,
                404,
            )

    def test_mixed_service_journey_uses_real_operator_owner_handoff(self):
        self.space.archetype = SpaceArchetype.GENERIC
        self.space.save(update_fields=["archetype", "updated_at"])
        activity = self.activity("Aide administrative")
        ServiceDetails.objects.create(
            activity=activity, service_kind=ServiceKind.ADMINISTRATIVE_SUPPORT,
        )
        beneficiary = User.objects.create_user(
            username="mt3-service-beneficiary", password="x",
        )
        case = Journey.objects.create(
            initiated_by=beneficiary, beneficiary=beneficiary,
            activity=activity, workflow=WorkflowKind.SERVICE,
            status=JourneyStatus.IN_PROGRESS,
        )
        operator = User.objects.create_user(username="mt3-operator", password="x")
        grant_activity_role(
            profile=operator, activity=activity,
            role_code=SystemRoleCode.ACTIVITY_SERVICE_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_login(operator)
        before = self.client.get(self.depth_url("journey", case.pk))
        self.assertEqual(before.status_code, 200)
        self.assertNotContains(before, "Ouvrir le dossier de prestation")
        ServiceJourneyContext.objects.create(journey=case)
        after = self.client.get(self.depth_url("journey", case.pk))
        self.assertEqual(after.status_code, 200)
        self.assertContains(after, "Ouvrir le dossier de prestation")
        self.assertContains(after, reverse("services:operator-case", kwargs={"pk": case.pk}))

    def test_journey_n2_is_contextual_without_private_beneficiary(self):
        activity = self.activity("Action citoyenne")
        beneficiary = User.objects.create_user(
            username="mt3-beneficiary", email="confidential-mt3@example.test",
            password="x",
        )
        journey = Journey.objects.create(
            initiated_by=beneficiary, beneficiary=beneficiary,
            activity=activity, workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.PENDING_APPROVAL,
        )
        result = self.client.get(self.depth_url("journey", journey.pk))
        self.assertEqual(result.status_code, 200)
        self.assertContains(result, "Cette démarche")
        self.assertContains(result, "Action citoyenne")
        self.assertNotContains(result, beneficiary.email)
        self.assertTrue(result.context["work_depth"]["parent_url"])

    def test_work_preview_preserves_each_journey_workflow(self):
        activity = self.activity("Continuité commune")
        beneficiary = User.objects.create_user(
            username="mt3-work-beneficiary", email="private-work@example.test",
            password="x",
        )
        expected = {
            WorkflowKind.PURCHASE: ("Achat", "Achat : démarche confirmée"),
            WorkflowKind.ORDER_APPROVAL: (
                "Commande avec approbation", "Commande avec approbation : démarche confirmée",
            ),
            WorkflowKind.RESERVATION: ("Réservation", "Réservation : démarche confirmée"),
            WorkflowKind.REGISTRATION: ("Inscription", "Inscription : confirmée"),
            WorkflowKind.INVITATION: ("Invitation", "Invitation : démarche confirmée"),
            WorkflowKind.SERVICE: ("Dossier de prestation", "Démarche de prestation : confirmée"),
            WorkflowKind.FULFILLMENT: ("Accomplissement", "Accomplissement : démarche confirmée"),
        }
        from organizations.api.space_work_g2 import journey_work_preview

        confirmed = timezone.now()
        for workflow, (label, status) in expected.items():
            with self.subTest(workflow=workflow):
                candidate = Journey(workflow=workflow, status=JourneyStatus.CONFIRMED)
                candidate.confirmed_at = confirmed
                preview = journey_work_preview(candidate)
                self.assertEqual(preview["work_label"], label)
                self.assertEqual(preview["owner_state_label"], status)
                self.assertEqual(preview["journey_milestone"]["at"], confirmed)
                self.assertIsNone(journey_work_preview(Journey(
                    workflow=workflow, status=JourneyStatus.CONFIRMED,
                ))["journey_milestone"])
                self.assertNotIn("beneficiary", preview)
        reservation = Journey.objects.create(
            initiated_by=beneficiary, beneficiary=beneficiary, activity=activity,
            workflow=WorkflowKind.RESERVATION, status=JourneyStatus.CONFIRMED,
        )
        work_url = reverse(
            "organizations_api:workspace-work", kwargs={"slug": self.space.slug},
        )
        # Standalone G1 Reservation now has its own bounded owner selector;
        # the same Journey preview is reused without inferring any Request.
        response = self.client.get(work_url, {
            "kind": "journey", "id": str(reservation.pk),
        })
        self.assertEqual(response.status_code, 200)
        selected = response.json()["selection"]
        self.assertEqual(selected["context"]["owner_state_label"],
                         "Réservation : démarche confirmée")
        self.assertNotIn("open_request", selected["capabilities"])
        self.assertIsNone(selected["context"]["journey_milestone"])
        depth = self.client.get(self.depth_url("journey", reservation.pk))
        self.assertContains(depth, "Réservation : démarche confirmée")
        self.assertNotContains(depth, "Examiner la demande")
        self.assertNotContains(depth, beneficiary.email)

        journey = Journey.objects.create(
            initiated_by=beneficiary, beneficiary=beneficiary, activity=activity,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
        )
        response = self.client.get(work_url, {"kind": "journey", "id": str(journey.pk)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["selection"]["context"]["owner_state_label"],
                         "Inscription : confirmée")
        depth = self.client.get(self.depth_url("journey", journey.pk))
        self.assertContains(depth, "Inscription : confirmée")
        self.assertEqual(depth.context["work_depth"]["context"]["work_label"],
                         "Inscription")
        self.assertNotContains(depth, beneficiary.email)
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(work_url, {
            "kind": "journey", "id": str(journey.pk),
        }).status_code, 404)

    def test_generic_reservation_real_request_handoff_and_approval_without_fake_access(self):
        from access.models import Access
        from capacity.models import CapacityReservation
        from commerce.models import CommerceOrder
        from journeys.services import create_journey, create_request, submit_journey
        from payments.models import PaymentObligation
        from urllib.parse import parse_qs, urlsplit

        activity = self.activity("Réservation autonome")
        applicant = User.objects.create_user(username="mt3-reservation-applicant")
        journey = create_journey(
            initiated_by=applicant, beneficiary=applicant, activity=activity,
            workflow=WorkflowKind.RESERVATION,
        )
        submit_journey(journey=journey, actor=applicant)
        path = reverse("organizations_api:workspace-work", kwargs={"slug": self.space.slug})
        params = {"kind": "journey", "id": str(journey.pk)}
        submitted = self.client.get(path, params).json()["selection"]
        self.assertEqual(submitted["state"], JourneyStatus.SUBMITTED)
        self.assertNotIn("open_request", submitted["capabilities"])
        before = self.client.get(path).json()["sections"]
        self.assertIn(str(journey.pk), [row["source"]["id"] for row in before["preparation"]["items"]])
        self.assertNotIn(str(journey.pk), [row["source"]["id"] for row in before["requests"]["items"]])
        request = create_request(
            journey=journey, requester=applicant, purpose=RequestPurpose.RESERVATION,
        )
        root = self.client.get(reverse("organizations:space-work", kwargs={"slug": self.space.slug}))
        item = next(row for section in root.context["work_sections"]
                    for row in section["items"]
                    if row["source"] == {"kind": "journey", "id": str(journey.pk)})
        self.assertEqual(parse_qs(urlsplit(item["owner_url"]).query)["from"], ["requests"])
        depth = self.client.get(item["owner_url"])
        self.assertContains(depth, "Réservation")
        self.assertIn("#work-requests", depth.context["work_depth"]["back_url"])
        web_request = next(row for row in depth.context["work_depth"]["actions"]
                           if row["label"] == "Examiner la demande")
        self.assertEqual(parse_qs(urlsplit(web_request["url"]).query)["request"], [str(request.pk)])
        owner = self.client.get(path, params).json()["selection"]
        handoff = next(row for row in owner["owner_handoffs"]
                       if row["intent"] == "open_request")
        self.assertEqual(handoff["owner"], {"kind": "journey_request", "id": str(request.pk)})
        detail = self.client.get(handoff["url"])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["request"]["purpose"], RequestPurpose.RESERVATION)
        self.assertTrue(detail.json()["capabilities"]["decide"])
        before = (Access.objects.count(), CapacityReservation.objects.count(),
                  CommerceOrder.objects.count(), PaymentObligation.objects.count())
        decision = self.client.post(handoff["url"], {"decision": "approve"},
                                    content_type="application/json")
        self.assertEqual(decision.status_code, 200)
        self.assertTrue(decision.json()["confirmed_by_owner"])
        journey.refresh_from_db()
        self.assertEqual(journey.status, JourneyStatus.APPROVED)
        self.assertIsNone(journey.confirmed_at)
        approved = self.client.get(path, params).json()["selection"]
        self.assertNotIn("open_request", approved["capabilities"])
        self.assertEqual(before, (Access.objects.count(), CapacityReservation.objects.count(),
                                 CommerceOrder.objects.count(), PaymentObligation.objects.count()))
        self.assertEqual(self.client.post(handoff["url"], {"decision": "approve"},
                                         content_type="application/json").status_code, 409)

        # A real but expired owner is not an available action. Its Journey
        # remains pending until the owner actually records expiration.
        old = timezone.now() - timedelta(days=2)
        expired_journey = Journey.objects.create(
            initiated_by=applicant, beneficiary=applicant, activity=activity,
            workflow=WorkflowKind.RESERVATION, status=JourneyStatus.PENDING_APPROVAL,
            submitted_at=old,
        )
        JourneyRequest.objects.create(
            journey=expired_journey, requester=applicant,
            purpose=RequestPurpose.RESERVATION, submitted_at=old + timedelta(minutes=1),
            expires_at=old + timedelta(days=1),
        )
        selected = self.client.get(path, {
            "kind": "journey", "id": str(expired_journey.pk),
        }).json()["selection"]
        self.assertEqual(selected["state"], JourneyStatus.PENDING_APPROVAL)
        self.assertNotIn("open_request", selected["capabilities"])
        sections = self.client.get(path).json()["sections"]
        self.assertNotIn(str(expired_journey.pk), [
            row["source"]["id"] for row in sections["requests"]["items"]
        ])

    def test_generic_reservation_does_not_cross_vertical_payment_or_mandate_boundary(self):
        from decimal import Decimal
        from commerce.models import CommerceOrder
        from payments.models import (
            PaymentObligation, PaymentObligationProcessingMode, PaymentObligationReason,
        )
        from events.models import Event, EventStatus, EventVisibility
        from journeys.services import create_journey, submit_journey

        applicant = User.objects.create_user(username="mt3-reservation-other")
        ordinary = self.activity("Réservation visible")
        unrelated = self.activity("Autre activité")
        service = self.activity("Activité de prestation")
        ServiceDetails.objects.create(activity=service, service_kind=ServiceKind.OTHER)
        now = timezone.now()
        event = Event.objects.create(
            organizer=self.owner, organization=self.space, title="Réservation événement",
            status=EventStatus.PUBLISHED, visibility=EventVisibility.PUBLIC,
            start_at=now + timedelta(days=4), end_at=now + timedelta(days=4, hours=1),
        )
        foreign_space = Organization.objects.create(
            name="Autre espace réservation", created_by=self.owner,
        )
        grant_space_role(profile=self.owner, space=foreign_space,
                         role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        foreign_activity = Activity.objects.create(
            title="Réservation autre espace", created_by=self.owner, space=foreign_space,
        )

        def reservation(activity, submit=True):
            value = create_journey(
                initiated_by=applicant, beneficiary=applicant, activity=activity,
                workflow=WorkflowKind.RESERVATION,
            )
            if submit:
                submit_journey(journey=value, actor=applicant)
            return value

        allowed = reservation(ordinary)
        other = reservation(unrelated)
        vertical = reservation(service)
        event_reservation = reservation(event.activity)
        foreign = reservation(foreign_activity)
        draft = reservation(ordinary, submit=False)
        ordered = reservation(ordinary)
        CommerceOrder.objects.create(
            journey=ordered, buyer=applicant, payee_space=self.space,
        )
        paid = reservation(ordinary)
        PaymentObligation.objects.create(
            journey=paid, reason=PaymentObligationReason.OTHER, label="Obligation liée",
            amount=Decimal("1.00"), currency="USD",
            processing_mode=PaymentObligationProcessingMode.EXTERNAL,
            external_payee_name="Destinataire de recette", created_by=self.owner,
        )
        path = reverse("organizations_api:workspace-work", kwargs={"slug": self.space.slug})
        def select(journey, **query):
            return self.client.get(path, {"kind": "journey", "id": str(journey.pk), **query})

        self.assertEqual(select(allowed).status_code, 200)
        for excluded in (vertical, event_reservation, foreign, draft, ordered, paid):
            with self.subTest(excluded=excluded.pk):
                self.assertEqual(select(excluded).status_code, 404)
                self.assertEqual(self.client.get(self.depth_url("journey", excluded.pk)).status_code, 404)

        self.client.force_login(applicant)
        self.assertEqual(select(allowed).status_code, 404)

        mandate = grant_activity_role(
            profile=self.outsider, activity=ordinary,
            role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER, granted_by=self.owner,
        )
        self.client.force_login(self.outsider)
        lens = f"mandate:{mandate.pk}"
        self.assertEqual(select(allowed, responsibility=lens).status_code, 200)
        self.assertEqual(select(other, responsibility=lens).status_code, 404)
        self.assertEqual(select(other).status_code, 404)
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(select(allowed, responsibility=lens).status_code, 404)
        self.assertEqual(select(allowed).status_code, 404)

    def test_native_g1_activity_selection_returns_bounded_owner_relations(self):
        activity = self.activity("Activité à plusieurs dates")
        occurrences = [
            self.occurrence(activity, label=f"Date {i:02}", days=i + 1)
            for i in range(16)
        ]
        url = "/api/v1/organizations/workspaces/mt3-actions/work/"
        first = self.client.get(url, {
            "kind": "activity", "id": str(activity.pk),
        })
        self.assertEqual(first.status_code, 200)
        selected = first.json()["selection"]
        related = selected["related_occurrences"]
        self.assertEqual(related["limit"], 12)
        self.assertEqual(related["offset"], 0)
        self.assertEqual(len(related["items"]), 12)
        self.assertTrue(related["has_more"])
        self.assertEqual(
            [row["source"]["id"] for row in related["items"]],
            [str(o.pk) for o in occurrences[:12]],
        )
        self.assertTrue(all(row["openable"] for row in related["items"]))
        second = self.client.get(url, {
            "kind": "activity", "id": str(activity.pk),
            "related_offset": "12",
        })
        self.assertEqual(second.status_code, 200)
        page = second.json()["selection"]["related_occurrences"]
        self.assertEqual(len(page["items"]), 4)
        self.assertFalse(page["has_more"])
        self.assertEqual(page["offset"], 12)
        self.assertNotIn("related_occurrences", self.client.get(url).json())

    def test_native_g1_owner_related_page_cannot_cross_actor_or_scope(self):
        allowed = self.activity("Action autorisée")
        foreign = self.activity("Action privée")
        self.occurrence(allowed, label="Réalisation autorisée")
        self.occurrence(foreign, label="Réalisation interdite")
        actor = User.objects.create_user(username="mt3-native-mandate", password="x")
        mandate = grant_activity_role(
            profile=actor, activity=allowed,
            role_code=SystemRoleCode.ACTIVITY_MANAGER,
            granted_by=self.owner,
        )
        url = "/api/v1/organizations/workspaces/mt3-actions/work/"
        self.client.force_login(actor)
        params = {"kind": "activity", "id": str(allowed.pk),
                  "responsibility": f"mandate:{mandate.pk}"}
        yes = self.client.get(url, params)
        self.assertEqual(yes.status_code, 200)
        self.assertIn("Réalisation autorisée", str(yes.json()))
        self.assertNotIn("Réalisation interdite", str(yes.json()))
        no = self.client.get(url, {**params, "id": str(foreign.pk)})
        self.assertEqual(no.status_code, 404)
        self.assertNotIn("Action privée", no.content.decode("utf-8"))
        for invalid in ("-1", "not-a-number", "10001"):
            self.assertEqual(
                self.client.get(url, {**params, "related_offset": invalid}).status_code,
                400,
            )
        self.assertEqual(
            self.client.get(url, {"related_offset": "12"}).status_code,
            400,
        )
        revoke_mandate(mandate=mandate, actor=self.owner)
        self.assertEqual(self.client.get(url, params).status_code, 404)

    def test_elapsed_scheduled_occurrence_is_relation_not_dead_n2_link(self):
        activity = self.activity("Action ancienne")
        elapsed = Occurrence.objects.create(
            activity=activity, label="Séance non clôturée",
            start_at=timezone.now() - timedelta(days=3),
            end_at=timezone.now() - timedelta(days=2),
            status=OccurrenceStatus.SCHEDULED,
        )
        response = self.client.get(self.depth_url("activity", activity.pk))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Séance non clôturée")
        self.assertContains(response, "Date passée · état à actualiser")
        self.assertFalse(response.context["work_depth"]["related"][0]["openable"])
        owner = self.client.get("/api/v1/organizations/workspaces/mt3-actions/work/", {
            "kind": "activity", "id": str(activity.pk),
        })
        item = owner.json()["selection"]["related_occurrences"]["items"][0]
        self.assertEqual(item["source"]["id"], str(elapsed.pk))
        self.assertFalse(item["openable"])

    def test_real_registration_request_has_exact_web_owner_handoff(self):
        activity = self.activity("Atelier citoyen")
        beneficiary = User.objects.create_user(
            username="mt3-requester", email="mt3-private@example.test", password="x",
        )
        journey = Journey.objects.create(
            initiated_by=beneficiary, beneficiary=beneficiary,
            activity=activity, workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.PENDING_APPROVAL,
        )
        before = self.client.get(self.depth_url("journey", journey.pk))
        self.assertEqual(before.status_code, 200)
        self.assertNotContains(before, "Examiner la demande")
        request = JourneyRequest.objects.create(
            journey=journey, requester=beneficiary,
            purpose=RequestPurpose.REGISTRATION,
        )
        after = self.client.get(self.depth_url("journey", journey.pk))
        self.assertEqual(after.status_code, 200)
        self.assertContains(after, "Examiner la demande")
        action = next(
            a for a in after.context["work_depth"]["actions"]
            if a["label"] == "Examiner la demande"
        )
        self.assertIn(f"request={request.pk}", action["url"])
        queue = self.client.get(action["url"])
        self.assertEqual(queue.status_code, 200)
        self.assertEqual([row.pk for row in queue.context["page_obj"]], [request.pk])
        self.client.force_login(self.outsider)
        self.assertNotEqual(self.client.get(action["url"]).status_code, 200)

    def test_g1_creation_reuses_activity_owner_and_returns_to_space(self):
        root_url = reverse(
            "organizations:space-work", kwargs={"slug": self.space.slug},
        )
        root = self.client.get(root_url)
        self.assertEqual(root.status_code, 200)
        self.assertContains(root, "Nouvelle initiative")
        create_link = root.context["work_create_url"]
        self.assertIn("space=mt3-actions", create_link)
        form = self.client.get(create_link)
        self.assertEqual(form.status_code, 200)
        self.assertContains(form, "Nouvelle initiative")
        self.assertEqual(form.context["form"].initial["organization"], self.space.pk)
        created = self.client.post(create_link, {
            "organization": str(self.space.pk),
            "title": "Nouvelle initiative réelle",
            "short_description": "Action collective",
            "description": "Une initiative réelle.",
            "visibility": "private",
        })
        self.assertEqual(created.status_code, 302)
        self.assertEqual(created.url, root_url)
        activity = Activity.objects.get(title="Nouvelle initiative réelle")
        self.assertEqual(activity.space_id, self.space.pk)
        self.assertIsNone(activity.owner_profile_id)
        self.assertEqual(activity.status, "draft")

    def test_g1_context_does_not_transfer_create_authority(self):
        activity = self.activity("Initiative portée")
        actor = User.objects.create_user(username="mt3-no-space-create", password="x")
        mandate = grant_activity_role(
            profile=actor, activity=activity,
            role_code=SystemRoleCode.ACTIVITY_MANAGER,
            granted_by=self.owner,
        )
        self.client.force_login(actor)
        response = self.client.get(
            reverse("organizations:space-work", kwargs={"slug": self.space.slug}),
            {"responsibility": f"mandate:{mandate.pk}"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["work_create_url"])
        self.assertNotContains(response, "Nouvelle initiative")
        owner_form = self.client.get(
            reverse("activities:create") + "?space=mt3-actions",
        )
        self.assertEqual(owner_form.status_code, 200)
        self.assertNotContains(owner_form, "Métier · Actions du quartier")
        forged = self.client.post(reverse("activities:create"), {
            "organization": str(self.space.pk),
            "title": "Initiative sans autorité",
            "visibility": "private",
        })
        self.assertEqual(forged.status_code, 403)
        self.assertFalse(
            Activity.objects.filter(title="Initiative sans autorité").exists(),
        )
