from types import SimpleNamespace
from uuid import UUID

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.http import HttpResponseBadRequest
from django.urls import NoReverseMatch, reverse
from django.utils.dateparse import parse_datetime
from django.utils.formats import date_format
from django.utils import timezone
from django.views.generic import TemplateView

from core.api.personal_projections import build_personal_now_projection, now_continuation_offset
from core.api.now_acquisition import NowTraversalChanged, now_title_query, now_category


def _deadline_label(timing):
    state = (timing or {}).get("deadline_state")
    return {
        "overdue": "Échéance dépassée",
        "due_today": "Aujourd’hui",
    }.get(state, "")


def _display_value(value, *keys):
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    for key in keys:
        candidate = value.get(key)
        if isinstance(candidate, str):
            return candidate
    return ""


def _handoff_url(item):
    links = item.get("links") or {}
    direct = links.get("web") or links.get("detail")
    if direct:
        return direct
    for handoff in item.get("handoffs") or ():
        handoff_links = handoff.get("links") or {}
        target = (
            handoff.get("url")
            or handoff_links.get("web")
            or handoff_links.get("detail")
        )
        if target:
            return target
    return None


def _consequence_text(consequence):
    if isinstance(consequence, dict) and consequence.get("state") == "unknown":
        return ""
    return _display_value(consequence, "effect", "label")


def _now_visible_relations(item):
    """A relation is displayable only with its actual owner-supplied members."""
    response = item.get("response") or {}
    if not (
        _display_value(item.get("why_now"), "meaning")
        and _consequence_text(item.get("consequence"))
        and response.get("type")
    ):
        return (), ()
    members = {
        member["id"]: member
        for member in (item.get("relation_members") or ())
        if isinstance(member, dict) and isinstance(member.get("id"), str)
    }
    linked = set()
    relations = []
    for relation in item.get("relations") or ():
        if not (
            isinstance(relation, dict)
            and isinstance(relation.get("kind"), str)
            and relation["kind"].strip()
            and isinstance(relation.get("member_ids"), (list, tuple))
        ):
            continue
        cited = relation["member_ids"]
        if not all(isinstance(value, str) and value in members for value in cited):
            continue
        if len(set(cited)) < 2:
            continue
        linked.update(cited)
        relations.append(relation)
    return tuple(member for identifier, member in members.items() if identifier in linked), tuple(relations)


def _now_topology(item, *, context="profile"):
    """Select a presentation geometry, never infer missing owner facts."""
    members, relations = _now_visible_relations(item)
    response = item.get("response") or {}
    if members and relations:
        return "composition"
    if any(
        binding.get("presentation_rank") == "primary"
        or binding.get("purpose") in {"understand", "establish", "act"}
        for binding, _ in _now_admitted_media(item, context=context)
    ):
        return "media"
    if any(
        isinstance(action, dict)
        and action.get("capability")
        and action.get("label")
        and action.get("interaction_depth") in {"direct_now", "focused"}
        for action in (item.get("business_actions") or ())
    ):
        return "action"
    if response.get("type") in {"wait", "monitor", "waiting"}:
        return "waiting"
    return "meaning"


def _now_admitted_media(item, *, context="profile"):
    """Bind presentation purpose to an exact authorized first-party resource."""
    from uuid import UUID

    private_prefix = "/api/v1/me/now/media/journey-artifacts/"
    public_prefix = "/presentation/media/uses/"
    result = []
    for binding in item.get("media_bindings") or ():
        if not isinstance(binding, dict) or binding.get("authorized") is not True:
            continue
        ref = binding.get("resource_ref")
        url = binding.get("url")
        if not isinstance(ref, str) or not isinstance(url, str):
            continue
        if not url.startswith("/") or url.startswith("//") or "#" in url:
            continue
        path, separator, query = url.partition("?")
        kind = binding.get("kind")
        if kind not in {"image", "pdf", "document", "audio", "video"}:
            continue
        if ref.startswith("journey_artifact:") and path.startswith(private_prefix):
            if context != "profile":
                continue
            identifier = path[len(private_prefix):].strip("/")
            try:
                UUID(identifier)
            except (ValueError, AttributeError):
                continue
            if path != private_prefix + identifier + "/" or ref != "journey_artifact:" + identifier:
                continue
            if (kind == "document" and (not separator or query != "view=text")) or (
                kind != "document" and separator
            ):
                continue
            original_url = binding.get("download_url")
            if not isinstance(original_url, str) or original_url != path:
                original_url = url
        elif ref.startswith("presentation_media_use:") and path.startswith(public_prefix):
            identifier = ref[len("presentation_media_use:"):]
            try:
                UUID(identifier)
            except (ValueError, AttributeError):
                continue
            if (
                kind != "image"
                or binding.get("purpose") != "recognize"
                or path != public_prefix + identifier + "/file/"
                or separator
            ):
                continue
            original_url = url
        else:
            continue
        result.append((binding, {
            "url": url,
            "download_url": original_url,
            "kind": kind,
            "label": binding.get("label") or "Média associé à la situation",
        }))
    return tuple(result)


def _now_inline_media(item, *, context="profile"):
    """Public view-model contains no extra internal binding payload."""
    return tuple(media for _, media in _now_admitted_media(item, context=context))


def _now_horizon(item):
    value = item.get("horizon")
    human = _display_value(value, "label", "text")
    if human:
        return human
    if not isinstance(value, dict) or value.get("type") != "temporal":
        return ""
    raw = value.get("at")
    if not isinstance(raw, str):
        return ""
    parsed = parse_datetime(raw)
    if parsed is None or timezone.is_naive(parsed):
        return ""
    formatted = date_format(timezone.localtime(parsed), "d/m/Y H:i")
    return (
        f"Échéance dépassée : {formatted}"
        if value.get("state") == "overdue"
        else f"Échéance : {formatted}"
    )


def _now_web_direct_actions(item):
    """Exact bearer/session owner API URLs only, never arbitrary POST links."""
    source = item.get("source") or {}
    owner_kind = source.get("kind")
    if owner_kind not in {"recognition_redemption", "waitlist", "ticket_transfer"}:
        return ()
    try:
        owner_id = UUID(str(source.get("id")))
    except (ValueError, AttributeError, TypeError):
        return ()

    capabilities = {
        "recognition_redemption": {
            "accept": "recognition_api:redemption-decision",
            "decline": "recognition_api:redemption-decision",
        },
        "waitlist": {
            "accept": "ticket-waitlist-accept",
            "leave": "ticket-waitlist-leave",
        },
        "ticket_transfer": {
            "accept": "ticket-transfers-accept",
            "decline": "ticket-transfers-decline",
        },
    }[owner_kind]
    labels = {
        "accept": "Accepter",
        "decline": "Refuser",
        "leave": "Laisser passer",
    }
    forms = []
    for action in item.get("business_actions") or ():
        if not isinstance(action, dict):
            continue
        capability = action.get("capability")
        if (
            capability not in capabilities
            or action.get("interaction_depth") != "direct_now"
            or action.get("confirmation_required") is not True
        ):
            continue
        try:
            name = capabilities[capability]
            if owner_kind == "recognition_redemption":
                expected = reverse(
                    name,
                    kwargs={"redemption_id": owner_id, "decision": capability},
                )
            else:
                expected = reverse(name, kwargs={"pk": owner_id})
        except NoReverseMatch:
            continue
        if action.get("href") != expected:
            continue
        forms.append({
            "url": expected,
            "label": labels[capability],
            "owner_id": str(owner_id),
            "owner_kind": owner_kind,
            "capability": capability,
        })
    return tuple(forms)


def _now_domain_actions(item, url):
    """Navigation to an already authorized owner, not a new mutation."""
    if not url:
        return ()
    result = []
    for action in item.get("business_actions") or ():
        if not isinstance(action, dict):
            continue
        if (
            action.get("interaction_depth") in {"domain_depth", "focused"}
            and action.get("href") == url
            and isinstance(action.get("label"), str)
            and action["label"].strip()
            and action.get("confirmation_required") is False
        ):
            candidate = {"url": url, "label": action["label"]}
            if candidate not in result:
                result.append(candidate)
    return tuple(result)


def _web_now_item(item, *, context="profile"):
    if context not in {"profile", "space"}:
        raise ValueError("Unknown Now presentation context.")
    response = item.get("response") or {}
    media = _now_inline_media(item, context=context)
    members, relations = _now_visible_relations(item)
    url = _handoff_url(item)
    if not isinstance(url, str) or not url.startswith("/") or url.startswith("//"):
        url = None
    if context == "space" and url and url.startswith("/api/v1/me/"):
        url = None
    action_label = response.get("label") or item.get("title") or "Ouvrir"
    if url and response.get("type") in {"wait", "waiting", "monitor", "understand"}:
        # Opening the owner detail is navigation, not the waiting state itself.
        if action_label in (item.get("state_meaning"), item.get("summary")):
            kind = (item.get("source") or {}).get("kind")
            action_label = {
                "journey": "Consulter la démarche",
                "dossier": "Consulter le dossier",
                "payment_obligation": "Consulter le paiement",
                "occurrence": "Consulter l’activité",
                "conversation": "Ouvrir la conversation",
            }.get(kind, "Consulter")
    return SimpleNamespace(
        identity=item.get("id") or item["key"],
        context_label=item.get("human_context") or item.get("title") or "Makolo",
        source_label=item.get("owner_label") or "",
        action_label=action_label,
        summary=item.get("summary") or "",
        state=item.get("state_meaning") or "",
        subject=_display_value(item.get("subject"), "label", "name"),
        delta=_display_value(item.get("delta"), "meaning", "label"),
        exit_condition=_display_value(item.get("exit_condition"), "label", "meaning"),
        knowledge_state=_display_value(item.get("knowledge_context"), "knowledge_state"),
        why_now=_display_value(item.get("why_now"), "meaning"),
        consequence=_consequence_text(item.get("consequence")),
        turn=_display_value(item.get("turn"), "label"),
        response_type=response.get("type") or "",
        url=url,
        status_label="",
        deadline_label=_deadline_label(item.get("timing")),
        priority="",
        actionability=item.get("actionability") or "actionable",
        dimension=item.get("dimension"),
        topology=_now_topology(item, context=context),
        horizon=_now_horizon(item),
        preparation=tuple(x for x in (item.get("makolo_preparation") or ()) if isinstance(x, str) and x.strip()),
        inline_media=media,
        direct_actions=_now_web_direct_actions(item) if context == "profile" else (),
        domain_actions=_now_domain_actions(item, url),
        media_labels=tuple(binding["label"] for binding in media),
        relation_summaries=tuple(
            rel["summary"] for rel in relations
            if isinstance(rel, dict) and isinstance(rel.get("summary"), str) and rel["summary"].strip()
        ),
        relation_members=tuple(
            {
                "label": member["label"],
                "subtext": member.get("subtext") or "",
            }
            for member in members
            if isinstance(member, dict)
            and isinstance(member.get("label"), str)
            and member["label"].strip()
        ),
    )


def _now_web_context(data, *, context="profile"):
    projected = [_web_now_item(item, context=context) for item in data.get("items", [])]
    primary_attention = projected[0] if projected else None
    selection = data.get("selection") or {}
    freshness = data.get("freshness") or {}
    terminal = data.get("terminal") or {}
    continuation = data.get("continuation")
    continuation_state = (
        continuation.get("state") if isinstance(continuation, dict) else None
    )
    traversal = data.get("coverage_scope") or {}
    scope_kind = traversal.get("kind")
    targeted = scope_kind in {"owner_title_search", "owner_category_search"}
    traversal_start = (
        traversal.get("started_at") if targeted or scope_kind == "owner_traversal" else None
    )
    coverage = data.get("coverage_state") or "unknown"
    if targeted and coverage == "complete":
        coverage = "partial"
    if coverage == "complete" and not traversal_start:
        coverage = "unknown"
    if coverage not in {"partial", "complete", "unknown"}:
        coverage = "unknown"
    selection_state = selection.get("state") or "unknown"
    freshness_state = freshness.get("state") or "unknown"
    terminal_state = terminal.get("state") or "unknown"
    is_unavailable = (
        selection_state == "unavailable"
        or freshness_state == "unavailable"
        or terminal_state == "unavailable"
        or selection_state == "unknown"
    )
    is_calm = (
        not targeted
        and data.get("actor_attention_state") == "calm"
        and coverage != "partial"
        and selection_state == "empty"
        and terminal_state == "empty"
        and continuation_state in {None, "end", "END"}
    )
    return SimpleNamespace(
        primary_attention=primary_attention,
        primary_action=None,
        action_items=tuple(projected[1:]),
        page_items=tuple(projected),
        knowledge_items=(),
        upcoming=(),
        all_clear=is_calm,
        is_calm=is_calm,
        is_partial=selection_state == "partial" or freshness_state == "partial",
        is_unavailable=is_unavailable,
        is_stale=freshness_state == "stale",
        terminal_message=terminal.get("message") or "",
        selection_reason=selection.get("reason") or "",
        coverage_state=coverage,
        traversal_start=traversal_start,
        targeted=targeted,
        search_query=traversal.get("query") or "",
        category=traversal.get("category") or "",
        continuation_state=continuation_state,
        continuation_token=(continuation.get("token") if isinstance(continuation, dict) else None),
    )


class MatureParticipantHomeView(LoginRequiredMixin, TemplateView):
    template_name = "core/participant_home.html"
    login_url = "core:login"

    def get_template_names(self):
        if (
            any(key in self.request.GET for key in ("continuation", "q", "category"))
            and self.request.headers.get("X-Requested-With") == "XMLHttpRequest"
        ):
            return ["core/_now_page_fragment.html"]
        return super().get_template_names()

    def get(self, request, *args, **kwargs):
        try:
            self._now_query = now_title_query(request.GET.get("q"))
            self._now_category = now_category(request.GET.get("category"))
            self._now_offset = now_continuation_offset(
                request.GET.get("continuation"),
                profile=request.user, title_query=self._now_query, category=self._now_category,
            )
        except (signing.BadSignature, KeyError, ValueError, TypeError):
            return HttpResponseBadRequest("Suite de résultats indisponible.")
        try:
            response = super().get(request, *args, **kwargs)
        except NowTraversalChanged:
            return HttpResponseBadRequest("Suite de résultats indisponible.")
        response["Cache-Control"] = "private, no-store"
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        observed_at = timezone.now()
        data = build_personal_now_projection(
            self.request.user,
            observed_at=observed_at,
            continuation_offset=getattr(self, "_now_offset", 0),
            title_query=self._now_query, category=self._now_category,
        )
        context["home"] = _now_web_context(data)
        return context
