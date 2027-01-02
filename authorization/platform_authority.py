"""Private read-side inspection of the authenticated operator's own authority.

Mandates, Role metadata and the existing resolver remain the owners. No
delegation policy, permission, historical entitlement snapshot or write path
is created by this projection.
"""
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.utils import timezone

from .constants import PLATFORM_PERMISSION_CODES, PermissionCode, SystemRoleCode
from .models import AuthorityScope, Mandate, MandateStatus, Permission
from .selectors import current_mandates
from .services import effective_permission_codes


_ROLE_LABELS = {
    SystemRoleCode.OPPORTUNITY_CURATOR: "Curateur des opportunités",
}

_PERMISSION_LABELS = {
    PermissionCode.OPPORTUNITIES_MANAGE: "Gérer les opportunités",
    PermissionCode.OPPORTUNITIES_REVIEW_SUBMISSIONS: "Examiner les propositions d’opportunités",
    PermissionCode.OPPORTUNITIES_SOURCES_VERIFY: "Vérifier les sources d’opportunités",
    PermissionCode.OPPORTUNITIES_MERGE: "Fusionner les opportunités",
    PermissionCode.PLATFORM_SUBSCRIPTIONS_GRANTS_MANAGE: "Gérer les droits exceptionnels d’abonnement",
}

# Translate established provenance only; source is not proof of the identity
# that performed the original attribution and unknown source text is not shown.
_SOURCE_LABELS = {
    "staff-backfill": "Reprise historique des autorités",
    "platform-service": "Attribution par le service d’autorité",
    "makolo-demo": "Démonstration",
    "makolo-beta": "Recette bêta",
    "beta-t34b": "Recette bêta",
    "makolo-world-2025-2026-v1": "Démonstration",
    "e2e-fixture": "Recette automatisée",
}


def _mandate_state(mandate, at, is_current):
    if is_current:
        return "En vigueur"
    if mandate.status == MandateStatus.REVOKED or mandate.revoked_at:
        return "Révoqué"
    if mandate.status == MandateStatus.SUSPENDED:
        return "Suspendu"
    if not mandate.role.is_active:
        return "Rôle désactivé"
    if mandate.valid_until and mandate.valid_until <= at:
        return "Échu"
    if mandate.valid_from and mandate.valid_from > at:
        return "Pas encore en vigueur"
    return "Non en vigueur"


def _mandate_row(mandate, *, at, is_current=False):
    grantor = mandate.granted_by
    return {
        "role": _ROLE_LABELS.get(mandate.role.code, mandate.role.name),
        "scope": mandate.get_scope_type_display(),
        "state": _mandate_state(mandate, at, is_current),
        "valid_from": mandate.valid_from,
        "valid_until": mandate.valid_until,
        "granted_at": mandate.granted_at,
        "grantor": (
            {"name": grantor.get_full_name() or grantor.username,
             "identifier": grantor.username} if grantor else None
        ),
        "origin": _SOURCE_LABELS.get(
            mandate.source, "Origine enregistrée, non qualifiée"
            if mandate.source else "Origine non renseignée",
        ),
        "revoked_at": mandate.revoked_at,
    }


def own_platform_authority(actor, *, history_page=1, at=None):
    """Only the current authenticated actor can examine this private ledger.

    Use the same validity predicate and effective permissions as Authorization;
    a mandate can be in force without carrying a particular active permission.
    Technical superuser access remains distinguishable from a product Mandate.
    """
    if not getattr(actor, "is_authenticated", False) or not actor.is_active:
        raise PermissionDenied("Autorité Platform requise.")
    at = at or timezone.now()
    effective = effective_permission_codes(actor, at=at) & PLATFORM_PERMISSION_CODES
    if not effective:
        raise PermissionDenied("Autorité Platform requise.")

    own = Mandate.objects.filter(
        profile=actor, scope_type=AuthorityScope.PLATFORM,
    ).select_related("role", "granted_by")
    current = list(current_mandates(at=at).filter(
        profile=actor, scope_type=AuthorityScope.PLATFORM,
    ).select_related("role", "granted_by").order_by("role__name", "pk"))
    expired_or_inactive = own.exclude(
        pk__in=[mandate.pk for mandate in current],
    ).order_by("-granted_at", "pk")
    page = Paginator(expired_or_inactive, 20).get_page(history_page)
    # Current labels are not claimed to be snapshots of a past role's permissions.
    page.object_list = [
        _mandate_row(mandate, at=at) for mandate in page.object_list
    ]
    permission_names = list(Permission.objects.filter(
        code__in=effective, is_active=True,
    ).order_by("domain", "name", "code").values_list("code", "name"))
    return {
        "observed_at": at,
        "technical_access": bool(actor.is_superuser),
        "current_mandates": [
            _mandate_row(mandate, at=at, is_current=True) for mandate in current
        ],
        "history": page,
        "effective_permissions": [
            _PERMISSION_LABELS.get(code, name) for code, name in permission_names
        ],
    }
