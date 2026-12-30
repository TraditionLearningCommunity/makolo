from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView

from .personal_contexts import personal_scanner_occurrences, personal_scanner_occurrence_items


@method_decorator(never_cache, name="dispatch")
class PersonalScannerOccurrenceListView(LoginRequiredMixin, TemplateView):
    template_name = "scanner/personal_occurrences.html"
    login_url = "core:login"

    def get_context_data(self, **kwargs):
        page = Paginator(personal_scanner_occurrences(self.request.user), 20).get_page(self.request.GET.get("page"))
        return super().get_context_data(
            page_obj=page, items=personal_scanner_occurrence_items(self.request.user, page),
            **kwargs,
        )
