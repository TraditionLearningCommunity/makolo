from django.urls import path
from accounts.privacy_web import PrivacyRequestQueueView, PrivacyRequestDetailView
from .platform_trust_views import PlatformTrustCaseView
from .platform_community_views import (PlatformCommunityQueueView, PlatformCommunityReviewView, PlatformCommunityPreviewView,
    PlatformCommunityPublicationsView, PlatformCommunityPublicationView, PlatformCommunityPublicationPreviewView)
from .platform_authority_views import PlatformOwnAuthorityView
from .platform_official_templates import PlatformOfficialTemplateListView, PlatformOfficialTemplateDetailView, PlatformOfficialTemplatePreviewView
from .platform_recognition_prepare_views import PlatformRecognitionPrepareView
from .platform_recognition_reward_prepare import PlatformRecognitionRewardPrepareView
from .platform_recognition_edit_views import PlatformRecognitionEditView, PlatformRecognitionRuleCopyView, PlatformRecognitionRuleRemovalView
from .platform_curation_views import PlatformCurationCreateView, PlatformCurationDecisionView, PlatformCurationDetailView, PlatformCurationSourceHistoryView, PlatformSubmissionReviewView

from .platform_web_views import (
    PlatformAuditView, PlatformHomeView, PlatformInteroperabilityView,
    PlatformInvestigateView, PlatformSpaceInvestigationView, PlatformEventInvestigationView, PlatformOperationsView, PlatformTrustView, PlatformCurationView, PlatformOpportunityMergeView, PlatformSubscriptionsView, PlatformRecognitionSimulationView,
    PlatformRecognitionView, PlatformRecognitionCreditValuationView, PlatformRecognitionAvailabilityView, PlatformRecognitionActionView, PlatformSystemView, PlatformSystemFailureRegisterView, PlatformSpaceDecisionView, PlatformEventDecisionView,
)

app_name = "platform_web"

urlpatterns = [
    path("", PlatformHomeView.as_view(), name="home"),
    path("responsabilites/", PlatformOwnAuthorityView.as_view(), name="self-authority"),
    path("investigate/", PlatformInvestigateView.as_view(), name="investigate"),
    path("investigate/spaces/<uuid:pk>/", PlatformSpaceInvestigationView.as_view(), name="investigation-space"),
    path("investigate/events/<uuid:pk>/", PlatformEventInvestigationView.as_view(), name="investigation-event"),
    path("privacy-requests/", PrivacyRequestQueueView.as_view(), name="privacy-requests"),
    path("privacy-requests/<uuid:pk>/", PrivacyRequestDetailView.as_view(), name="privacy-request"),
    path("operations/", PlatformOperationsView.as_view(), name="operations"),
    path("operations/contributions/", PlatformCommunityQueueView.as_view(), name="community-queue"),
    path("operations/official-templates/", PlatformOfficialTemplateListView.as_view(), name="official-templates"),
    path("operations/official-templates/<int:pk>/", PlatformOfficialTemplateDetailView.as_view(), name="official-template"),
    path("operations/official-templates/<int:pk>/preview/", PlatformOfficialTemplatePreviewView.as_view(), name="official-template-preview"),
    path("operations/contributions/diffusees/", PlatformCommunityPublicationsView.as_view(), name="community-publications"),
    path("operations/contributions/diffusees/<uuid:pk>/", PlatformCommunityPublicationView.as_view(), name="community-publication"),
    path("operations/contributions/diffusees/<uuid:pk>/preview/", PlatformCommunityPublicationPreviewView.as_view(), name="community-publication-preview"),
    path("operations/contributions/<uuid:pk>/", PlatformCommunityReviewView.as_view(), name="community-review"),
    path("operations/contributions/<uuid:pk>/preview/", PlatformCommunityPreviewView.as_view(), name="community-preview"),
    path("operations/spaces/<uuid:pk>/decide/", PlatformSpaceDecisionView.as_view(), name="space-decision"),
    path("operations/events/<uuid:pk>/decide/", PlatformEventDecisionView.as_view(), name="event-decision"),
    path("system/", PlatformSystemView.as_view(), name="system"),
    path("system/failures/", PlatformSystemFailureRegisterView.as_view(), name="system-failure-register"),
    path("audit/", PlatformAuditView.as_view(), name="audit"),
    path("trust/", PlatformTrustView.as_view(), name="trust"),
    path("trust/<str:case_type>/<uuid:pk>/", PlatformTrustCaseView.as_view(), name="trust-case"),
    path("curation/", PlatformCurationView.as_view(), name="curation"),
    path("curation/new/", PlatformCurationCreateView.as_view(), name="curation-create"),
    path("curation/submissions/<uuid:pk>/", PlatformSubmissionReviewView.as_view(), name="submission-review"),
    path("curation/<uuid:pk>/", PlatformCurationDetailView.as_view(), name="curation-detail"),
    path("curation/<uuid:pk>/sources/<uuid:source_pk>/", PlatformCurationSourceHistoryView.as_view(), name="curation-source-history"),
    path("curation/<uuid:pk>/decide/", PlatformCurationDecisionView.as_view(), name="curation-decision"),
    path("curation/<uuid:pk>/merge/", PlatformOpportunityMergeView.as_view(), name="opportunity-merge"),
    path("subscriptions/", PlatformSubscriptionsView.as_view(), name="subscriptions"),
    path("interoperability/", PlatformInteroperabilityView.as_view(), name="interoperability"),
    path("recognition/", PlatformRecognitionView.as_view(), name="recognition"),
    path("recognition/credit-valuation/", PlatformRecognitionCreditValuationView.as_view(), name="recognition-credit-valuation"),
    path("recognition/rewards/<uuid:pk>/prepare/", PlatformRecognitionRewardPrepareView.as_view(), name="recognition-reward-prepare"),
    path("recognition/definitions/<str:kind>/<uuid:pk>/", PlatformRecognitionAvailabilityView.as_view(), name="recognition-availability"),
    path("recognition/<uuid:pk>/simulation/", PlatformRecognitionSimulationView.as_view(), name="recognition-simulation"),
    path("recognition/<uuid:pk>/prepare/", PlatformRecognitionPrepareView.as_view(), name="recognition-prepare"),
    path("recognition/<uuid:pk>/edit/", PlatformRecognitionEditView.as_view(), name="recognition-edit"),
    path("recognition/<uuid:pk>/rules/<uuid:rule_pk>/remove/", PlatformRecognitionRuleRemovalView.as_view(), name="recognition-rule-remove"),
    path("recognition/<uuid:pk>/rules/<uuid:rule_pk>/copy/", PlatformRecognitionRuleCopyView.as_view(), name="recognition-rule-copy"),
    path("recognition/<uuid:pk>/rules/<uuid:rule_pk>/edit/", PlatformRecognitionEditView.as_view(), name="recognition-rule-edit"),
    path("recognition/<uuid:pk>/<str:action>/", PlatformRecognitionActionView.as_view(), name="recognition-action"),
]
