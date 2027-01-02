from django.db.models import Q

from .enums import Provenance, VersionStatus, Visibility
from .models import PresentationTemplateVersion, PresentationThemeVersion


def available_template_versions(*, actor, activity, purpose):
    ownership = Q(template__visibility=Visibility.PUBLIC) | Q(template__owner_profile=actor)
    if activity.space_id:
        ownership |= Q(template__owner_space_id=activity.space_id)
    versions = (
        PresentationTemplateVersion.objects.filter(status=VersionStatus.PUBLISHED)
        .filter(ownership)
        .select_related("template")
        .order_by("template__name", "-version_number")
        .distinct()
    )
    return [
        version
        for version in versions
        if purpose in version.manifest.get("purposes", [])
    ]


def available_theme_versions(*, actor, activity):
    ownership = Q(theme__visibility=Visibility.PUBLIC) | Q(theme__owner_profile=actor)
    if activity.space_id:
        ownership |= Q(theme__owner_space_id=activity.space_id)
    return list(
        PresentationThemeVersion.objects.filter(status=VersionStatus.PUBLISHED)
        .filter(ownership)
        .select_related("theme")
        .order_by("theme__name", "-version_number")
        .distinct()
    )


OFFICIAL_GOVERNED_STATUSES = (VersionStatus.PUBLISHED, VersionStatus.RETIRED, VersionStatus.SUSPENDED)


def official_template_versions():
    """Public Makolo-owned version history, not private or Community content."""
    return PresentationTemplateVersion.objects.filter(
        template__provenance=Provenance.MAKOLO, template__visibility=Visibility.PUBLIC,
        template__owner_profile__isnull=True, template__owner_space__isnull=True,
        status__in=OFFICIAL_GOVERNED_STATUSES,
    )


def community_publications():
    """Public contributions with a completed review and actual publication."""
    from .library_models import PresentationTemplateModeration

    return PresentationTemplateModeration.objects.filter(
        version__template__provenance__in=(Provenance.USER, Provenance.SPACE),
        version__template__visibility=Visibility.PUBLIC,
        version__status__in=OFFICIAL_GOVERNED_STATUSES,
        version__published_at__isnull=False,
        reviewed_at__isnull=False,
        reviewed_by__isnull=False,
    )
