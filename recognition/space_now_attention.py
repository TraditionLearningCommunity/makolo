"""Space-owned consent inbox for Now.

Exactly the same owner fact and direct spend permission as the canonical
Recognition Space dashboards. A generic Recognition account, balance, reward or
membership alone does not justify a current situation.
"""

from django.urls import reverse

from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission

from .models import RecognitionRedemption, RedemptionStatus


def _admitted_scope(profile, space, responsibility_key):
    # This is a Space-wide responsibility, not an Activity or Journey. Do not
    # merge it into a narrower activity-responsibility lens.
    return (
        getattr(profile, "is_authenticated", False)
        and responsibility_key in {None, "", "all"}
        and has_direct_space_permission(profile, space, PermissionCode.SPACE_RECOGNITION_SPEND)
    )


def space_recognition_attention_queryset(profile, space, responsibility_key=None):
    qs = RecognitionRedemption.objects.all()
    if not _admitted_scope(profile, space, responsibility_key):
        return qs.none()
    return qs.filter(
        beneficiary_space=space,
        status=RedemptionStatus.REQUESTED,
        fulfillment_snapshot__consent_state="pending",
    ).select_related("reward").order_by("pk")


def space_recognition_attention_situations(
    rows, profile, space, observed_at, responsibility_key=None, *, make_situation,
):
    if not _admitted_scope(profile, space, responsibility_key):
        return []
    result = []
    for redemption in rows:
        if (
            redemption.beneficiary_space_id != space.pk
            or redemption.status != RedemptionStatus.REQUESTED
            or redemption.fulfillment_snapshot.get("consent_state") != "pending"
        ):
            continue
        result.append(make_situation(
            space=space, source_kind="recognition_redemption", source_id=redemption.pk,
            activity_id=None, human_context=redemption.reward.name,
            subject="Bénéfice proposé à l’Espace",
            state="Une décision de l’Espace est attendue.",
            why_now="Un bénéfice a été proposé à cet Espace et attend son consentement.",
            reason="recognition_space_beneficiary_consent_required",
            turn="collective", response_type="decide",
            destination="space_recognition", native_id=space.pk, native_link="/appuis",
            web_url=reverse("recognition:space-dashboard", kwargs={"space_id": space.pk}),
            observed_at=observed_at, action_label="Examiner le bénéfice",
        ))
    return result
