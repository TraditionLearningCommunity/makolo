"""Restricted preparation surface, not an account-merge executor."""
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters

from core.web_throttling import (
    RATE_LIMIT_MESSAGE, allow_web_request, client_rate_identity, value_rate_identity,
)

from .device_accounts import remembered_accounts_for_request
from .merge_consents import (
    MAX_PARTICIPANTS, accept_merge_request, create_merge_request,
    withdraw_merge_request,
)
from .merge_preparation import open_merge_requests, participant_preparation_status
from .merge_plan import record_merge_review_checkpoint
from .merge_preparation_ack import own_preparation_review, record_preparation_acknowledgement
from .merge_identity_declarations import own_identity_declaration, record_identity_declaration
from .merge_relation_review import own_relation_review, propose_relation_review, record_relation_audience
from .merge_group_transfer import (
    own_group_transfer_proposals, offered_group_transfers, record_group_transfer_proposal,
    record_group_transfer_acceptance, confirm_group_transmission, own_group_transfer_receipts,
)
from .merge_bookmark_choices import (
    own_bookmark_choices, offered_bookmark_choices, record_bookmark_choice, decide_bookmark_choice,
)
from .merge_identity_evidence import (
    own_identity_evidence, record_identity_evidence_choice, request_own_individual_verification,
)
from .merge_interest_choices import own_private_interest_choices, record_private_interest_choice
from .merge_ownership_handoff import own_ownership_handoff
from .merge_open_to_choices import own_private_open_to_choices, record_private_open_to_choice


@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class AccountMergePreparationView(LoginRequiredMixin, View):
    login_url = "core:login"
    template_name = "accounts/merge_preparation.html"

    def _known_accounts(self, request):
        return {row.user_id: row.user for row in remembered_accounts_for_request(request)}

    def _render(self, request, *, error=None, status=200, review_id=None,
                acknowledgement_request_id=None, acknowledgement=None):
        known = self._known_accounts(request)
        preparations = []
        for row in open_merge_requests(request.user):
            participants = list(row.participants.order_by("user_id").values_list("user_id", flat=True))
            # Never unveil an account merely because its UUID is in a request.
            # The existing account switcher has already established the
            # browser's authorized remembered-account list.
            all_known = set(participants) <= set(known)
            summary = participant_preparation_status(request.user, row)
            private_interests = []
            private_interests_error = None
            private_open_to = []
            private_open_to_error = None
            ownership_handoff = None
            identity_declaration = None
            identity_evidence = None
            identity_evidence_error = None
            relation_review = None
            bookmark_choices = []
            bookmark_offers = []
            bookmark_error = None
            group_proposals = []
            group_offers = []
            group_receipts = []
            group_error = None
            if all_known and summary["all_consents_current"]:
                try:
                    identity_declaration = own_identity_declaration(actor=request.user, request_id=row.pk)
                except ValidationError:
                    pass
                try:
                    identity_evidence = own_identity_evidence(actor=request.user, request_id=row.pk)
                except ValidationError as exc:
                    identity_evidence_error = exc.messages[0]
                try:
                    relation_review = own_relation_review(actor=request.user, request_id=row.pk)
                except ValidationError:
                    pass
                try:
                    if row.target_id == request.user.pk:
                        bookmark_offers = offered_bookmark_choices(actor=request.user, request_id=row.pk)
                    else:
                        bookmark_choices = own_bookmark_choices(actor=request.user, request_id=row.pk)
                except ValidationError as exc:
                    bookmark_error = exc.messages[0]
                try:
                    if row.target_id == request.user.pk:
                        group_offers = offered_group_transfers(actor=request.user, request_id=row.pk)
                    else:
                        group_proposals = own_group_transfer_proposals(actor=request.user, request_id=row.pk)
                    group_receipts = own_group_transfer_receipts(actor=request.user, request_id=row.pk)
                except ValidationError as exc:
                    group_error = exc.messages[0]
            if all_known and summary["all_consents_current"] and row.target_id != request.user.pk:
                try:
                    private_interests = own_private_interest_choices(actor=request.user, request_id=row.pk)
                except ValidationError as exc:
                    private_interests_error = exc.messages[0]
                try:
                    private_open_to = own_private_open_to_choices(actor=request.user, request_id=row.pk)
                except ValidationError as exc:
                    private_open_to_error = exc.messages[0]
                # Separate from the Topics cap and from any owner mutation.
                try:
                    ownership_handoff = own_ownership_handoff(actor=request.user, request_id=row.pk)
                except ValidationError:
                    ownership_handoff = None
            # Historical receipt: same destination and consent/device scope as
            # review POST, never a fresh observation or owner detail.
            review_receipt = None
            review_ack_available = False
            if all_known and summary["all_consents_current"] and row.target_id == request.user.pk:
                review_receipt = row.review_checkpoints.order_by("-sequence").values(
                    "sequence", "created_at",
                ).first()
            if all_known and summary["all_consents_current"]:
                review_ack_available = bool(review_receipt) if row.target_id == request.user.pk else row.review_checkpoints.exists()
            preparations.append({
                **summary,
                "private_interests": private_interests,
                "private_interests_error": private_interests_error,
                "private_open_to": private_open_to,
                "private_open_to_error": private_open_to_error,
                "ownership_handoff": ownership_handoff,
                "identity_declaration": identity_declaration,
                "identity_evidence": identity_evidence,
                "identity_evidence_error": identity_evidence_error,
                "relation_review": relation_review,
                "bookmark_choices": bookmark_choices,
                "bookmark_offers": bookmark_offers,
                "bookmark_error": bookmark_error,
                "group_proposals": group_proposals,
                "group_offers": group_offers,
                "group_receipts": group_receipts,
                "group_error": group_error,
                "known": all_known,
                "reviewed": row.pk == review_id and review_receipt is not None,
                "review_receipt": review_receipt,
                "review_ack_available": review_ack_available,
                "acknowledgement": acknowledgement if row.pk == acknowledgement_request_id and review_ack_available else None,
                "destination": known[row.target_id].username if all_known else None,
                "source_names": [
                    known[value].username for value in participants if value != row.target_id
                ] if all_known else [],
            })
        return render(request, self.template_name, {
            "remembered_sources": [
                user for account_id, user in known.items() if account_id != request.user.pk
            ],
            "preparations": preparations,
            "error": error,
        }, status=status)

    def get(self, request):
        return self._render(request)

    def post(self, request):
        if request.POST.get("profile") != str(request.user.pk):
            raise PermissionDenied("Le profil actif a changé.")
        action = request.POST.get("action")
        if action not in {"create", "consent", "withdraw", "review", "interest-choice", "open-to-choice", "identity-declaration", "identity-evidence", "identity-individual-request", "relation-propose", "relation-audience", "bookmark-choice", "bookmark-decision", "group-transfer-proposal", "group-transfer-acceptance", "group-transfer-confirm", "review-ack-preview", "review-ack-choice"}:
            return self._render(request, error="Action indisponible.", status=400)
        # The password attempt budget must not prevent a participant from
        # stopping a preparation (including on a shared connection).
        withdrawal = action == "withdraw"
        # Recording a bounded proposal does not check a password. Keep this
        # budget distinct from authentication attempts so a source can decide
        # individually for several interests without weakening password limits.
        interest_choice = action in {"interest-choice", "open-to-choice", "identity-declaration", "identity-evidence", "identity-individual-request", "relation-propose", "relation-audience", "bookmark-choice", "bookmark-decision", "group-transfer-proposal", "group-transfer-acceptance", "group-transfer-confirm"}
        ack_action = action in {"review-ack-preview", "review-ack-choice"}
        identities = [value_rate_identity("user", str(request.user.pk))]
        if not withdrawal:
            identities.append(client_rate_identity(request))
        if not allow_web_request(
            request,
            scope=("account-merge-withdraw-web" if withdrawal else
                   "account-merge-interest-choice" if interest_choice else
                   "account-merge-preparation-ack" if ack_action else "account-merge-preparation"),
            limit=20 if withdrawal else 60 if interest_choice else 10,
            window_seconds=60 if interest_choice else 3600, identities=identities,
        ):
            return self._render(request, error=RATE_LIMIT_MESSAGE, status=429)

        known = self._known_accounts(request)
        password = request.POST.get("password", "")
        try:
            if action in {"create", "consent"} and (not password or len(password) > 4096):
                raise ValidationError("Confirmez le mot de passe actuel de votre compte.")
            if action == "create":
                sources = request.POST.getlist("source")
                if not 1 <= len(sources) < MAX_PARTICIPANTS:
                    raise ValidationError("Sélectionnez de un à neuf autres comptes.")
                ids = [UUID(value) for value in sources]
                if request.user.pk not in known or not set(ids) <= set(known):
                    raise PermissionDenied
                create_merge_request(actor=request.user, source_user_ids=ids, password=password)
                messages.success(request, "Préparation ouverte. Chaque compte doit confirmer.")
            else:
                request_id = UUID(request.POST.get("request_id", ""))
                row = open_merge_requests(request.user).filter(pk=request_id).first()
                if row is None:
                    raise PermissionDenied
                if action == "consent":
                    ids = set(row.participants.values_list("user_id", flat=True))
                    if not ids <= set(known):
                        raise ValidationError("Retrouvez les comptes concernés sur cet appareil avant de confirmer.")
                    accept_merge_request(actor=request.user, request_id=request_id, password=password)
                    messages.success(request, "Consentement à la préparation enregistré.")
                elif action == "interest-choice":
                    if row.target_id == request.user.pk or not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    record_private_interest_choice(
                        actor=request.user, request_id=request_id,
                        interest_id=request.POST.get("interest_id"),
                        revision=request.POST.get("revision"),
                        disposition=request.POST.get("disposition"),
                    )
                    messages.success(request, "Votre proposition est enregistrée. Aucun intérêt n'a été transféré.")
                elif action == "open-to-choice":
                    if row.target_id == request.user.pk or not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    record_private_open_to_choice(
                        actor=request.user, request_id=request_id,
                        open_to_id=request.POST.get("open_to_id"),
                        revision=request.POST.get("revision"),
                        disposition=request.POST.get("disposition"),
                    )
                    messages.success(request, "Votre proposition est enregistrée. Aucune disponibilité n’a été transférée.")
                elif action == "identity-declaration":
                    if not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    record_identity_declaration(
                        actor=request.user, request_id=request_id, revision=request.POST.get("revision"),
                        disposition=request.POST.get("disposition"),
                    )
                    messages.success(request, "Votre déclaration est enregistrée. Aucun droit ni compte n’a été modifié.")
                elif action in {"identity-evidence", "identity-individual-request"}:
                    if not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    if action == "identity-individual-request":
                        request_own_individual_verification(actor=request.user, request_id=request_id,
                                                            revision=request.POST.get("revision"))
                        messages.success(request, "Votre demande de vérification individuelle est enregistrée auprès de Trust.")
                    else:
                        record_identity_evidence_choice(actor=request.user, request_id=request_id,
                            claim_id=request.POST.get("claim_id"), revision=request.POST.get("revision"),
                            disposition=request.POST.get("disposition"))
                        messages.success(request, "Votre choix est enregistré. Aucun document ni droit n’a été partagé.")
                elif action in {"relation-propose", "relation-audience"}:
                    if not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    if action == "relation-propose":
                        propose_relation_review(actor=request.user, request_id=request_id,
                            reviewer_id=request.POST.get("reviewer_id"), revision=request.POST.get("revision"))
                        messages.success(request, "Validateur proposé. Aucun élément n’a été partagé.")
                    else:
                        record_relation_audience(actor=request.user, request_id=request_id,
                            review_id=request.POST.get("review_id"), revision=request.POST.get("revision"),
                            disposition=request.POST.get("disposition"))
                        messages.success(request, "Votre choix d’audience est enregistré.")
                elif action in {"bookmark-choice", "bookmark-decision"}:
                    if not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    if action == "bookmark-choice":
                        record_bookmark_choice(actor=request.user, request_id=request_id, kind=request.POST.get("kind"),
                            bookmark_id=request.POST.get("bookmark_id"), revision=request.POST.get("revision"),
                            disposition=request.POST.get("disposition"))
                        messages.success(request, "Votre proposition est enregistrée. Aucun favori n’a été transféré.")
                    else:
                        decision = decide_bookmark_choice(actor=request.user, request_id=request_id,
                            proposal_id=request.POST.get("proposal_id"), revision=request.POST.get("revision"),
                            disposition=request.POST.get("disposition"))
                        if decision.disposition in {"saved", "kept"}:
                            messages.success(request, "La référence est enregistrée dans vos favoris. Le favori d’origine reste inchangé.")
                        else:
                            messages.success(request, "Vous avez choisi de ne pas enregistrer cette référence.")
                elif action in {"group-transfer-proposal", "group-transfer-acceptance", "group-transfer-confirm"}:
                    if not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    if action == "group-transfer-proposal":
                        record_group_transfer_proposal(actor=request.user, request_id=request_id,
                            group_id=request.POST.get("group_id"), revision=request.POST.get("revision"),
                            disposition=request.POST.get("disposition"))
                        messages.success(request, "Votre proposition de transmission est enregistrée. Aucun mandat n’a changé.")
                    elif action == "group-transfer-acceptance":
                        record_group_transfer_acceptance(actor=request.user, request_id=request_id,
                            proposal_id=request.POST.get("proposal_id"), revision=request.POST.get("revision"),
                            disposition=request.POST.get("disposition"))
                        messages.success(request, "Votre décision sur cette proposition est enregistrée. Aucun mandat n’a changé.")
                    else:
                        confirm_group_transmission(actor=request.user, request_id=request_id,
                            proposal_id=request.POST.get("proposal_id"), revision=request.POST.get("revision"))
                        messages.success(request, "La transmission ordinaire du Groupe est enregistrée. Les comptes ne sont pas fusionnés.")
                elif action in {"review-ack-preview", "review-ack-choice"}:
                    if not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    if action == "review-ack-preview":
                        acknowledgement = own_preparation_review(actor=request.user, request_id=request_id)
                        return self._render(request, acknowledgement_request_id=row.pk, acknowledgement=acknowledgement)
                    record_preparation_acknowledgement(actor=request.user, request_id=request_id,
                        revision=request.POST.get("revision"), disposition=request.POST.get("disposition"))
                    messages.success(request, "Votre prise de connaissance de la préparation est enregistrée. Ce n’est pas une confirmation de fusion.")
                elif action == "review":
                    # Do not expose private cross-owner diagnostics, even to a
                    # participant. The destination may request a fresh,
                    # advisory review only with the remembered scope.
                    if row.target_id != request.user.pk or not set(row.participants.values_list("user_id", flat=True)) <= set(known):
                        raise PermissionDenied
                    record_merge_review_checkpoint(actor=request.user, request_id=row.pk)
                    return self._render(request, review_id=row.pk)
                else:
                    withdraw_merge_request(actor=request.user, request_id=request_id)
                    messages.success(request, "Préparation arrêtée.")
        except ValueError:
            return self._render(request, error="Référence invalide.", status=400)
        except ValidationError as exc:
            return self._render(request, error=exc.messages[0], status=400)
        return redirect("account:merge-preparation")
