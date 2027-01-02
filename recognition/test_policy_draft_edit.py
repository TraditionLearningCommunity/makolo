"""Bounded draft edits use owner validation and never change policy applicability."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.draft_edit_services import draft_edit_confirmation, edit_policy_draft
from recognition.governance_services import prepare_policy_draft, policy_draft_preparation_review
from recognition.models import PolicyStatus, RecognitionLedgerEntry
from recognition.runtime import active_policy
from recognition.test_policy_draft_preparation import make_reference


class PolicyDraftEditTests(TestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="draft-edit-operator")
        grant_platform_role(profile=self.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        self.curator = get_user_model().objects.create_user(username="draft-edit-curator")
        grant_platform_role(profile=self.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        self.source = make_reference()
        reviewed = policy_draft_preparation_review(actor=self.operator, source=self.source)
        self.draft = prepare_policy_draft(actor=self.operator, source_id=self.source.pk,
            confirmation=reviewed["confirmation"], reason="Préparation de recette")
        self.rule = self.draft.rules.get()
        self.client.force_login(self.operator)
        self.url = reverse("platform_web:recognition-edit", kwargs={"pk": self.draft.pk})
        self.rule_url = reverse("platform_web:recognition-rule-edit", kwargs={"pk": self.draft.pk,"rule_pk": self.rule.pk})

    def _metadata(self):
        return {"name": "Brouillon revu", "description": "Description de recette", "standard_window_hours": 24,
                "confirmation": self.client.get(self.url).context["confirmation"],
                "reason": "Correction de recette", "confirm": "1"}

    def _rule_data(self):
        return {"name": "Règle modifiée", "temporal_profile": "pulse", "aggregation": "SUM_DISTINCT_OUTCOME",
                "combination": "additive", "priority": 50, "enabled": "on", "constant_value": "2",
                "confirmation": self.client.get(self.rule_url).context["confirmation"],
                "reason":"Correction de recette", "confirm":"1"}

    def test_metadata_and_existing_rule_edit_from_canonical_paths(self):
        ledger = RecognitionLedgerEntry.objects.count()
        effective = active_policy(at=timezone.now()).pk
        listing = self.client.get(reverse("platform_web:recognition"), {"policy_q": self.draft.version_key})
        self.assertContains(listing, self.url)
        self.assertContains(self.client.get(self.url), self.rule_url)
        self.assertEqual(self.client.post(self.url, self._metadata()).status_code, 302)
        self.assertEqual(self.client.post(self.rule_url, self._rule_data()).status_code, 302)
        self.draft.refresh_from_db()
        self.rule.refresh_from_db()
        self.source.refresh_from_db()
        self.assertEqual(self.draft.status, PolicyStatus.DRAFT)
        self.assertEqual(self.draft.name, "Brouillon revu")
        self.assertEqual(self.draft.standard_window_hours, 24)
        self.assertEqual(self.draft.parameters, self.source.parameters)
        self.assertEqual(self.rule.measure["value"], "2")
        self.assertEqual(self.rule.priority, 50)
        self.assertEqual(self.source.rules.get().measure["value"], "1")
        self.assertEqual(active_policy(at=timezone.now()).pk, effective)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger)
        self.assertEqual(OperationsAuditLog.objects.filter(action="recognition.policy_draft_edited",
            target_id=str(self.draft.pk)).count(), 2)

    def test_replay_and_invalid_window_dsl_and_unexpected_fields_are_refused(self):
        data = self._metadata()
        self.assertEqual(self.client.post(self.url, {**data,"standard_window_hours": 169}).status_code, 400)
        self.assertEqual(self.client.post(self.url, {**data,"status":"active"}).status_code, 400)
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        self.assertEqual(self.client.post(self.url, data).status_code, 409)
        rule = self._rule_data()
        self.assertEqual(self.client.post(self.rule_url, {**rule, "temporal_profile":"stock"}).status_code, 400)
        self.assertEqual(self.client.post(self.rule_url, {**rule, "constant_value":"NaN"}).status_code, 400)
        self.assertEqual(self.client.post(self.rule_url, {**rule, "measure":'{}'}).status_code, 400)
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.measure["value"], "1")

    def test_owner_service_refuses_unreviewed_fields_and_non_draft(self):
        with self.assertRaises(ValidationError):
            edit_policy_draft(actor=self.operator, policy_id=self.draft.pk,
                confirmation=draft_edit_confirmation(actor=self.operator, policy=self.draft),
                values={"name":"Modifier","description":"","standard_window_hours":24,"parameters":{}},
                reason="Recette propriétaire")
        self.assertEqual(self.client.get(reverse("platform_web:recognition-edit", kwargs={"pk":self.source.pk})).status_code, 404)
        self.client.force_login(self.curator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
