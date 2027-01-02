# Execute only via manage.py shell in the disposable E2E recipe.
from core.platform_recipe_seed import _require_local_platform_recipe_settings
_require_local_platform_recipe_settings()
from accounts.models import User
from activities.models import Activity
from authorization.models import Mandate,AuthorityScope
from payments.models import Payment, PaymentObligation
from presentations.enums import VersionStatus, PresentationPurpose
from presentations.models import PresentationTemplateVersion, ActivityPresentation
from presentations.resolver import resolve_presentation
from recognition.models import RecognitionLedgerEntry, RecognitionRedemption, RecognitionPolicy, RewardDefinition
from subscriptions.models import SubscriptionPlan
from subscriptions.runtime_models import SubscriptionItem
from subscriptions.transition_models import SubscriptionTransition
from trust.models import VerificationClaim
assert User.objects.count()==18
assert Mandate.objects.filter(scope_type=AuthorityScope.PLATFORM).count()==1
offers=SubscriptionPlan.objects.filter(code__startswith="e2e-platform-staff-")
assert offers.count()==2
assert SubscriptionItem.objects.filter(plan__in=offers).count()==0
assert SubscriptionTransition.objects.filter(target_plan_version__plan__in=offers).count()==0
assert VerificationClaim.objects.filter(subject_profile__email="profile.user@e2e.makolo.test",status="requested").count()==1
public=PresentationTemplateVersion.objects.get(template__slug="e2e-platform-community-public")
private=PresentationTemplateVersion.objects.get(template__slug="e2e-platform-community-private")
assert public.status==VersionStatus.PUBLISHED and private.status==VersionStatus.DRAFT
activity=Activity.objects.get(title="Recette Platform — présentation")
assert ActivityPresentation.objects.get(activity=activity).template_version_id==public.pk
assert resolve_presentation(activity=activity,purpose=PresentationPurpose.PUBLIC_PAGE).template_version.pk==public.pk
assert RecognitionPolicy.objects.filter(status__in=["active","scheduled","retired","superseded"]).exists()
assert RewardDefinition.objects.filter(code="e2e-platform-reward",is_active=True).count()==1
assert RecognitionLedgerEntry.objects.count()==0 and RecognitionRedemption.objects.count()==0
print("Fixture invariants PASS; counts:",User.objects.count(),Mandate.objects.filter(scope_type=AuthorityScope.PLATFORM).count(),Payment.objects.count(),PaymentObligation.objects.count(),SubscriptionItem.objects.count(),SubscriptionTransition.objects.count())
from django.test import Client
from django.urls import reverse
from accounts.models import User
from activities.models import Activity
from presentations.models import PresentationTemplateModeration, PresentationTemplateVersion
from recognition.models import RecognitionPolicy, RewardDefinition
from subscriptions.runtime_models import Subscription
from subscriptions.models import SubscriptionPlan
from trust.models import VerificationClaim
staff=User.objects.get(email="staff@e2e.makolo.test")
holder=User.objects.get(email="profile.user@e2e.makolo.test")
operator=Client(); operator.force_login(staff)
ordinary=Client(); ordinary.force_login(holder)
claim=VerificationClaim.objects.get(subject_profile=holder,status="requested")
moderation=PresentationTemplateModeration.objects.get(version__template__slug="e2e-platform-community-public")
version=PresentationTemplateVersion.objects.get(template__slug="e2e-platform-community-private")
sub=Subscription.objects.get(profile=holder)
plan=SubscriptionPlan.objects.get(code="e2e-platform-staff-profile")
policy=RecognitionPolicy.objects.get(code="e2e-platform-policy")
reward=RewardDefinition.objects.get(code="e2e-platform-reward")
paths=[
    reverse("platform_web:self-authority"),
    reverse("operations:subscription-staff-offers",args=[sub.pk]),
    reverse("operations:subscription-staff-offer-review",args=[sub.pk,plan.current_version_id]),
    reverse("platform_web:trust-case",args=["verification",claim.pk]),
    reverse("platform_web:community-publications"),
    reverse("platform_web:community-publication",args=[moderation.pk]),
    reverse("platform_web:recognition-prepare",args=[policy.pk]),
    reverse("platform_web:recognition-availability",args=["reward",reward.pk]),
]
for path in paths:
    response=operator.get(path)
    rejected=ordinary.get(path)
    print(path,response.status_code,rejected.status_code)
    assert response.status_code==200,(path,response.status_code)
    assert rejected.status_code==403,(path,rejected.status_code)
assert b"Recette Platform" in operator.get(paths[2]).content
assert b"Recette Platform" in operator.get(paths[5]).content
assert b"brouillon priv" not in operator.get(paths[4]).content
assert ordinary.get(reverse("subscriptions:preview",args=[plan.current_version_id])).status_code==404
print("Eight owner HTTP routes 200 staff / 403 ordinary; Staff-only unavailable to holder; private draft absent.")
