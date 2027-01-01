from __future__ import annotations

from analytics_app.services import build_portfolio_analytics, build_space_activity_analytics
from authorization.constants import PermissionCode
from authorization.selectors import has_direct_space_permission

from .workspace_projection import build_space_workspace
from .space_work_projection import space_activity_work_inspection_sections


def _metric(key, value, *, unit="count", period=None):
    return {
        "key": key,
        "state": "known",
        "value": value,
        "unit": unit,
        "period": period,
    }


def _waiting_contributors(analytics, *, profile, space, waiting):
    """Decompose exactly the same owner observation; no second waitlist query."""
    cards = analytics.get("event_cards")
    if not isinstance(cards, list) or len(cards) > 40:
        return {"state": "unavailable", "items": []}
    rows = []
    seen = set()
    consistent = len(cards) == analytics.get("events_count") and len(cards) <= 40
    for card in cards:
        if not isinstance(card, dict):
            consistent = False
            continue
        event = card.get("event")
        quantity = card.get("waitlist_waiting")
        if (event is None or type(quantity) is not int or quantity < 0
                or event.activity.space_id != space.pk or event.pk in seen):
            consistent = False
            continue
        seen.add(event.pk)
        if quantity:
            rows.append((event, quantity))
    subtotal = sum(quantity for _, quantity in rows)
    if subtotal > waiting or not rows:
        return {"state": "unavailable", "items": []}
    work_sections = space_activity_work_inspection_sections(
        profile=profile, space=space,
        activity_ids=[event.activity_id for event, _ in rows],
    )
    items = []
    for event, quantity in rows:
        activity_id = str(event.activity_id)
        section = work_sections.get(activity_id)
        items.append({
            "id": str(event.pk),
            "title": event.activity.title,
            "waiting_requests": quantity,
            **({"work_ref": {"kind": "activity", "id": activity_id, "section": section}}
               if section is not None else {}),
        })
    return {
        "state": "known" if consistent and subtotal == waiting else "partial",
        "items": items,
    }


def _known_signals(analytics, *, profile, space):
    """Interpret established owner measurements without inferring trends or causes."""
    signals = []
    waiting = analytics.get("waitlist_waiting")
    if type(waiting) is int and waiting > 0:
        signals.append({
            "kind": "observed",
            "title": "Des personnes attendent une place disponible.",
            "summary": f"{waiting} demande(s) actuellement en liste d’attente dans le portefeuille couvert.",
            "why": "Cette attente peut mériter une vérification de la capacité et des possibilités de délivrance.",
            "state": "known",
            "evidence": {"metric_key": "waitlist_waiting", "value": waiting, "unit": "count"},
            "uncertainty": "Ce constat ne prouve ni saturation globale, ni évolution dans le temps.",
            "owner": "Analytics",
            "source": {"kind": "portfolio_analytics", "metric": "waitlist_waiting"},
            "coverage": {"kind": "latest_visible_events", "limit": 40},
            "period": None,
            "links": {"deep": "analytics"},
            "contributors": _waiting_contributors(analytics, profile=profile, space=space, waiting=waiting),
        })
    return signals


def build_space_pilot_projection(*, profile, space):
    workspace = build_space_workspace(profile, space)
    if workspace is None:
        return None

    direct_space = workspace["authority"]["scope"] == "space"
    analytics_visible = direct_space and has_direct_space_permission(
        profile, space, PermissionCode.ANALYTICS_VIEW
    )
    sections = {}

    if analytics_visible:
        analytics = build_portfolio_analytics(profile, organization=space)
        activity_analytics = build_space_activity_analytics(profile, organization=space)
        activity_metrics = [
            _metric(key, value)
            for key, value in (activity_analytics or {}).items()
            if key != "generated_at"
        ]
        state = "known" if (
            analytics["events_count"]
            or (activity_analytics and activity_analytics["activities_count"])
        ) else "insufficient_data"
        metrics = [
            _metric("events_count", analytics["events_count"]),
            _metric("published_count", analytics["published_count"]),
            _metric("upcoming_count", analytics["upcoming_count"]),
            _metric("active_tickets", analytics["active_tickets"]),
            _metric("used_tickets", analytics["used_tickets"]),
            _metric("confirmed_orders", analytics["confirmed_orders"]),
            _metric("waitlist_waiting", analytics["waitlist_waiting"]),
        ]
        if analytics["attendance_percent"] is None:
            metrics.append(
                {
                    "key": "attendance_percent",
                    "state": "insufficient_data",
                    "value": None,
                    "unit": "percent",
                    "period": None,
                }
            )
        else:
            metrics.append(
                _metric(
                    "attendance_percent",
                    analytics["attendance_percent"],
                    unit="percent",
                )
            )

        money = []
        for row in analytics["money_totals"]:
            money.append(
                {
                    "key": f'money:{row["currency"]}',
                    "state": "known",
                    "currency": row["currency"],
                    "gross": str(row["gross"]),
                    "refunds": str(row["refunds"]),
                    "net": str(row["net"]),
                    "period": None,
                }
            )

        signals = _known_signals(analytics, profile=profile, space=space)
        sections["analytics"] = {
            "state": state,
            "metrics": metrics,
            "activity_metrics": activity_metrics,
            "activity_coverage": {"kind": "all_space_activities"},
            "money": money,
            "signals": signals,
            "source": {"kind": "analytics", "id": str(space.pk)},
            "generated_at": analytics["generated_at"],
            "coverage": {
                "kind": "latest_visible_events",
                "limit": 40,
            },
            "links": {
                "deep": f"/api/v1/analytics/overview/?organization={space.slug}"
            },
        }

    return {
        "authority": workspace["authority"],
        "sections": sections,
        "signals": sections.get("analytics", {}).get("signals", []),
        "links": {"workspace": workspace["links"]["workspace"]},
        "capabilities": {
            "view_analytics": analytics_visible,
            "view_financials": analytics_visible
            and has_direct_space_permission(
                profile, space, PermissionCode.ANALYTICS_FINANCIALS_VIEW
            ),
        },
    }
