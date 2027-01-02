from __future__ import annotations

from analytics_app.services import (
    PORTFOLIO_EVENT_LIMIT, build_portfolio_analytics, build_space_activity_analytics,
)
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


def _event_coverage(analytics):
    """The owner can establish completion only at selection time."""
    result = {"kind": "latest_visible_events", "limit": PORTFOLIO_EVENT_LIMIT}
    raw = analytics.get("event_coverage")
    if (isinstance(raw, dict)
            and raw.get("kind") == result["kind"]
            and raw.get("limit") == result["limit"]
            and raw.get("state") in {"complete", "partial"}
            and type(raw.get("observed_count")) is int
            and 0 <= raw["observed_count"] <= PORTFOLIO_EVENT_LIMIT
            and raw["observed_count"] == analytics.get("events_count")
            and (raw["state"] != "partial" or raw["observed_count"] == PORTFOLIO_EVENT_LIMIT)):
        result.update(state=raw["state"], observed_count=raw["observed_count"])
    return result


def _observed_events(analytics, *, profile, space):
    """Inspectable rows of the same owner cohort, without personal or financial facts."""
    cards = analytics.get("event_cards")
    unavailable = {"state": "unavailable", "items": []}
    if not isinstance(cards, list) or len(cards) > PORTFOLIO_EVENT_LIMIT:
        return unavailable
    rows, seen = [], set()
    consistent = len(cards) == analytics.get("events_count")
    metrics = ("active_tickets", "used_tickets", "confirmed_orders", "waitlist_waiting")
    for card in cards:
        if not isinstance(card, dict):
            consistent = False
            continue
        event = card.get("event")
        if (event is None or event.activity.space_id != space.pk
                or event.pk in seen
                or any(type(card.get(key)) is not int or card[key] < 0 for key in metrics)):
            consistent = False
            continue
        seen.add(event.pk)
        rows.append((event, card))
    for key in metrics:
        subtotal = sum(card[key] for _, card in rows)
        total = analytics.get(key)
        if type(total) is not int or total < 0 or subtotal > total:
            return unavailable
        consistent = consistent and subtotal == total
    if not rows and (cards or not consistent):
        return unavailable
    work_sections = space_activity_work_inspection_sections(
        profile=profile, space=space, activity_ids=[event.activity_id for event, _ in rows],
    ) if rows else {}
    items = []
    for event, card in rows:
        activity_id = str(event.activity_id)
        section = work_sections.get(activity_id)
        items.append({
            "id": str(event.pk),
            "title": event.activity.title,
            "start_at": event.start_at,
            **{key: card[key] for key in metrics},
            **({"work_ref": {"kind": "activity", "id": activity_id, "section": section}}
               if section is not None else {}),
        })
    return {"state": "known" if consistent else "partial", "items": items}


def _waiting_contributors(observed_events, *, waiting):
    """Reuse the same inspectable cohort, not a separate selection or query."""
    rows = [
        {"id": row["id"], "title": row["title"],
         "waiting_requests": row["waitlist_waiting"],
         **({"work_ref": row["work_ref"]} if "work_ref" in row else {})}
        for row in observed_events["items"] if row["waitlist_waiting"] > 0
    ]
    subtotal = sum(row["waiting_requests"] for row in rows)
    if subtotal > waiting or not rows:
        return {"state": "unavailable", "items": []}
    return {
        "state": "known" if observed_events["state"] == "known" and subtotal == waiting else "partial",
        "items": rows,
    }


def _known_signals(analytics, *, coverage, observed_events):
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
            "coverage": coverage,
            "period": None,
            "links": {"deep": "analytics"},
            "contributors": _waiting_contributors(observed_events, waiting=waiting),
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

        coverage = _event_coverage(analytics)
        observed_events = _observed_events(analytics, profile=profile, space=space)
        signals = _known_signals(
            analytics, coverage=coverage, observed_events=observed_events,
        )
        sections["analytics"] = {
            "state": state,
            "metrics": metrics,
            "activity_metrics": activity_metrics,
            "activity_coverage": {"kind": "all_space_activities"},
            "money": money,
            "signals": signals,
            "source": {"kind": "analytics", "id": str(space.pk)},
            "generated_at": analytics["generated_at"],
            "coverage": coverage,
            "observed_events": observed_events,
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
