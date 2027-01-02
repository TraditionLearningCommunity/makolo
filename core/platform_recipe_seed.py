"""Opt-in local-only E2E operator fixtures; no application runtime entry point."""
import os
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management import CommandError
from django.db import transaction

from accounts.models import User
from activities.models import ActivityStatus, ActivityVisibility
from activities.services import create_activity
from authorization.models import AuthorityScope, Mandate, Role, RolePermission
from payments.models import Payment, PaymentObligation
from presentations.catalog import ensure_builtin_catalog
from presentations.enums import PresentationPurpose
from presentations.library_services import duplicate_template, publish_template_version, submit_template_version
from presentations.services import configure_activity_presentation, publish_activity_presentation
from recognition.governance_services import (
    policy_configuration_fingerprint, policy_publication_review, publish_policy_for_actor, record_policy_simulation,
)
from recognition.models import (
    PolicyStatus, RecognitionLedgerEntry, RecognitionPolicy, RecognitionRedemption, RecognitionRule, RewardDefinition,
    RewardKind,
)
from subscriptions.billing_models import BillingPeriodUnit, PlanVersionBillingTerms
from subscriptions.contracts import AcquisitionMode, CatalogVisibility
from subscriptions.models import FeatureDefinition, PlanEntitlement, PlanVersion, SubscriptionPlan
from subscriptions.runtime_models import SubscriptionItem
from subscriptions.transition_models import SubscriptionTransition
from subscriptions.services import publish_plan_version
from trust.models import VerificationClaimType
from trust.services import request_verification


def _require_local_platform_recipe_settings():
    """Reject non-isolated settings before any optional fixture operation."""
    db = settings.DATABASES["default"]
    path = os.environ.get("DJANGO_DB_PATH")
    if (
        not settings.IS_E2E or db["ENGINE"] != "django.db.backends.sqlite3"
        or not path or not Path(path).is_absolute()
        or Path(path).resolve() != Path(db["NAME"]).resolve()
        or Path(path).resolve() == (settings.BASE_DIR / "db.sqlite3").resolve()
        or os.environ.get("DATABASE_URL")
        or settings.MAKOLO_FIREBASE_PUSH_ENABLED or not settings.PAYMENTS_SANDBOX_ENABLED
        or settings.EMAIL_BACKEND != "django.core.mail.backends.filebased.EmailBackend"
        or settings.STORAGES["default"]["BACKEND"] != "django.core.files.storage.FileSystemStorage"
    ):
        raise CommandError("La recette Platform exige une base SQLite locale explicite, isolée et sans services réels.")
    root = Path(path).resolve().parent
    for name, actual in (("DJANGO_MEDIA_ROOT", settings.MEDIA_ROOT),
                         ("DJANGO_EMAIL_FILE_PATH", settings.EMAIL_FILE_PATH)):
        value = os.environ.get(name)
        if (not value or not Path(value).is_absolute()
                or Path(value).resolve() != Path(actual).resolve()
                or not Path(value).resolve().is_relative_to(root)
                or Path(value).resolve() == root):
            raise CommandError("Les fichiers de recette doivent être isolés sous le dossier de la base.")


def require_fresh_platform_recipe_database():
    """Before the existing E2E flush, forbid any populated/default database."""
    _require_local_platform_recipe_settings()
    if User.objects.exists():
        raise CommandError("La recette Platform exige une base migrée sans compte existant.")


def platform_catalog_signature():
    """Compare the migrated catalog with the restored catalog, not grants."""
    roles = Role.objects.filter(scope_type=AuthorityScope.PLATFORM)
    return (
        set(roles.values_list("code", "is_system", "is_active")),
        set(RolePermission.objects.filter(role__in=roles).values_list(
            "role__code", "permission__code", "permission__scope_type", "permission__is_active",
        )),
    )


@transaction.atomic
def seed_platform_recipe(*, users):
    """Called only by prepare_e2e after its normal synthetic population."""
    _require_local_platform_recipe_settings()
    if not all(user.email.endswith("@e2e.makolo.test") for user in users.values()):
        raise CommandError("Comptes E2E synthétiques uniquement.")
    staff, author, holder = users["staff"], users["owner"], users["profile"]
    def economic_counts():
        return (Payment.objects.count(), PaymentObligation.objects.count(),
                SubscriptionItem.objects.count(), SubscriptionTransition.objects.count(),
                RecognitionLedgerEntry.objects.count(), RecognitionRedemption.objects.count())

    baseline = economic_counts()
    platform_mandates = set(Mandate.objects.filter(scope_type=AuthorityScope.PLATFORM)
                            .values_list("pk", "profile_id", "role_id", "status"))

    # Create published offers only. The operator must perform the request
    # themselves; no obligation, subscription item or Payment is pre-created.
    offers = {}
    for subject, amount in (("profile", "17.00"), ("space", "0.00")):
        plan = SubscriptionPlan.objects.create(code=f"e2e-platform-staff-{subject}", subject_type=subject, plan_type="addon")
        version = PlanVersion.objects.create(
            plan=plan, version=1, name=f"Recette Platform — offre {subject}",
            acquisition_mode=AcquisitionMode.STAFF_ONLY, catalog_visibility=CatalogVisibility.PUBLIC,
        )
        PlanVersionBillingTerms.objects.create(
            plan_version=version, amount=Decimal(amount), currency="USD",
            billing_period_unit=BillingPeriodUnit.MONTH, billing_period_count=1,
        )
        if subject == "space":
            PlanEntitlement.objects.create(plan_version=version,
                feature=FeatureDefinition.objects.get(code="team.members"), value=8)
        publish_plan_version(version)
        offers[f"staff_offer_{subject}"] = version.pk

    claim = request_verification(actor=holder, subject_profile=holder, claim_type=VerificationClaimType.PROFILE_IDENTITY)

    templates, themes = ensure_builtin_catalog(actor=author)
    _, public_version = duplicate_template(actor=author, source_version=templates["formal"],
        slug="e2e-platform-community-public", name="Recette Platform — contribution publique")
    moderation = submit_template_version(actor=author, version=public_version)
    public_version = publish_template_version(actor=staff, version=public_version, note="Publication de fixture E2E")
    _, private_version = duplicate_template(actor=author, source_version=templates["formal"],
        slug="e2e-platform-community-private", name="Recette Platform — brouillon privé")
    activity = create_activity(owner_profile=holder, created_by=holder, title="Recette Platform — présentation",
        status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC)
    binding = configure_activity_presentation(actor=holder, activity=activity, purpose=PresentationPurpose.PUBLIC_PAGE,
        template_version=public_version, theme_version=themes["makolo-violet"])
    publish_activity_presentation(actor=holder, presentation=binding)

    # Same closed-DSL constant rule as the owner regression fixture, not a
    # production policy. Never update or supersede an existing policy.
    policy = RecognitionPolicy.objects.filter(status=PolicyStatus.ACTIVE).order_by("code", "version").first()
    if policy is None:
        policy = RecognitionPolicy.objects.create(code="e2e-platform-policy", name="Recette Platform — politique",
            parameters={"credits_per_utility": "1"}, standard_window_hours=12)
        RecognitionRule.objects.create(policy=policy, code="sample", name="Règle de recette",
            signal_kind="access.used", channel="real_action", temporal_profile="pulse",
            measure={"op": "const", "value": "1"}, aggregation="SUM_DISTINCT_OUTCOME",
            attribution={"strategy": "signal_contributors"}, outcome_identity={"source": "signal.outcome_identity"})
        record_policy_simulation(actor=staff, policy_id=policy.pk, expected_status=policy.status,
            expected_configuration=policy_configuration_fingerprint(policy), reason="Simulation de fixture E2E")
        policy.refresh_from_db()
        review = policy_publication_review(actor=staff, policy=policy)
        publish_policy_for_actor(actor=staff, policy_id=policy.pk, expected_status=policy.status,
            expected_configuration=review["confirmation"], reason="Publication de fixture E2E")
        policy.refresh_from_db()

    reward = RewardDefinition.objects.create(code="e2e-platform-reward", name="Recette Platform — récompense",
        kind=RewardKind.ACCESS, points_cost=10, stock=5,
        fulfillment={"activity_id": str(activity.pk), "create_credential": False},
        eligibility={"beneficiary_subject_types": ["profile"], "max_per_owner": 2})
    if baseline != economic_counts():
        raise CommandError("La préparation a créé une écriture économique inattendue.")
    if platform_mandates != set(Mandate.objects.filter(scope_type=AuthorityScope.PLATFORM)
                                .values_list("pk", "profile_id", "role_id", "status")):
        raise CommandError("La préparation a modifié un mandat Platform.")
    return {
        **offers, "trust_claim": claim.pk, "community_moderation": moderation.pk,
        "community_private_draft": private_version.pk, "presentation_activity": activity.pk,
        "recognition_policy": policy.version_key, "reward": reward.pk,
    }
