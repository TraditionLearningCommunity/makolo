"""Prepare a new Recognition draft without changing the effective policy."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.models import PolicyStatus, RecognitionPolicy, RecognitionRule, RecognitionLedgerEntry
from recognition.runtime import active_policy


def make_reference():
    policy = RecognitionPolicy.objects.create(code="preparation-owner", name="Politique de recette",
        parameters={"credits_per_utility": "1"}, standard_window_hours=12)
    RecognitionRule.objects.create(policy=policy, code="sample", name="Règle de recette",
        signal_kind="access.used", channel="real_action", temporal_profile="pulse",
        measure={"op": "const", "value": "1"}, aggregation="SUM_DISTINCT_OUTCOME",
        attribution={"strategy": "signal_contributors"}, outcome_identity={"source": "signal.outcome_identity"})
    RecognitionPolicy.objects.filter(pk=policy.pk).update(status=PolicyStatus.ACTIVE,
        effective_from=timezone.now()-timedelta(days=1))
    policy.refresh_from_db()
    return policy


class PolicyDraftPreparationTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="draft-preparation-operator")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.curator = get_user_model().objects.create_user(username="draft-preparation-curator")
        grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.source = make_reference()
        self.url = reverse("platform_web:recognition-prepare", kwargs={"pk": self.source.pk})
        self.client.force_login(self.operator)

    def test_prepare_preserves_source_rules_effective_policy_and_audit(self):
        catalogue = self.client.get(reverse("platform_web:recognition"), {"policy_q": self.source.version_key})
        self.assertContains(catalogue, self.url)
        before = RecognitionPolicy.objects.count()
        ledger = RecognitionLedgerEntry.objects.count()
        effective = active_policy(at=timezone.now()).pk
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["review"]["next_version"], 2)
        self.assertEqual(RecognitionPolicy.objects.count(), before)
        confirmation = response.context["review"]["confirmation"]
        response = self.client.post(self.url, {"confirm": "1", "confirmation": confirmation,
                                               "reason": "Préparation synthétique"})
        self.assertEqual(response.status_code, 302)
        draft = RecognitionPolicy.objects.get(code=self.source.code, version=2)
        redirected = self.client.get(response["Location"])
        self.assertContains(redirected, draft.version_key)
        self.assertEqual(draft.status, PolicyStatus.DRAFT)
        self.assertIsNone(draft.effective_from)
        self.assertIsNone(draft.effective_until)
        self.assertEqual(draft.parameters, self.source.parameters)
        self.assertEqual(draft.standard_window_hours, self.source.standard_window_hours)
        self.assertEqual(draft.rules.count(), 1)
        self.assertEqual(draft.rules.get().measure, self.source.rules.get().measure)
        self.assertNotEqual(draft.rules.get().pk, self.source.rules.get().pk)
        self.source.refresh_from_db()
        self.assertEqual(self.source.status, PolicyStatus.ACTIVE)
        self.assertEqual(active_policy(at=timezone.now()).pk, effective)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        self.assertTrue(OperationsAuditLog.objects.filter(action="recognition.policy_draft_prepared",
            target_id=str(draft.pk)).exists())
        self.assertFalse(OperationsAuditLog.objects.filter(target_id=str(draft.pk),
            action__in=["recognition.policy_simulated","recognition.policy_published","recognition.policy_scheduled"]).exists())

    def test_replay_and_no_confirmation_do_not_create_versions(self):
        review = self.client.get(self.url).context["review"]
        no = self.client.post(self.url, {"confirmation": review["confirmation"], "reason":"Motif recetté"})
        self.assertEqual(no.status_code, 400)
        request = {"confirm":"1", "confirmation": review["confirmation"], "reason":"Motif recetté"}
        self.assertEqual(self.client.post(self.url, request).status_code, 302)
        self.assertEqual(self.client.post(self.url, request).status_code, 409)
        self.assertEqual(RecognitionPolicy.objects.filter(code=self.source.code).count(), 2)

    def test_freshness_source_status_and_version_allocation(self):
        review = self.client.get(self.url).context["review"]
        RecognitionPolicy.objects.filter(pk=self.source.pk).update(status=PolicyStatus.SUPERSEDED)
        response = self.client.post(self.url, {"confirm":"1", "confirmation":review["confirmation"],
                                              "reason":"Motif recetté"})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(RecognitionPolicy.objects.filter(code=self.source.code).count(), 1)
        self.assertEqual(response.context["review"]["next_version"], 2)

    def test_unrelated_operator_and_unpublished_source_closed(self):
        draft = RecognitionPolicy.objects.create(code="unpublished-preparation", name="Brouillon de recette")
        self.assertEqual(self.client.get(reverse("platform_web:recognition-prepare", kwargs={"pk":draft.pk})).status_code, 404)
        self.client.force_login(self.curator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {}).status_code, 403)

