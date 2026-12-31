from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import TemplateView

from .offer_authoring import OfferOwnerForm, initial_offer
from .personal_offer_authoring import personal_offer_scope, personal_offer_rows, write_personal_offer


class PersonalOfferContextMixin(LoginRequiredMixin):
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.activity, self.offer = personal_offer_scope(
                actor=request.user, activity_id=kwargs["activity_id"], offer_id=kwargs.get("offer_id"),
            )
        response = super().dispatch(request, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class PersonalOfferListView(PersonalOfferContextMixin, TemplateView):
    template_name = "commerce/personal_offer_list.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            activity=self.activity,
            page_obj=Paginator(personal_offer_rows(self.activity), 20).get_page(self.request.GET.get("page")),
            **kwargs,
        )


class PersonalOfferFormView(PersonalOfferContextMixin, TemplateView):
    template_name = "commerce/personal_offer_form.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            offer_activity=self.activity, offer_owner=self.offer,
            offer_back_url=reverse("activities:personal-offers", kwargs={"activity_id": self.activity.pk}),
            offer_title="Modifier le tarif" if self.offer else "Nouveau tarif",
            offer_form=kwargs.pop("offer_form", None) or OfferOwnerForm(initial=initial_offer(self.offer), draft_only=True),
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        form = OfferOwnerForm(request.POST, draft_only=True)
        if set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"}:
            raise PermissionDenied("Le contexte de cette offre est fixé par le serveur.")
        if form.is_valid():
            try:
                offer = write_personal_offer(
                    actor=request.user, activity_id=self.activity.pk,
                    offer_id=kwargs.get("offer_id"), cleaned=form.cleaned_data,
                )
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))
            else:
                messages.success(request, "Tarif enregistré en brouillon.")
                return redirect("activities:personal-offer-draft", activity_id=self.activity.pk, offer_id=offer.pk)
        return self.render_to_response(self.get_context_data(offer_form=form))
