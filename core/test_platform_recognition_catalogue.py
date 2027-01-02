"""Recognition's owner catalogue makes every policy reachable."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from authorization.constants import SystemRoleCode
from authorization.platform_services import grant_platform_role
from operations.models import OperationsAuditLog
from recognition.models import PolicyStatus, RecognitionPolicy, RecognitionLedgerEntry


class PlatformRecognitionCatalogueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = get_user_model().objects.create_user(username="policy-catalogue-operator")
        grant_platform_role(profile=cls.operator, role=SystemRoleCode.PLATFORM_ADMIN)
        cls.curator = get_user_model().objects.create_user(username="policy-catalogue-curator")
        grant_platform_role(profile=cls.curator, role=SystemRoleCode.OPPORTUNITY_CURATOR)
        RecognitionPolicy.objects.bulk_create([
            RecognitionPolicy(code=f"workshop-{i:03d}", name=f"Qualification synthétique {i:03d}")
            for i in range(81)
        ])
        cls.target = RecognitionPolicy.objects.create(
            code="zz-workshop-target", version=2, name="Qualification synthétique finale"
        )
        RecognitionPolicy.objects.create(
            code="zz-workshop-target", version=1, name="Qualification synthétique ancienne",
            status=PolicyStatus.RETIRED,
        )

    def setUp(self):
        self.client.force_login(self.operator)
        self.url = reverse("platform_web:recognition")

    def test_catalogue_continues_to_last_policy_and_existing_owner_action(self):
        before = list(RecognitionPolicy.objects.values_list("pk", "status"))
        ledger_count = RecognitionLedgerEntry.objects.count()
        audits = OperationsAuditLog.objects.count()
        fetched = []
        for number in (1, 2, 3):
            response = self.client.get(self.url, {"policy_q": "Qualification synthétique", "policy_page": number})
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            policies = response.context["policies"]
            self.assertEqual(policies.number, number)
            fetched.extend(policy.pk for policy in policies)
            if policies.has_next():
                self.assertContains(response, f"policy_page={number + 1}")
                self.assertContains(response, "policy_q=Qualification+synth%C3%A9tique")
        expected = RecognitionPolicy.objects.filter(name__icontains="Qualification synthétique").order_by(
            "code", "-version", "pk"
        ).values_list("pk", flat=True)
        self.assertEqual(fetched, list(expected))
        self.assertEqual(len(fetched), 83)
        path = reverse("platform_web:recognition-simulation", kwargs={"pk": self.target.pk})
        self.assertContains(response, path)
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(list(RecognitionPolicy.objects.values_list("pk", "status")), before)
        self.assertEqual(RecognitionLedgerEntry.objects.count(), ledger_count)
        self.assertEqual(OperationsAuditLog.objects.count(), audits)

    def test_search_by_name_reference_version_and_owner_status(self):
        response = self.client.get(self.url, {"policy_q": self.target.version_key, "policy_status": "draft"})
        self.assertEqual(list(response.context["policies"]), [self.target])
        self.assertContains(response, 'value="draft" selected')
        response = self.client.get(self.url, {"policy_q": "qualification synthétique ancienne", "policy_status": "retired"})
        self.assertEqual([p.version for p in response.context["policies"]], [1])
        response = self.client.get(self.url, {"policy_q": self.target.version_key, "policy_status": "retired"})
        self.assertEqual(list(response.context["policies"]), [])
        self.assertContains(response, "Aucune politique correspondante.")

    def test_curator_does_not_gain_recognition_authority(self):
        self.client.force_login(self.curator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
