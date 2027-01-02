"""Read-only Platform interoperability and owner configuration observations.

Do not equate an installed owner adapter or a local configuration with a
verified external session, a published capability, or a user's entitlement.
The provider-neutral M7 lists remain the installed generic registries only.
"""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import PermissionDenied

from accounts.social_providers import social_provider_statuses
from authorization.constants import PermissionCode
from authorization.services import can
from intelligence.interoperability import (
    platform_provider_connections,
    project_platform_provider_connection,
)

from payments.providers import payment_provider_observations

from .domain_integrations import platform_domain_integrations
from .projections import build_interoperability_payload


def _owner_service_observations(request=None) -> list[dict]:
    rows = []
    # Accounts already uses this owner selector for its login/registration
    # options. It exposes only names and the local configuration test.
    for provider in social_provider_statuses(request):
        configured = provider["configured"]
        rows.append({
            "code": f"accounts.{provider['id']}",
            "owner": "accounts",
            "display_name": provider["name"],
            "capability_label": "Connexion à un compte Makolo",
            "configuration_state": "configured" if configured else "unconfigured",
            "configuration_label": "Configuration détectée" if configured else "Non configuré ou indisponible localement",
            "verification_state": "not_checked",
            "verification_label": "Authentification externe non vérifiée",
            "usage_label": "Option proposée par Accounts lorsque sa configuration locale est sélectionnable.",
        })

    # Only the activation switch is observed: do not inspect credentials,
    # initialize a Firebase application, count endpoints or send anything.
    enabled = bool(getattr(settings, "MAKOLO_FIREBASE_PUSH_ENABLED", False))
    rows.append({
        "code": "notifications.fcm",
        "owner": "notifications",
        "display_name": "Notifications push (Firebase)",
        "capability_label": "Transmission des notifications aux appareils inscrits",
        "configuration_state": "enabled" if enabled else "disabled",
        "configuration_label": "Activation demandée" if enabled else "Désactivé",
        "verification_state": "not_checked",
        "verification_label": "Livraison externe non vérifiée",
        "usage_label": "Dépend des inscriptions et préférences de notification de chaque personne.",
    })
    rows.extend(payment_provider_observations())
    return rows


def build_platform_interoperability_payload(actor, *, request=None) -> dict:
    if not getattr(actor, "is_authenticated", False) or not can(actor, PermissionCode.PLATFORM_MANAGE):
        raise PermissionDenied("Autorité Platform requise.")
    connections = [
        project_platform_provider_connection(connection, manageable=True)
        for connection in platform_provider_connections()
    ]
    payload = build_interoperability_payload(
        context="platform",
        connections=connections,
        self_link="/api/v1/platform/interoperability/",
        actor=actor,
        authority_context="platform",
        domain_integrations=platform_domain_integrations(actor),
    )
    # Additive Platform-only evidence. These are observations of owner
    # configuration, not M7 Providers, Connections, Actions or publication.
    payload["owner_services"] = _owner_service_observations(request)
    payload["space_modules_included"] = False
    payload["personal_modules_included"] = False
    return payload
