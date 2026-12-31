from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from activities.services import create_activity
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization

from .models import PaymentObligationReason, PaymentObligationProcessingMode
from .obligation_services import (
    create_payment_obligation, mark_obligation_processing, satisfy_payment_obligation,
)
from .personal_now_attention import (
    personal_payment_attention_queryset, personal_payment_attention_situations,
)


class PersonalPaymentsNowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.payer = User.objects.create_user(username="now-payer")
        self.other = User.objects.create_user(username="now-other-payer")
        self.now = timezone.now()
        self.api = APIClient()

    def _obligation(self, **overrides):
        fields = dict(
            payer_profile=self.payer, payee_platform=True,
            reason=PaymentObligationReason.OTHER, label="Engagement de recette",
            amount=Decimal("3.00"), currency="USD",
            processing_mode=PaymentObligationProcessingMode.MAKOLO_PROVIDER,
            due_at=self.now - timedelta(minutes=1),
        )
        fields.update(overrides)
        return create_payment_obligation(**fields)

    def _rows(self, actor=None):
        actor = actor or self.payer
        return personal_payment_attention_situations(
            personal_payment_attention_queryset(actor, self.now), actor, self.now,
        )

    def test_owner_due_processing_and_satisfaction_continuity(self):
        obligation = self._obligation()
        pending = self._rows()[0]
        self.assertEqual(pending["source"]["id"], str(obligation.pk))
        self.assertEqual(pending["why_now"]["reason"], "payment_obligation_due_pending")
        self.assertEqual(pending["dimension"], "action")
        self.assertEqual(pending["business_actions"], [])
        self.api.force_authenticate(self.payer)
        r = self.api.get(pending["links"]["detail"])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "pending")
        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.get(pending["links"]["detail"]).status_code, 404)
        obligation = mark_obligation_processing(obligation=obligation)
        processing = self._rows()[0]
        self.assertEqual(processing["why_now"]["reason"], "payment_obligation_due_processing")
        self.assertEqual(processing["dimension"], "waiting")
        self.assertEqual(processing["id"], pending["id"])
        satisfy_payment_obligation(obligation=obligation, source="synthetic_test")
        self.assertEqual(self._rows(), [])

    def test_wrong_debtor_future_and_journey_readiness_not_duplicated(self):
        foreign = self._obligation(payer_profile=self.other, created_by=self.payer)
        space = Organization.objects.create(name="Espace de recette", created_by=self.payer)
        self._obligation(payer_profile=None, payer_space=space)
        self._obligation(due_at=self.now + timedelta(days=1))
        self._obligation(due_at=None)
        self._obligation(processing_mode=PaymentObligationProcessingMode.EXTERNAL)
        activity = create_activity(created_by=self.payer, owner_profile=self.payer, title="Démarche liée")
        journey = Journey.objects.create(
            initiated_by=self.payer, beneficiary=self.payer, activity=activity,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.CONFIRMED,
        )
        self._obligation(journey=journey)
        self.assertEqual(self._rows(), [])
        self.assertEqual(len(self._rows(self.other)), 1)
        self.assertEqual(personal_payment_attention_situations(
            [foreign], self.payer, self.now,
        ), [])
