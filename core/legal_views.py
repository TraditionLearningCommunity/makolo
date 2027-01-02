from django.conf import settings
from django.views.generic import TemplateView


class LegalPageView(TemplateView):
    """Public information only; account mutations remain in Accounts."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["legal_operator"] = settings.MAKOLO_LEGAL_OPERATOR
        context["privacy_contact_email"] = settings.MAKOLO_PRIVACY_CONTACT_EMAIL
        return context


class PrivacyView(LegalPageView):
    template_name = "legal/privacy.html"


class TermsView(LegalPageView):
    template_name = "legal/terms.html"


class AccountDeletionInfoView(LegalPageView):
    template_name = "legal/account_deletion.html"
