"""Bounded internal identity-review facts, not a new Trust authority.

Control of both accounts or individual Profile identity checks do not prove
they have the same human subject. No evidence file, private review note or
personal attribute is read, compared or returned.
"""
import json

from django.utils import timezone
from django.utils.crypto import salted_hmac

from trust.models import VerificationClaim, VerificationClaimType, VerificationStatus

MAX_IDENTITY_CLAIMS = 256


def identity_plan_observation(*, participants):
    rows = list(VerificationClaim.objects.filter(
        subject_profile_id__in=[p.user_id for p in participants],
        claim_type=VerificationClaimType.PROFILE_IDENTITY,
    ).order_by("pk").values_list(
        "pk", "subject_profile_id", "status", "valid_from", "valid_until",
        "revoked_at", "reviewed_at", "updated_at",
    )[:MAX_IDENTITY_CLAIMS + 1])
    complete = len(rows) <= MAX_IDENTITY_CLAIMS
    now = timezone.now()
    # Bind relevant individual Trust observations opaquely, including time
    # passing through an existing validity boundary. Never infer equivalence,
    # compare identity documents, or expose individual claim presence/status.
    observations = []
    if complete:
        for row in rows:
            _, _, status, start, end, revoked, _, _ = row
            active = (status == VerificationStatus.VERIFIED and revoked is None
                      and (start is None or start <= now) and (end is None or end > now))
            observations.append((*row, active))
    digest = salted_hmac(
        "makolo.merge.identity-owner-observation.v1",
        json.dumps([complete, observations], default=str, separators=(",", ":")),
        algorithm="sha256",
    ).hexdigest()
    return {
        "account_control_preparation_consents_current": True,
        "common_person_established": False,
        "identity_continuity_authorized": False,
        "identity_continuity_review": "owner_policy_and_independent_evidence_required_when_applicable",
        "individual_claim_scope_complete": complete,
        "opaque_individual_claim_revision": digest,
    }
