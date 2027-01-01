from django.urls import include, path
from .space_occurrence_web import SpaceOccurrenceCollectionWeb, SpaceOccurrenceFormWeb
from .space_activity_draft_web import SpaceActivityDraftWeb
from space_assets.web_views import (
    SpaceDocumentsWebView, SpaceDocumentDetailWebView,
    SpaceDocumentUploadWebView, SpaceDocumentVersionWebView,
    SpaceDocumentArchiveWebView, SpaceDocumentDownloadWebView,
    SpaceDocumentShareWebView, SpaceDocumentShareRevokeWebView,
    SpaceDocumentReuseWebView,
    SpaceDocumentUpdateWebView, SpaceDocumentPreviewWebView,
)
from payments.space_obligation_views import SpacePayerObligationWebView

from transport.console_views import (
    TransportConsoleCreateDepartureView,
    TransportConsoleCreateRouteView,
    TransportConsoleCreateVehicleView,
    TransportConsoleDepartureDetailView,
    TransportConsoleRouteDetailView,
    TransportConsoleView,
)

from .console_access import SpaceConsoleAccessView, SpaceConsoleGrantAccessView
from .console_scanner import SpaceActivityScannerAPIView, SpaceActivityScannerView
from .console_services import SpaceConsoleServicesView
from .console_subscription import (
    SpaceCoverageDecisionView,
    SpaceAddonRemovePreviewView,
    SpaceAddonRemoveView,
    SpaceConsoleSubscriptionView,
    SpaceSubscriptionBillingView,
    SpaceSubscriptionHistoryView,
    SpaceSubscriptionChangeView,
    SpaceSubscriptionPreviewView,
    SpaceTransitionCancelView,
    SpaceTransitionCompleteView,
)
from .console_t21_views import (
    SpaceConsoleAnalyticsView,
    SpaceConsoleAutomationView,
    SpaceConsoleOperationsView,
    SpaceConsolePaymentsView,
)
from .console_team import SpaceConsoleTeamView
from .console_w7_views import SpaceConsoleCapabilityHubView, SpaceConsoleFundingView
from .console_views import (
    SpaceAccessRevokeView,
    SpaceConsoleActivitiesView,
    SpaceConsoleActivityDetailView,
    SpaceConsoleAudiencesView,
    SpaceConsoleControlView,
    SpaceConsoleCreateEventView,
    SpaceConsoleCRMView,
    SpaceConsoleGroupsView,
    SpaceConsoleOffersView,
    SpaceConsoleOrdersView,
    SpaceConsoleOverviewView,
    SpaceConsolePlacesView,
    SpaceConsolePromotionsView,
    SpaceConsoleRequestsView,
    SpaceConsoleArchiveView,
    SpaceConsoleRestoreView,
    SpaceConsoleSettingsView,
    SpaceRequestApproveView,
    SpaceRequestRejectView,
)
from core.appuis_web import AppuisWebView
from core.appuis_credits_web import AppuisCreditsWebView
from .space_web_views import (
    SpaceDiscoverView,
    SpaceInteroperabilityView,
    SpaceNowView,
    SpacePilotView,
    SpaceRelationshipsView,
    SpaceUsView,
)
from .space_work_web import SpaceWorkCollectionView, SpaceWorkView
from .space_work_g1_web import SpaceWorkG1DepthView
from .space_work_g2_web import SpaceWorkG2DepthView
from .space_work_g3_web import SpaceWorkG3DepthView
from .space_work_g4_web import SpaceWorkG4DepthView
from .space_work_g3_offer_web import SpaceWorkG3OfferView
from .space_work_g3_departure_web import SpaceWorkG3DepartureOperationsView
from .space_work_g2_create_web import SpaceWorkG2CreateView
from .space_retrieval_web import SpaceHistoryWebView, SpaceSearchWebView
from .space_retrieval_detail_web import (
    SpaceRetrievalActivityDetailView,
    SpaceRetrievalOccurrenceDetailView,
    SpaceRetrievalOrderDetailView,
)
from .space_beneficiary_web import SpaceBeneficiaryJourneyWebView
from .space_ws5_web import (
    SpaceMarkWS5View,
    SpaceOccurrenceDayOfView,
    SpaceOccurrenceDepthView,
    SpaceOccurrenceLiveView,
    SpaceOccurrenceScannerActionView,
    SpaceOccurrenceScannerView,
)
from .team_views import (
    OrganizationMemberCreateView,
    OrganizationMemberDeactivateView,
    SpaceConsoleMemberResponsibilitiesView,
    SpaceTeamAddMemberView,
    SpaceTeamArchiveView,
    SpaceTeamCreateView,
    SpaceTeamRemoveMemberView,
    SpaceTeamRenameView,
)
from .views import FollowingListView, OrganizationCreateView, OrganizationListView, OrganizationUpdateView

app_name = "organizations"

urlpatterns = [
    path("", OrganizationListView.as_view(), name="list"),
    path("following/", FollowingListView.as_view(), name="following"),
    path("new/", OrganizationCreateView.as_view(), name="create"),
    path("<slug:slug>/", SpaceNowView.as_view(), name="console-entry"),
    path("<slug:slug>/discover/", SpaceDiscoverView.as_view(), name="space-discover"),
    path("<slug:slug>/us/documents/", SpaceDocumentsWebView.as_view(), name="space-documents"),
    path("<slug:slug>/us/documents/add/", SpaceDocumentUploadWebView.as_view(), name="space-document-upload"),
    path("<slug:slug>/us/documents/<uuid:document_id>/", SpaceDocumentDetailWebView.as_view(), name="space-document-detail"),
    path("<slug:slug>/us/documents/<uuid:document_id>/versions/", SpaceDocumentVersionWebView.as_view(), name="space-document-version"),
    path("<slug:slug>/us/documents/<uuid:document_id>/edit/", SpaceDocumentUpdateWebView.as_view(), name="space-document-update"),
    path("<slug:slug>/us/documents/<uuid:document_id>/archive/", SpaceDocumentArchiveWebView.as_view(), name="space-document-archive"),
    path("<slug:slug>/us/documents/<uuid:document_id>/share/", SpaceDocumentShareWebView.as_view(), name="space-document-share"),
    path("<slug:slug>/us/documents/<uuid:document_id>/reuse/", SpaceDocumentReuseWebView.as_view(), name="space-document-reuse"),
    path("<slug:slug>/us/documents/shares/<uuid:delivery_id>/revoke/", SpaceDocumentShareRevokeWebView.as_view(), name="space-document-share-revoke"),
    path("<slug:slug>/us/documents/versions/<uuid:version_id>/download/", SpaceDocumentDownloadWebView.as_view(), name="space-document-download"),
    path("<slug:slug>/us/documents/versions/<uuid:version_id>/preview/", SpaceDocumentPreviewWebView.as_view(), name="space-document-preview"),
    path("<slug:slug>/payment-obligations/<uuid:obligation_id>/", SpacePayerObligationWebView.as_view(), name="space-payment-obligation"),
    path("<slug:slug>/beneficiary/journeys/<uuid:journey_id>/", SpaceBeneficiaryJourneyWebView.as_view(), name="space-beneficiary-journey"),
    path("<slug:slug>/mark/", SpaceMarkWS5View.as_view(), name="space-mark"),
    path("<slug:slug>/occurrences/<uuid:occurrence_id>/day-of/", SpaceOccurrenceDayOfView.as_view(), name="space-occurrence-day-of"),
    path("<slug:slug>/occurrences/<uuid:occurrence_id>/live/", SpaceOccurrenceLiveView.as_view(), name="space-occurrence-live"),
    path("<slug:slug>/occurrences/<uuid:occurrence_id>/depth/<str:kind>/", SpaceOccurrenceDepthView.as_view(), name="space-occurrence-depth"),
    path("<slug:slug>/occurrences/<uuid:occurrence_id>/scanner/", SpaceOccurrenceScannerView.as_view(), name="space-occurrence-scanner"),
    path("<slug:slug>/occurrences/<uuid:occurrence_id>/scanner/scan/", SpaceOccurrenceScannerActionView.as_view(), name="space-occurrence-scanner-action"),
    path("<slug:slug>/work/", SpaceWorkView.as_view(), name="space-work"),
    path("<slug:slug>/work/activities/<uuid:activity_id>/draft/", SpaceActivityDraftWeb.as_view(), name="space-work-activity-draft"),
    path("<slug:slug>/work/activities/<uuid:activity_id>/occurrences/", SpaceOccurrenceCollectionWeb.as_view(), name="space-work-occurrences"),
    path("<slug:slug>/work/activities/<uuid:activity_id>/occurrences/new/", SpaceOccurrenceFormWeb.as_view(), name="space-work-occurrence-new"),
    path("<slug:slug>/work/activities/<uuid:activity_id>/occurrences/<uuid:pk>/", SpaceOccurrenceFormWeb.as_view(), name="space-work-occurrence-draft"),
    path(
        "<slug:slug>/work/collection/<str:section>/",
        SpaceWorkCollectionView.as_view(), name="space-work-collection",
    ),
    path(
        "<slug:slug>/work/<str:kind>/<uuid:owner_id>/",
        SpaceWorkG1DepthView.as_view(), name="space-work-depth",
    ),
    path(
        "<slug:slug>/work/g2/<str:kind>/<uuid:owner_id>/",
        SpaceWorkG2DepthView.as_view(), name="space-work-depth-g2",
    ),
    path(
        "<slug:slug>/work/g4/<str:kind>/<uuid:owner_id>/",
        SpaceWorkG4DepthView.as_view(), name="space-work-depth-g4",
    ),
    path(
        "<slug:slug>/work/g3/<str:kind>/<uuid:owner_id>/",
        SpaceWorkG3DepthView.as_view(), name="space-work-depth-g3",
    ),
    path(
        "<slug:slug>/work/g3/activities/<uuid:activity_id>/offers/new/",
        SpaceWorkG3OfferView.as_view(), name="space-work-g3-offer-create",
    ),
    path(
        "<slug:slug>/work/g3/offers/<uuid:offer_id>/edit/",
        SpaceWorkG3OfferView.as_view(), name="space-work-g3-offer-edit",
    ),
    path(
        "<slug:slug>/work/g3/departures/<uuid:departure_id>/operations/",
        SpaceWorkG3DepartureOperationsView.as_view(),
        name="space-work-g3-departure-operations",
    ),
    path(
        "<slug:slug>/work/g2/new/",
        SpaceWorkG2CreateView.as_view(), name="space-work-create-g2",
    ),
    path("<slug:slug>/history/", SpaceHistoryWebView.as_view(), name="space-history"),
    path("<slug:slug>/search/", SpaceSearchWebView.as_view(), name="space-search"),
    path("<slug:slug>/retrieval/activities/<uuid:activity_id>/", SpaceRetrievalActivityDetailView.as_view(), name="space-retrieval-activity-detail"),
    path("<slug:slug>/retrieval/occurrences/<uuid:occurrence_id>/", SpaceRetrievalOccurrenceDetailView.as_view(), name="space-retrieval-occurrence-detail"),
    path("<slug:slug>/retrieval/orders/<uuid:order_id>/", SpaceRetrievalOrderDetailView.as_view(), name="space-retrieval-order-detail"),
    path("<slug:slug>/us/", SpaceUsView.as_view(), name="space-us"),
    path("<slug:slug>/us/appuis/", AppuisWebView.as_view(), name="space-us-appuis"),
    path("<slug:slug>/us/appuis/utiliser/", AppuisCreditsWebView.as_view(), name="space-us-appuis-use"),
    path("<slug:slug>/us/connections/", SpaceInteroperabilityView.as_view(), name="space-interoperability"),
    path("<slug:slug>/relationships/", SpaceRelationshipsView.as_view(), name="space-relationships"),
    path("<slug:slug>/pilot/", SpacePilotView.as_view(), name="space-pilot"),
    path("<slug:slug>/overview/", SpaceConsoleOverviewView.as_view(), name="console-overview"),
    path("<slug:slug>/activities/", SpaceConsoleActivitiesView.as_view(), name="console-activities"),
    path("<slug:slug>/activities/new/event/", SpaceConsoleCreateEventView.as_view(), name="console-create-event"),
    path("<slug:slug>/activities/<uuid:activity_id>/", SpaceConsoleActivityDetailView.as_view(), name="console-activity-detail"),
    path("<slug:slug>/services/", SpaceConsoleServicesView.as_view(), name="console-services"),
    path("<slug:slug>/transport/", TransportConsoleView.as_view(), name="console-transport"),
    path("<slug:slug>/transport/routes/new/", TransportConsoleCreateRouteView.as_view(), name="console-transport-route-create"),
    path("<slug:slug>/transport/routes/<uuid:route_id>/", TransportConsoleRouteDetailView.as_view(), name="console-transport-route-detail"),
    path("<slug:slug>/transport/vehicles/new/", TransportConsoleCreateVehicleView.as_view(), name="console-transport-vehicle-create"),
    path("<slug:slug>/transport/departures/new/", TransportConsoleCreateDepartureView.as_view(), name="console-transport-departure-create"),
    path("<slug:slug>/transport/departures/<uuid:departure_id>/", TransportConsoleDepartureDetailView.as_view(), name="console-transport-departure-detail"),
    path("<slug:slug>/requests/", SpaceConsoleRequestsView.as_view(), name="console-requests"),
    path("<slug:slug>/requests/<uuid:request_id>/approve/", SpaceRequestApproveView.as_view(), name="console-request-approve"),
    path("<slug:slug>/requests/<uuid:request_id>/reject/", SpaceRequestRejectView.as_view(), name="console-request-reject"),
    path("<slug:slug>/access/", SpaceConsoleAccessView.as_view(), name="console-access"),
    path("<slug:slug>/access/grant/", SpaceConsoleGrantAccessView.as_view(), name="console-access-grant"),
    path("<slug:slug>/access/<uuid:access_id>/revoke/", SpaceAccessRevokeView.as_view(), name="console-access-revoke"),
    path("<slug:slug>/offers/", SpaceConsoleOffersView.as_view(), name="console-offers"),
    path("<slug:slug>/orders/", SpaceConsoleOrdersView.as_view(), name="console-orders"),
    path("<slug:slug>/payments/", SpaceConsolePaymentsView.as_view(), name="console-payments"),
    path("<slug:slug>/groups/", SpaceConsoleGroupsView.as_view(), name="console-groups"),
    path("<slug:slug>/crm/", SpaceConsoleCRMView.as_view(), name="console-crm"),
    path("<slug:slug>/audiences/", SpaceConsoleAudiencesView.as_view(), name="console-audiences"),
    path("<slug:slug>/promotions/", SpaceConsolePromotionsView.as_view(), name="console-promotions"),
    path("<slug:slug>/funding/", SpaceConsoleFundingView.as_view(), name="console-funding"),
    path(
        "<slug:slug>/partners/",
        SpaceConsoleCapabilityHubView.as_view(
            module_key="partners",
            page_title="Partenaires",
            destination_name="partners:organization",
            description="Partenaires, campagnes, codes d’attribution et opérations financières selon votre Mandat.",
        ),
        name="console-partners",
    ),
    path(
        "<slug:slug>/growth/",
        SpaceConsoleCapabilityHubView.as_view(
            module_key="growth",
            page_title="Acquisition",
            destination_name="growth:organization",
            description="Comprendre comment les personnes trouvent cet Espace, ce qui convertit et les retours qui demandent une action.",
        ),
        name="console-growth",
    ),
    path(
        "<slug:slug>/loyalty/",
        SpaceConsoleCapabilityHubView.as_view(
            module_key="loyalty",
            page_title="Fidélité",
            destination_name="loyalty:workspace",
            description="Programme, niveaux, avantages et relations de fidélité gérés par cet Espace.",
        ),
        name="console-loyalty",
    ),
    path(
        "<slug:slug>/recognition/",
        SpaceConsoleCapabilityHubView.as_view(
            module_key="recognition",
            page_title="Reconnaissance",
            destination_name="recognition:space-dashboard",
            destination_scope="space_id",
            description="Crédits, accomplissements, avantages et demandes de reconnaissance propres à cet Espace.",
        ),
        name="console-recognition",
    ),
    path(
        "<slug:slug>/trust/",
        SpaceConsoleCapabilityHubView.as_view(
            module_key="trust",
            page_title="Confiance",
            destination_name="trust:space-console",
            description="Vérification, qualité opérationnelle et éléments de confiance propres à cet Espace.",
        ),
        name="console-trust",
    ),
    path("<slug:slug>/places/", SpaceConsolePlacesView.as_view(), name="console-places"),
    path("<slug:slug>/control/", SpaceConsoleControlView.as_view(), name="console-control"),
    path("<slug:slug>/control/<uuid:activity_id>/", SpaceActivityScannerView.as_view(), name="console-control-activity"),
    path("<slug:slug>/control/<uuid:activity_id>/scan/", SpaceActivityScannerAPIView.as_view(), name="console-control-activity-scan"),
    path("<slug:slug>/operations/", SpaceConsoleOperationsView.as_view(), name="console-operations"),
    path("<slug:slug>/analytics/", SpaceConsoleAnalyticsView.as_view(), name="console-analytics"),
    path("<slug:slug>/automation/", SpaceConsoleAutomationView.as_view(), name="console-automation"),
    path("<slug:slug>/subscription/", SpaceConsoleSubscriptionView.as_view(), name="console-subscription"),
    path("<slug:slug>/subscription/billing/", SpaceSubscriptionBillingView.as_view(), name="console-subscription-billing"),
    path("<slug:slug>/subscription/coverages/allocations/<uuid:allocation_id>/", SpaceCoverageDecisionView.as_view(), name="console-coverage-decision"),
    path("<slug:slug>/subscription/history/", SpaceSubscriptionHistoryView.as_view(), name="console-subscription-history"),
    path("<slug:slug>/subscription/preview/<uuid:plan_version_id>/", SpaceSubscriptionPreviewView.as_view(), name="console-subscription-preview"),
    path("<slug:slug>/subscription/change/<uuid:plan_version_id>/", SpaceSubscriptionChangeView.as_view(), name="console-subscription-change"),
    path("<slug:slug>/subscription/addon/<uuid:item_id>/remove/preview/", SpaceAddonRemovePreviewView.as_view(), name="console-subscription-addon-remove-preview"),
    path("<slug:slug>/subscription/addon/<uuid:item_id>/remove/", SpaceAddonRemoveView.as_view(), name="console-subscription-addon-remove"),
    path("<slug:slug>/subscription/transition/<uuid:transition_id>/cancel/", SpaceTransitionCancelView.as_view(), name="console-subscription-transition-cancel"),
    path("<slug:slug>/subscription/transition/<uuid:transition_id>/complete/", SpaceTransitionCompleteView.as_view(), name="console-subscription-transition-complete"),
    path("<slug:slug>/team/", SpaceConsoleTeamView.as_view(), name="console-team"),
    path("<slug:slug>/team/add/", OrganizationMemberCreateView.as_view(), name="team-member-create"),
    path("<slug:slug>/team/new/", SpaceTeamCreateView.as_view(), name="team-create"),
    path("<slug:slug>/team/<uuid:team_id>/rename/", SpaceTeamRenameView.as_view(), name="team-rename"),
    path("<slug:slug>/team/<uuid:team_id>/archive/", SpaceTeamArchiveView.as_view(), name="team-archive"),
    path("<slug:slug>/team/<uuid:team_id>/members/add/", SpaceTeamAddMemberView.as_view(), name="team-add-member"),
    path("<slug:slug>/team/<uuid:team_id>/members/<uuid:membership_id>/remove/", SpaceTeamRemoveMemberView.as_view(), name="team-remove-member"),
    path("<slug:slug>/team/<uuid:membership_id>/responsibilities/", SpaceConsoleMemberResponsibilitiesView.as_view(), name="member-responsibilities"),
    path("<slug:slug>/team/<uuid:pk>/deactivate/", OrganizationMemberDeactivateView.as_view(), name="member-deactivate"),
    path("<slug:slug>/settings/", SpaceConsoleSettingsView.as_view(), name="console-settings"),
    path("<slug:slug>/settings/archive/", SpaceConsoleArchiveView.as_view(), name="console-archive"),
    path("<slug:slug>/settings/restore/", SpaceConsoleRestoreView.as_view(), name="console-restore"),
    path("<slug:slug>/settings/edit/", OrganizationUpdateView.as_view(), name="edit"),
    path("", include("geography.urls")),
]