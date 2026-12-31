"""Minimal read-only Now representation for owner-established Profile facts.

The producer decides admission and supplies its real owner handoff. This helper
only composes the existing representation; it cannot create a business action,
authority, deadline or consequence.
"""

import hashlib


def personal_owner_attention_situation(
    *, profile, source_kind, source_id, kind, context, subject, state, meaning,
    reason, response_type, turn, response_label, owner_label, native_target,
    detail_url, web_url, observed_at, timing=None,
):
    source = {"kind": source_kind, "id": str(source_id)}
    identity = hashlib.sha256(
        f"personal-now:{profile.pk}:{source_kind}:{source_id}".encode()
    ).hexdigest()[:32]
    key = hashlib.sha256(f"{identity}:{reason}".encode()).hexdigest()[:32]
    dimension = "waiting" if response_type == "wait" else "action"
    links = {"detail": detail_url, "web": web_url}
    attention = {
        "id": identity,
        "continuity_identity": identity,
        "key": key,
        "kind": kind,
        "dimension": dimension,
        "source": source,
        "human_context": context,
        "owner_label": owner_label,
        "subject": {"label": subject},
        "title": subject,
        "summary": meaning,
        "state": state,
        "state_meaning": meaning,
        "actionability": "waiting" if dimension == "waiting" else "actionable",
        "why_now": {"reason": reason, "meaning": meaning, "basis": [source]},
        "consequence": {"state": "unknown", "effect": None, "target": source},
        "turn": {"type": turn},
        "response": {"type": response_type, "label": response_label},
        "horizon": None,
        "capabilities": [],
        "links": links,
        "owner_depth": {"source": source, "links": links},
        "handoffs": [
            {"type": "owner", "target": native_target, "id": str(source_id)},
        ],
        "knowledge_context": {
            "provenance": [source],
            "knowledge_state": "known",
            "freshness": {"state": "fresh", "observed_at": observed_at.isoformat()},
        },
        "attention": {"level": "near" if dimension == "waiting" else "foreground"},
        "media_bindings": [],
        "business_actions": [],
        "makolo_preparation": [],
    }
    if timing:
        attention["timing"] = timing
        attention["horizon"] = {
            "type": "temporal", "at": timing["deadline_at"],
            "state": timing["deadline_state"],
        }
    return attention
