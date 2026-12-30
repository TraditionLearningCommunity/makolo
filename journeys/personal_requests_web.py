from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView

from .models import RequestStatus
from .personal_requests import personal_received_requests, personal_request_item, personal_request_decide_ids
from .services import decide_personal_received_request


@method_decorator(never_cache, name="dispatch")
class PersonalReceivedRequestListView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "journeys/personal_received_requests.html"

    def get_context_data(self, **kwargs):
        state = self.request.GET.get("state", RequestStatus.PENDING)
        if state not in {"all", *RequestStatus.values}:
            state = RequestStatus.PENDING
        queryset = personal_received_requests(self.request.user)
        if state != "all":
            queryset = queryset.filter(status=state)
        page = Paginator(queryset, 20).get_page(self.request.GET.get("page"))
        decide_ids = personal_request_decide_ids(self.request.user)
        return super().get_context_data(
            items=[personal_request_item(row, decide_ids=decide_ids) for row in page],
            page_obj=page, states=RequestStatus.choices, state=state, **kwargs,
        )


@method_decorator(never_cache, name="dispatch")
class PersonalReceivedRequestView(LoginRequiredMixin, TemplateView):
    login_url = "core:login"
    template_name = "journeys/personal_received_request.html"

    def owner(self):
        return get_object_or_404(personal_received_requests(self.request.user), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            item=personal_request_item(self.owner(), decide_ids=personal_request_decide_ids(self.request.user)),
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        owner = self.owner()
        try:
            decide_personal_received_request(request=owner, actor=request.user, decision=request.POST.get("decision"))
        except PermissionDenied:
            raise
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        else:
            messages.success(request, "Décision enregistrée.")
        return redirect("journeys:personal-request-detail", pk=owner.pk)
