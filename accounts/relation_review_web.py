"""Reviewer work surface: exact-purpose mandate, no general Trust queue."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache

from core.web_throttling import allow_web_request, client_rate_identity, value_rate_identity
from .merge_relation_review import (
    MAX_REVIEWS, can_review_account_relation, record_relation_decision, reviewer_relation_review,
)
from .models import AccountMergeRelationReview, AccountMergeStatus


@method_decorator(never_cache, name="dispatch")
class AccountRelationReviewView(LoginRequiredMixin, View):
    login_url = "core:login"
    template_name = "accounts/relation_review.html"

    def _require(self, request):
        if not can_review_account_relation(request.user):
            raise PermissionDenied

    def get(self, request, review_id=None):
        self._require(request)
        if review_id is not None:
            review = reviewer_relation_review(actor=request.user, review_id=review_id)
            return render(request, self.template_name, {"review": review})
        ids = list(AccountMergeRelationReview.objects.filter(
            reviewer=request.user, request__status=AccountMergeStatus.OPEN,
            request__expires_at__gt=timezone.now(),
        ).order_by("-created_at").values_list("pk", flat=True)[:MAX_REVIEWS + 1])
        entries = []
        # Do not expose assignment, participant or scope details before approval.
        if len(ids) <= MAX_REVIEWS:
            for pk in ids:
                try:
                    reviewer_relation_review(actor=request.user, review_id=pk)
                except (PermissionDenied, ValidationError):
                    continue
                entries.append(pk)
        return render(request, self.template_name, {"entries": entries, "incomplete": len(ids) > MAX_REVIEWS})

    def post(self, request, review_id):
        self._require(request)
        if request.POST.get("profile") != str(request.user.pk):
            raise PermissionDenied
        if not allow_web_request(request, scope="account-relation-review-decision", limit=60,
            window_seconds=60, identities=[client_rate_identity(request), value_rate_identity("user", str(request.user.pk))]):
            return render(request, self.template_name, {"error": "Veuillez réessayer plus tard."}, status=429)
        try:
            record_relation_decision(actor=request.user, review_id=review_id,
                revision=request.POST.get("revision"), disposition=request.POST.get("disposition"))
        except ValidationError as exc:
            return render(request, self.template_name, {"error": exc.messages[0]}, status=400)
        messages.success(request, "Décision enregistrée pour cet examen. Aucun droit ni compte n’a été modifié.")
        return redirect(reverse("account:relation-review", kwargs={"review_id": review_id}))
