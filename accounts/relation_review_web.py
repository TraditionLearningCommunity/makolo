"""Reviewer work surface: exact-purpose mandate, no general Trust queue."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Exists, OuterRef, Q, Subquery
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
from .models import (
    AccountMergeParticipant, AccountMergeRelationAudienceChoice, AccountMergeRelationReview, AccountMergeStatus,
)


QUEUE_CURSOR_SALT = "makolo.account-relation-review.queue.v1"


def _queue_cursor(actor, page):
    # Contains only the viewer and a server-issued page, never a hidden Review
    # ID, participant, material or decision. It is not authorization.
    return signing.dumps({"actor": str(actor.pk), "page": page}, salt=QUEUE_CURSOR_SALT)


def _queue_page(actor, cursor):
    if not cursor:
        return 1
    if len(cursor) > 512:
        raise ValidationError("Ce parcours a changé. Revenez aux examens.")
    try:
        data = signing.loads(cursor, salt=QUEUE_CURSOR_SALT)
        page = data["page"]
        if data["actor"] != str(actor.pk) or type(page) is not int or page < 1:
            raise ValueError
        return page
    except (signing.BadSignature, KeyError, TypeError, ValueError) as exc:
        raise ValidationError("Ce parcours a changé. Revenez aux examens.") from exc


def _queue_candidates(actor):
    # Cheap necessary conditions only; current scope/fingerprint/permissions
    # remain the exclusive responsibility of reviewer_relation_review.
    latest = AccountMergeRelationReview.objects.filter(request_id=OuterRef("request_id"))
    latest = latest.order_by("-sequence").values("pk")[:1]
    latest_choice = AccountMergeRelationAudienceChoice.objects.filter(
        review_id=OuterRef(OuterRef("pk")), participant_id=OuterRef("pk"),
    ).order_by("-sequence").values("disposition")[:1]
    no_approval = AccountMergeParticipant.objects.filter(request_id=OuterRef("request_id")).annotate(
        current_choice=Subquery(latest_choice),
    ).filter(Q(current_choice__isnull=True) | ~Q(current_choice="approve"))
    return AccountMergeRelationReview.objects.filter(
        reviewer=actor, request__status=AccountMergeStatus.OPEN,
        request__expires_at__gt=timezone.now(), pk=Subquery(latest),
    ).filter(~Exists(no_approval)).order_by("-created_at", "-pk")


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
        try:
            page = _queue_page(request.user, request.GET.get("cursor"))
        except ValidationError as exc:
            return render(request, self.template_name, {"error": exc.messages[0]}, status=400)
        offset = (page - 1) * MAX_REVIEWS
        ids = list(_queue_candidates(request.user).values_list("pk", flat=True)[offset:offset + MAX_REVIEWS + 1])
        entries = []
        # Never present scope information based on the SQL prefilter alone.
        for pk in ids[:MAX_REVIEWS]:
            try:
                reviewer_relation_review(actor=request.user, review_id=pk)
            except (PermissionDenied, ValidationError):
                continue
            entries.append(pk)
        return render(request, self.template_name, {
            "entries": entries,
            "next_cursor": _queue_cursor(request.user, page + 1) if len(ids) > MAX_REVIEWS else None,
            "previous_cursor": _queue_cursor(request.user, page - 1) if page > 1 else None,
        })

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
