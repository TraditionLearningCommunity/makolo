"""Web and API share owner-scoped Now searches; targeted coverage stays partial."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization


class NowWebTargetedSearchTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="web-now-owner")
        self.other = get_user_model().objects.create_user(username="web-now-other")
        self.client.force_login(self.owner)
        self.instant = timezone.now()

    def journey(self, owner, title):
        activity = Activity.objects.create(owner_profile=owner, created_by=owner, title=title)
        return Journey.objects.create(
            activity=activity, beneficiary=owner, initiated_by=owner,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.PENDING_APPROVAL,
            expires_at=self.instant - timedelta(minutes=1),
        )

    def test_profile_owner_query_find_beyond_field_then_continue_and_reject_changed_query(self):
        self.journey(self.owner, "Concert ancien unique")
        for i in range(105):
            self.journey(self.owner, f"Démarche {i}")
        self.journey(self.other, "Concert ancien privé")
        url = reverse("core:participant-home")
        page = self.client.get(url)
        self.assertNotContains(page, "Concert ancien unique")
        found = self.client.get(url, {"q": "Concert ancien"})
        self.assertContains(found, "Concert ancien unique")
        self.assertNotContains(found, "Concert ancien privé")
        self.assertEqual(found.context["home"].search_query, "Concert ancien")
        self.assertEqual(found.context["home"].coverage_state, "partial")
        self.assertNotContains(found, "Vous avez tout vu.")
        self.assertEqual(found.headers["Cache-Control"], "private, no-store")
        self.assertContains(found, 'name="q" value="Concert ancien"')
        self.assertContains(found, 'name="category" value="live"')
        fragment = self.client.get(url, {"q": "Concert ancien", "category": ""},
                                   HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTemplateUsed(fragment, "core/_now_page_fragment.html")
        self.assertContains(fragment, 'data-search-query="Concert ancien"')
        self.assertContains(fragment, 'data-targeted="1"')
        self.assertContains(fragment, 'data-available="1"')
        self.assertNotContains(fragment, "<html")


        for i in range(15):
            self.journey(self.owner, f"Concert suite {i}")
        found = self.client.get(url, {"q": "Concert suite"})
        home = found.context["home"]
        self.assertEqual(home.continuation_state, "more")
        params = {"q": "Concert suite", "continuation": home.continuation_token}
        next_page = self.client.get(url, params, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(next_page.status_code, 200)
        self.assertTemplateUsed(next_page, "core/_now_page_fragment.html")
        self.assertEqual(next_page.context["home"].coverage_state, "partial")
        self.assertFalse({row.identity for row in home.page_items} &
                         {row.identity for row in next_page.context["home"].page_items})
        self.assertEqual(self.client.get(url, {**params, "q": "Autre"}).status_code, 400)
        self.assertEqual(self.client.get(url, {"continuation": home.continuation_token}).status_code, 400)
        self.assertEqual(self.client.get(url, {**params, "category": "live"}).status_code, 400)

    def test_targeted_empty_keeps_controls_and_does_not_claim_calm(self):
        page = self.client.get(reverse("core:participant-home"), {"q": "Sans résultat"})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="q" value="Sans résultat"')
        self.assertContains(page, "Aucun résultat dans les sources consultées")
        self.assertNotContains(page, "Tout est en ordre")
        self.assertNotContains(page, "Vous avez tout vu.")
        self.assertEqual(self.client.get(reverse("core:participant-home"), {"category": "unknown"}).status_code, 400)

    def test_space_live_requires_owner_opt_in_and_keeps_scope(self):
        space = Organization.objects.create(name="Équipe", slug="web-now-team", created_by=self.owner)
        grant_space_role(profile=self.owner, space=space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.owner)
        for enabled in (False, True):
            label = "Concert Live" if enabled else "Concert Jour J"
            activity = Activity.objects.create(space=space, created_by=self.owner, title=label)
            Occurrence.objects.create(
                activity=activity, status=OccurrenceStatus.SCHEDULED, live_enabled=enabled,
                start_at=self.instant-timedelta(minutes=15), end_at=self.instant+timedelta(minutes=15),
            )
        url = reverse("organizations:console-entry", kwargs={"slug": space.slug})
        with patch("operations.occurrence_live.resolve_occurrence_live", return_value={
            "perspective": "space", "next_action": {"type": "check_access", "label": "Examiner les accès"}
        }):
            live = self.client.get(url, {"q": "Concert", "category": "live", "responsibility": "all"})
        self.assertEqual(live.status_code, 200)
        self.assertEqual(live.context["home"].category, "live")
        self.assertEqual(live.context["home"].coverage_state, "partial")
        self.assertContains(live, "Concert Live")
        self.assertNotContains(live, "Concert Jour J")
        self.assertContains(live, 'name="responsibility" value="all"')
        self.assertContains(live, 'name="category" value="live" checked')

        self.assertNotContains(live, "Tout est en ordre")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url, {"q": "Concert", "category": "live"}).status_code, 404)
