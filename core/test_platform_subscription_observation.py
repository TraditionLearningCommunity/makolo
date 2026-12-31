"""L7: source-labelled subscription observation, no new operator authority."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from analytics_app.domain_event_consumer import consume_analytics_event
from analytics_app.subscription_metrics import build_subscription_metrics
from authorization.constants import PermissionCode, SystemRoleCode
from authorization.models import RolePermission
from authorization.platform_services import grant_platform_role
from domain_events.contracts import DomainEventType
from domain_events.services import emit_domain_event
from subscriptions.models import FeatureDefinition
from subscriptions.runtime_services import create_entitlement_grant, revoke_entitlement_grant


class PlatformSubscriptionObservationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="l7-observer", password="test-only")
        self.mandate = grant_platform_role(
            profile=self.user, role=SystemRoleCode.PLATFORM_ADMIN, granted_by=self.user,
        )
        self.client.force_login(self.user)
        self.url = reverse("operations:subscriptions")

    def test_grants_respect_current_validity_and_feature(self):
        feature = FeatureDefinition.objects.create(
            code="l7.test.feature", name="Test", domain="test", value_type="boolean",
            supports_profile=True, aggregation_strategy="BOOLEAN_OR",
            enforcement_policy="feature_gate",
        )
        now = timezone.now()
        def grant(**kw):
            return create_entitlement_grant(feature=feature, value=True, reason="synthetic",
                                            profile=self.user, **kw)
        before = build_subscription_metrics()["active_grants"]
        grant(valid_from=now - timedelta(hours=1))
        grant(valid_from=now + timedelta(hours=1))
        grant(valid_from=now - timedelta(hours=2), valid_until=now)
        revoke_entitlement_grant(grant=grant(valid_from=now - timedelta(hours=1)), reason="synthetic revoke")
        self.assertEqual(build_subscription_metrics()["active_grants"], before + 1)
        FeatureDefinition.objects.filter(pk=feature.pk).update(is_active=False)
        self.assertEqual(build_subscription_metrics()["active_grants"], before)

    def test_historical_provenance_and_absence(self):
        self.assertIsNone(build_subscription_metrics()["last_fact_at"])
        self.assertContains(self.client.get(self.url), "Aucun fait correspondant observé.")
        event = emit_domain_event(
            event_type=DomainEventType.SUBSCRIPTION_TRANSITION_COMPLETED,
            source_type="subscription", source_id="synthetic-private-source",
            idempotency_key="l7-test-event", payload={"subject_type": "profile",
                "subject_id": str(self.user.pk)}, process_on_commit=False,
        )
        consume_analytics_event(event)
        consume_analytics_event(event)
        metrics = build_subscription_metrics()
        self.assertEqual(metrics["last_fact_at"], event.occurred_at)
        self.assertEqual(metrics["transitions"][DomainEventType.SUBSCRIPTION_TRANSITION_COMPLETED], 1)
        response = self.client.get(self.url)
        self.assertContains(response, "États des Subscriptions enregistrées")
        self.assertContains(response, "Dernier événement observé")
        self.assertNotContains(response, "synthetic-private-source")
        self.assertNotContains(response, "l7-test-event")
        self.assertNotContains(response, "Aucun fait correspondant observé.")

    def test_specialized_operator_cannot_read_aggregate(self):
        RolePermission.objects.filter(role=self.mandate.role).exclude(
            permission__code=PermissionCode.PLATFORM_SUBSCRIPTIONS_REVIEWS_MANAGE,
        ).delete()
        with patch("operations.templatetags.subscription_operations.build_subscription_metrics") as metrics:
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "Historique des faits observés")
            metrics.assert_not_called()
