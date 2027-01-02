"""Template-independent image association management for an Activity."""
from urllib.parse import urlencode
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View

from activities.models import Activity, Occurrence
from authorization.constants import PermissionCode
from authorization.services import can

from .asset_services import create_presentation_asset
from .media_models import PresentationMediaPurpose, PresentationMediaUse
from .media_services import (
    associate_presentation_media, publish_presentation_media, retire_presentation_media,
)


def studio_occurrence(activity, raw_id):
    """Resolve an optional edition/presentation from the exact Activity owner."""
    if not raw_id:
        return None
    try:
        identity = UUID(str(raw_id))
    except (ValueError, TypeError, AttributeError):
        raise Http404 from None
    return get_object_or_404(Occurrence, pk=identity, activity_id=activity.pk)


def media_studio_url(activity, occurrence=None):
    url = reverse("presentations:studio", kwargs={"activity_id": activity.pk})
    return url + "?" + urlencode({"occurrence_id": occurrence.pk}) if occurrence else url


class ActivityMediaAuthorityMixin(LoginRequiredMixin):
    login_url = "core:login"

    def dispatch(self, request, *args, **kwargs):
        self.activity = get_object_or_404(Activity.objects.select_related("space"), pk=kwargs["activity_id"])
        if not can(request.user, PermissionCode.ACTIVITY_MANAGE, activity=self.activity):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class ActivityMediaUploadView(ActivityMediaAuthorityMixin, View):
    def post(self, request, *args, **kwargs):
        occurrence = studio_occurrence(self.activity, request.POST.get("occurrence_id"))
        studio_url = media_studio_url(self.activity, occurrence)
        uploaded = request.FILES.get("image")
        alt_text = (request.POST.get("alt_text") or "").strip()
        if not uploaded or not alt_text:
            messages.error(request, "Une image et sa description accessible sont requises.")
            return redirect(studio_url)
        asset = None
        try:
            asset = create_presentation_asset(
                actor=request.user, uploaded_file=uploaded,
                activity=self.activity, owner_space=self.activity.space,
                protected=True,
            )
            media = associate_presentation_media(
                actor=request.user, activity=self.activity, asset=asset,
                occurrence=occurrence, purpose=PresentationMediaPurpose.RECOGNIZE,
                alt_text=alt_text,
            )
            # The editor makes the publication decision explicitly.
            if request.POST.get("publish") == "1":
                publish_presentation_media(actor=request.user, media_use=media)
                messages.success(request, "Image publiée pour cette possibilité.")
            else:
                messages.success(request, "Image enregistrée en brouillon.")
        except (ValidationError, PermissionDenied) as error:
            messages.error(request, str(error))
        return redirect(studio_url)


class ActivityMediaRetireView(ActivityMediaAuthorityMixin, View):
    def post(self, request, *args, **kwargs):
        media = get_object_or_404(
            PresentationMediaUse, pk=kwargs["use_id"], activity_id=self.activity.pk
        )
        occurrence = studio_occurrence(self.activity, request.POST.get("occurrence_id"))
        if occurrence is not None and media.occurrence_id != occurrence.pk:
            raise Http404
        try:
            retire_presentation_media(actor=request.user, media_use=media)
            messages.success(request, "Image retirée de la présentation publique.")
        except ValidationError as error:
            messages.error(request, str(error))
        return redirect(media_studio_url(self.activity, occurrence))
