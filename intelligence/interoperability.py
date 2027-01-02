from __future__ import annotations

from django.db.models import Exists, OuterRef, Prefetch

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission
from authorization.services import can
from interoperability.connections import ConnectionRef, ConnectionScope, authorize_connection

from .models import IntelligenceRoute, ProviderConnection, ProviderCredential, ProviderHealth, ProviderScope
from .provider_factory import configured_provider_capabilities, configured_provider_requires_model


def connection_ref(connection: ProviderConnection) -> ConnectionRef:
    """Project Intelligence persistence onto the provider-neutral Connection contract.

    ``ProviderConnection.profile`` points at ``UserProfile`` while Makolo
    authority and authenticated actors use the canonical auth user. The generic
    Profile Connection owner id therefore uses ``UserProfile.user_id`` rather
    than the presentation-profile row id.
    """

    return ConnectionRef(
        id=str(connection.pk),
        scope=ConnectionScope(connection.scope),
        enabled=connection.enabled,
        profile_id=(
            str(connection.profile.user_id)
            if connection.profile_id
            else None
        ),
        space_id=str(connection.space_id) if connection.space_id else None,
    )


def authorize_provider_connection(*, actor, connection: ProviderConnection) -> None:
    """Apply current Makolo authority to an Intelligence provider Connection.

    The provider credential is intentionally absent from the projection. A
    personal Connection is usable only by its owning Profile; Space and
    platform Connections require current Mandate/Permission authority.
    """

    ref = connection_ref(connection)
    authorize_connection(
        actor_id=str(actor.pk),
        connection=ref,
        has_platform_authority=lambda: can(actor, PermissionCode.PLATFORM_MANAGE),
        has_space_authority=lambda _space_id: bool(
            connection.scope == ProviderScope.SPACE
            and connection.space_id
            and has_direct_space_permission(
                actor,
                connection.space,
                PermissionCode.SPACE_MANAGE,
            )
        ),
    )


def provider_connections_for_profile(actor):
    return (
        ProviderConnection.objects.filter(
            scope=ProviderScope.PROFILE,
            profile__user=actor,
        )
        .select_related("profile")
        .prefetch_related("routes")
        .order_by("priority", "name", "id")
    )


def provider_connections_for_space(space):
    return (
        ProviderConnection.objects.filter(scope=ProviderScope.SPACE, space=space)
        .select_related("space")
        .prefetch_related("routes")
        .order_by("priority", "name", "id")
    )


def platform_provider_connections():
    return (
        ProviderConnection.objects.filter(scope=ProviderScope.PLATFORM)
        .annotate(credential_present=Exists(ProviderCredential.objects.filter(connection_id=OuterRef("pk"))))
        .only("id", "name", "protocol", "scope", "enabled", "health_status",
              "last_checked_at", "default_model", "priority")
        .prefetch_related(Prefetch("routes", queryset=IntelligenceRoute.objects.only(
            "id", "connection_id", "capability", "enabled", "model", "priority",
        )))
        .order_by("priority", "name", "id")
    )


def _public_health(value: str) -> str:
    if value in {ProviderHealth.UNAVAILABLE, ProviderHealth.INVALID_CREDENTIALS}:
        return ProviderHealth.UNAVAILABLE
    if value == ProviderHealth.HEALTHY:
        return ProviderHealth.HEALTHY
    if value == ProviderHealth.DEGRADED:
        return ProviderHealth.DEGRADED
    return ProviderHealth.UNKNOWN


def project_provider_connection(connection: ProviderConnection, *, manageable: bool) -> dict:
    capabilities = sorted(
        {route.capability for route in connection.routes.all() if route.enabled}
    )
    usable = bool(
        manageable
        and connection.enabled
        and capabilities
        and connection.health_status
        not in {ProviderHealth.UNAVAILABLE, ProviderHealth.INVALID_CREDENTIALS}
    )
    demo = connection.default_model == "demo-disabled" or connection.name.startswith("[DEMO Connexion] ")
    return {
        "demo": demo,
        "simulation_only": demo,
        "external_execution": False if demo else usable,
        "id": str(connection.pk),
        "scope": connection.scope,
        "owner": "intelligence",
        "provider_protocol": connection.protocol,
        "display_name": connection.name,
        "available": True,
        "connected": True,
        "usable": usable and not demo,
        "manageable": bool(manageable),
        "enabled": connection.enabled,
        "status": "connected" if connection.enabled else "disabled",
        "health": _public_health(connection.health_status),
        "capabilities": capabilities,
        "permissions": {
            "use": usable and not demo,
            "manage": bool(manageable),
        },
    }


def project_platform_provider_connection(connection: ProviderConnection, *, manageable: bool) -> dict:
    """Bounded administrative evidence, not a remote health test or user offer."""
    row = project_provider_connection(connection, manageable=manageable)
    supported = configured_provider_capabilities(connection.protocol)
    requires_model = configured_provider_requires_model(connection.protocol)
    compatible = set()
    unsupported_count = incomplete_count = 0
    for route in connection.routes.all():
        if not route.enabled:
            continue
        if route.capability not in supported:
            unsupported_count += 1
        elif requires_model and not (route.model.strip() or connection.default_model.strip()):
            incomplete_count += 1
        else:
            compatible.add(route.capability)
    # SQL EXISTS only: no secret, key hint, decryptor or provider instance.
    # A locally complete configuration can still fail at runtime; do not
    # interpret a credential record as verified credentials.
    present = bool(connection.credential_present)
    configured = present and bool(compatible)
    state = ("incomplete" if not configured else
             "partial" if unsupported_count or incomplete_count else "candidate")
    row["configuration_observation"] = {
        "state": state,
        "credential_present": present,
        "compatible_capabilities": sorted(compatible),
        "unsupported_route_count": unsupported_count,
        "incomplete_route_count": incomplete_count,
        "last_checked_at": connection.last_checked_at.isoformat() if connection.last_checked_at else None,
    }
    # Narrow the old administrative usability indication for local impossibilities.
    # This is neither a new permission nor proof of runtime or remote availability.
    row["usable"] = bool(row["usable"] and configured)
    row["permissions"]["use"] = row["usable"]
    return row
