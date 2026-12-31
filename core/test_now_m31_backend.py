from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch

from activities.models import Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from journeys.models import Journey, JourneyStatus, WorkflowKind
from journeys.collaboration_models import JourneyStep, JourneyStepStatus
from core.api.personal_projections import build_personal_now_projection
from core.home_views import _web_now_item
from organizations.api.space_now_selection import select_space_now
from organizations.models import Organization, SpaceArchetype

User = get_user_model()


class NowM31ProfileTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_user(username="now-m31-profile")
        self.other = User.objects.create_user(username="now-m31-other")
        self.activity = Activity.objects.create(
            owner_profile=self.actor, created_by=self.actor, title="Démarche Now synthétique",
        )
        self.client.force_login(self.actor)

    def api(self):
        response = self.client.get(reverse("personal-projections:now"))
        self.assertEqual(response.status_code, 200)
        return response.json()["data"]

    def journey(self, **kwargs):
        return Journey.objects.create(
            activity=self.activity, beneficiary=self.actor, initiated_by=self.actor,
            workflow=WorkflowKind.REGISTRATION, **kwargs,
        )

    def test_draft_occurrence_does_not_grant_day_of_but_real_due_step_remains(self):
        instant = timezone.now()
        occurrence = Occurrence.objects.create(
            activity=self.activity, status=OccurrenceStatus.DRAFT,
            start_at=instant - timedelta(days=60),
            end_at=instant - timedelta(days=60) + timedelta(hours=1),
        )
        journey = self.journey(status=JourneyStatus.CONFIRMED, occurrence=occurrence)
        step = JourneyStep.objects.create(
            journey=journey, title="Une étape réelle reste ouverte",
            created_by=self.actor, is_required=True, due_at=instant - timedelta(days=50),
        )
        row = next(i for i in self.api()["items"] if i["source"]["id"] == str(journey.pk))
        self.assertEqual(row["why_now"]["reason"], "participant_step_required")
        self.assertEqual(row["timing"]["deadline_state"], "overdue")
        self.assertEqual(row["occurrence"]["id"], str(occurrence.pk))
        self.assertNotIn("day_of", row["links"])
        self.assertNotIn("open_day_of", row["capabilities"])
        occurrence.status = OccurrenceStatus.SCHEDULED
        occurrence.save(update_fields=["status"])
        row = next(i for i in self.api()["items"] if i["source"]["id"] == str(journey.pk))
        self.assertIn("day_of", row["links"])
        self.assertIn("open_day_of", row["capabilities"])
        JourneyStep.objects.filter(pk=step.pk).update(status=JourneyStepStatus.COMPLETED)
        self.assertFalse(any(i["source"]["id"] == str(journey.pk) for i in self.api()["items"]))

    def test_four_distinct_current_waiting_journeys_are_not_hidden_by_visual_quota(self):
        now = timezone.now()
        ids = {str(self.journey(status=JourneyStatus.PENDING_APPROVAL,
                                expires_at=now + timedelta(minutes=5)).pk) for _ in range(4)}
        # Use an explicit overdue owner horizon, robust to midnight.
        Journey.objects.filter(pk__in=ids).update(expires_at=now - timedelta(minutes=1))
        data = self.api()
        waiting = {i["source"]["id"] for i in data["items"] if i["dimension"] == "waiting"}
        self.assertEqual(waiting & ids, ids)

    def test_bounded_journey_window_cannot_establish_calm(self):
        from core.home_presentation import HOME_JOURNEY_CANDIDATE_LIMIT
        instant = timezone.now()
        older = self.journey(status=JourneyStatus.CONFIRMED)
        JourneyStep.objects.create(
            journey=older, title="Étape ancienne toujours exigée",
            created_by=self.actor, is_required=True, due_at=instant - timedelta(days=50),
        )
        Journey.objects.filter(pk=older.pk).update(updated_at=instant - timedelta(days=60))
        for _ in range(HOME_JOURNEY_CANDIDATE_LIMIT):
            self.journey(status=JourneyStatus.CONFIRMED)
        data = self.api()
        self.assertEqual(data["items"], [])
        self.assertEqual(data["selection"], {
            "state": "partial", "reason": "owner_coverage_incomplete",
        })
        self.assertEqual(data["actor_attention_state"], "unknown")
        self.assertEqual(data["coverage_state"], "partial")
        self.assertEqual(data["terminal"]["state"], "ok")
        self.assertEqual(data["continuation"]["state"], "more")
        response = self.client.get(reverse("personal-projections:now"), {
            "continuation": data["continuation"]["token"],
        })
        self.assertEqual(response.status_code, 200)
        continuation = response.json()["data"]
        self.assertEqual(continuation["coverage_state"], "complete")
        self.assertEqual(continuation["continuation"]["state"], "end")
        self.assertIn(str(older.pk), {row["source"]["id"] for row in continuation["items"]})
        # Remove one quiet candidate. At the exact bound the old action is visible
        # and the projection can establish complete coverage of this source.
        Journey.objects.filter(beneficiary=self.actor).exclude(pk=older.pk).first().delete()
        data = self.api()
        self.assertEqual(data["actor_attention_state"], "active")
        self.assertEqual(data["coverage_state"], "complete")
        self.assertIn(str(older.pk), {row["source"]["id"] for row in data["items"]})

    def test_bounded_active_window_reaches_all_owner_candidates(self):
        from core.api.personal_projections import NOW_LIMIT
        instant = timezone.now()
        ids = {str(self.journey(status=JourneyStatus.PENDING_APPROVAL,
                               expires_at=instant + timedelta(minutes=5)).pk)
               for _ in range(61)}
        Journey.objects.filter(pk__in=ids).update(expires_at=instant - timedelta(minutes=1))
        first = self.api()
        self.assertEqual(first["actor_attention_state"], "active")
        self.assertEqual(first["selection"]["state"], "partial")
        self.assertEqual(len(first["items"]), NOW_LIMIT)
        self.assertEqual(first["continuation"]["state"], "more")
        # A previously delivered situation resolves before the next read.
        # Identity-based draining must not skip the remaining admitted items.
        resolved = first["items"][0]["source"]["id"]
        Journey.objects.filter(pk=resolved).update(status=JourneyStatus.CANCELLED)
        admitted = [row["source"]["id"] for row in first["items"]]
        current = first
        for _ in range(12):
            if current["continuation"]["state"] == "end":
                break
            response = self.client.get(reverse("personal-projections:now"), {
                "continuation": current["continuation"]["token"],
            })
            self.assertEqual(response.status_code, 200)
            current = response.json()["data"]
            self.assertLessEqual(len(current["items"]), NOW_LIMIT)
            self.assertNotIn(resolved, {row["source"]["id"] for row in current["items"]})
            admitted.extend(row["source"]["id"] for row in current["items"])
        self.assertEqual(current["continuation"], {"state": "end", "token": None})
        self.assertEqual(current["coverage_state"], "complete")
        self.assertEqual(set(admitted), ids)
        self.assertEqual(len(admitted), len(ids))
        self.assertNotIn(resolved, {row["source"]["id"] for row in self.api()["items"]})

    def test_obtention_receipt_distinct_from_confirmed_journey(self):
        from obtention.models import ObtentionModeCode
        from obtention.services import (
            activate_obtention_journey, create_obtention, create_obtention_journey,
            record_beneficiary_receipt,
        )
        obtention = create_obtention(
            actor=self.other, title="Louer un véhicule synthétique",
            targets=[{"title": "Véhicule", "quantity": "1"}],
            modes=[ObtentionModeCode.RECEIVE], result_label="Véhicule reçu",
            status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
        )
        journey = activate_obtention_journey(journey=create_obtention_journey(
            obtention=obtention, actor=self.actor, mode=ObtentionModeCode.RECEIVE,
        ), actor=self.actor)
        self.assertEqual(journey.status, JourneyStatus.CONFIRMED)
        row = next(i for i in self.api()["items"] if i["source"]["id"] == str(journey.pk)
                   and i["why_now"]["reason"] == "obtention_beneficiary_confirmation_required")
        self.assertIn("réception", row["response"]["label"].lower())
        self.assertIn("réception", row["why_now"]["meaning"].lower())
        self.assertFalse(row["business_actions"])  # owner depth, not fictitious direct confirm
        record_beneficiary_receipt(
            journey=journey, target=journey.obtention_context.configuration.targets.first(),
            actor=self.actor, received_quantity="1",
        )
        self.assertFalse(any(i["source"]["id"] == str(journey.pk) for i in self.api()["items"]))


class NowM31SpaceTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="now-m31-space-owner")
        self.space = Organization.objects.create(name="Now Space", slug="now-m31-space", created_by=self.owner)
        grant_space_role(profile=self.owner, space=self.space, role=SystemRoleCode.SPACE_OWNER)
        self.activity = Activity.objects.create(
            space=self.space, created_by=self.owner, title="Situation collective",
        )
        self.client.force_login(self.owner)

    def test_owner_phase_at_projection_observation_instant_not_wall_clock(self):
        instant = timezone.now() + timedelta(days=3)
        occurrence = Occurrence.objects.create(
            activity=self.activity, status=OccurrenceStatus.SCHEDULED,
            start_at=instant - timedelta(minutes=15), end_at=instant + timedelta(minutes=15),
        )
        with patch("operations.occurrence_live.resolve_occurrence_live", return_value={
            "perspective": "operator", "next_action": {"type": "check_access", "label": "Examiner les accès"}
        }):
            data = select_space_now(profile=self.owner, space=self.space, observed_at=instant)
            self.assertIn(str(occurrence.pk), {row["source"]["id"] for row in data["items"]})
            data = select_space_now(profile=self.owner, space=self.space, observed_at=instant + timedelta(hours=1))
            self.assertNotIn(str(occurrence.pk), {row["source"]["id"] for row in data["items"]})

    def test_web_exposes_normalized_safe_space_items_across_all_archetypes(self):
        instant = timezone.now()
        occurrence = Occurrence.objects.create(
            activity=self.activity, status=OccurrenceStatus.SCHEDULED,
            start_at=instant - timedelta(minutes=15), end_at=instant + timedelta(minutes=15),
        )
        outsider = User.objects.create_user(username="now-m31-space-outsider")
        with patch("operations.occurrence_live.resolve_occurrence_live", return_value={
            "perspective": "space", "next_action": {"type": "check_access", "label": "Examiner les accès"}
        }):
            for archetype in SpaceArchetype.values:
                with self.subTest(archetype=archetype):
                    self.space.archetype = archetype
                    self.space.save(update_fields=["archetype"])
                    response = self.client.get(reverse("organizations:console-entry", kwargs={"slug": self.space.slug}))
                    self.assertEqual(response.status_code, 200)
                    items = response.context["now_items"]
                    item = next(i for i in items if str(occurrence.pk) in i.identity)
                    self.assertEqual(item.response_type, "act")
                    self.assertEqual(item.direct_actions, ())
                    self.assertEqual(item.inline_media, ())
                    self.assertEqual(item.url, reverse("organizations:space-occurrence-day-of",
                        kwargs={"slug": self.space.slug, "occurrence_id": occurrence.pk}))
                    self.assertEqual(item.domain_actions[0]["url"], item.url)
                    self.assertEqual(response.context["projection_state"], "partial")
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(reverse("organizations:console-entry", kwargs={"slug": self.space.slug})).status_code, 404)


class NowM31CommonPresentationTests(SimpleTestCase):
    def test_no_profile_media_or_direct_mutation_in_space_and_no_unproven_relation(self):
        media_id, owner_id = uuid4(), uuid4()
        owner_action = reverse("ticket-waitlist-accept", kwargs={"pk": owner_id})
        item = {
            "id": "synthetic", "source": {"kind": "waitlist", "id": str(owner_id)},
            "links": {"web": "/space/example/"}, "response": {"type": "act", "label": "Examiner"},
            "business_actions": [
                {"capability": "accept", "label": "Accepter", "href": owner_action,
                 "interaction_depth": "direct_now", "confirmation_required": True},
                {"capability": "open_owner", "label": "Examiner", "href": "/space/example/",
                 "interaction_depth": "domain_depth", "confirmation_required": False},
            ],
            "media_bindings": [{"resource_ref": f"journey_artifact:{media_id}", "kind": "image",
                "url": f"/api/v1/me/now/media/journey-artifacts/{media_id}/", "authorized": True}],
            "relation_members": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
            "relations": [{"kind": "dependency", "member_ids": ["a", "unknown"], "summary": "Relation non prouvée"}],
        }
        view = _web_now_item(item, context="space")
        self.assertEqual(view.direct_actions, ())
        self.assertEqual(view.inline_media, ())
        self.assertEqual(view.relation_members, ())
        self.assertEqual(view.relation_summaries, ())
        self.assertEqual(view.domain_actions, ({"url": "/space/example/", "label": "Examiner"},))
