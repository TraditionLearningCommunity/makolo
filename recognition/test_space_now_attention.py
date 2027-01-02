from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role, revoke_mandate
from organizations.api.space_now_selection import _situation
from organizations.models import Organization

from .economy import redeem_reward
from .models import RewardDefinition
from .services import get_or_create_account
from .space_now_attention import (
    space_recognition_attention_queryset, space_recognition_attention_situations,
)


class SpaceRecognitionNowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.sender = User.objects.create_user(username="now-space-recognition-sender")
        self.actor = User.objects.create_user(username="now-space-recognition-actor")
        self.outsider = User.objects.create_user(username="now-space-recognition-outside")
        self.space = Organization.objects.create(name="Espace bénéficiaire", created_by=self.actor)
        self.other_space = Organization.objects.create(name="Autre espace", created_by=self.outsider)
        self.mandate = grant_space_role(
            profile=self.actor, space=self.space, role=SystemRoleCode.SPACE_OWNER,
            granted_by=self.actor, source="now-space-recognition-test",
        )
        account = get_or_create_account(profile=self.sender)
        account.points_balance = 100
        account.lifetime_earned = 100
        account.save()
        reward = RewardDefinition.objects.create(
            code="now-space-gift", version=1, name="Bénéfice de recette",
            points_cost=20, beneficiary_allowed=True, acceptance_required=True,
            fulfillment={"owner_domain": "external"},
        )
        self.redemption = redeem_reward(
            owner_account=account, reward=reward, idempotency_key="now-space-gift-1",
            actor_profile=self.sender, beneficiary_space=self.space,
        )

    def _items(self, profile=None, space=None, responsibility=None):
        profile = profile or self.actor
        space = space or self.space
        return space_recognition_attention_situations(
            space_recognition_attention_queryset(profile, space, responsibility),
            profile, space, timezone.now(), responsibility, make_situation=_situation,
        )

    def test_pending_consent_and_actual_owner_decision(self):
        item = self._items()[0]
        self.assertEqual(item["source"]["id"], str(self.redemption.pk))
        self.assertEqual(item["dimension"], "decision")
        self.assertEqual(item["handoffs"][0]["id"], str(self.space.pk))
        api = APIClient()
        api.force_authenticate(self.actor)
        r = api.get(reverse("recognition_api:space", kwargs={"space_id": self.space.pk}))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["incoming"][0]["id"], str(self.redemption.pk))
        self.client.force_login(self.actor)
        self.assertEqual(self.client.get(item["links"]["web"]).status_code, 200)
        self.assertEqual(self.client.post(reverse(
            "recognition:redemption-decision",
            kwargs={"redemption_id": self.redemption.pk, "decision": "accept"},
        )).status_code, 302)
        self.assertEqual(self._items(), [])

    def test_direct_permission_and_context_not_transferred(self):
        self.assertEqual(self._items(profile=self.outsider), [])
        self.assertEqual(self._items(space=self.other_space), [])
        self.assertEqual(self._items(responsibility=f"mandate:{self.mandate.pk}"), [])
        grant_space_role(profile=self.sender, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.actor, source="now-space-recognition-transfer")
        revoke_mandate(mandate=self.mandate, actor=self.sender)
        self.assertEqual(self._items(), [])
