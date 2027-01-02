from django.urls import path

from .media_views import serve_attachment, serve_inline_attachment
from .participant_views import (
    ConversationParticipantsWebView, ConversationCollectiveRespondWebView,
    ConversationWithdrawJoinRequestWebView,
)
from .views import (
    ConversationDetailView,
    ConversationOlderTimelineView,
    ConversationInlineFormRespondView,
    ConversationPointHistoryView,
    ConversationPersonalStateWebView,
    ConversationContextOpenView,
    ConversationContextEnsureView,
    ConversationComposeView,
    ConversationMediaWebView,
    ConversationPointMediaWebView,
    ConversationExchangeDepthView,
    ConversationInvitationRespondView,
    ConversationPointPersonalStateWebView,
    ConversationListView,
    ConversationStartWebView,
    ConversationContactRespondWebView,
    PointAcknowledgeView,
    PointExchangeView,
    PointRespondView,
    PointCloseResponsesView,
    PointResolveView,
)


app_name = "conversations"

urlpatterns = [
    path("", ConversationListView.as_view(), name="list"),
    path("start/", ConversationStartWebView.as_view(), name="start"),
    path("contacts/<uuid:contact_pk>/respond/", ConversationContactRespondWebView.as_view(), name="contact-respond"),
    path("by-context/<str:kind>/<str:context_pk>/", ConversationContextOpenView.as_view(), name="by-context"),
    path("<uuid:pk>/", ConversationDetailView.as_view(), name="detail"),
    path("<uuid:pk>/older/", ConversationOlderTimelineView.as_view(), name="timeline-older"),
    path("<uuid:pk>/participants/", ConversationParticipantsWebView.as_view(), name="participants"),
    path("collective-invitations/<uuid:access_pk>/respond/", ConversationCollectiveRespondWebView.as_view(), name="collective-respond"),
    path("join-requests/<uuid:join_request_pk>/withdraw/", ConversationWithdrawJoinRequestWebView.as_view(), name="join-withdraw"),
    path("<uuid:pk>/history/", ConversationPointHistoryView.as_view(), name="history"),
    path("<uuid:pk>/personal-state/", ConversationPersonalStateWebView.as_view(), name="personal-state"),
    path("<uuid:pk>/compose/", ConversationComposeView.as_view(), name="compose"),
    path("<uuid:pk>/media/", ConversationMediaWebView.as_view(), name="media"),
    path("points/<uuid:point_pk>/", ConversationExchangeDepthView.as_view(), name="exchange-detail"),
    path("by-context/<str:kind>/<str:context_pk>/ensure/", ConversationContextEnsureView.as_view(), name="context-ensure"),
    path("invitations/<uuid:invitation_pk>/respond/", ConversationInvitationRespondView.as_view(), name="invitation-respond"),
    path("points/<uuid:point_pk>/respond/", PointRespondView.as_view(), name="point-respond"),
    path("points/<uuid:point_pk>/form/", ConversationInlineFormRespondView.as_view(), name="point-form"),
    path("points/<uuid:point_pk>/close-responses/", PointCloseResponsesView.as_view(), name="point-close-responses"),
    path("points/<uuid:point_pk>/resolve/", PointResolveView.as_view(), name="point-resolve"),
    path("points/<uuid:point_pk>/reply-media/", ConversationPointMediaWebView.as_view(), name="point-reply-media"),
    path("points/<uuid:point_pk>/acknowledge/", PointAcknowledgeView.as_view(), name="point-acknowledge"),
    path("points/<uuid:point_pk>/personal-state/", ConversationPointPersonalStateWebView.as_view(), name="point-personal-state"),
    path("points/<uuid:point_pk>/exchange/", PointExchangeView.as_view(), name="point-exchange"),
    path("attachments/<uuid:attachment_pk>/", serve_attachment, name="attachment"),
    path("attachments/<uuid:attachment_pk>/inline/", serve_inline_attachment, name="attachment-inline"),
]
