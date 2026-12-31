"""Bounded, owner-scoped Now acquisition.

A cursor carries only the frontiers of one traversal, never a business fact.
Each read starts with current owner queries and permissions. A bounded batch
may be revisited while its cards are drained, but consumed batches are never
read again by a continuation. A refresh opens a fresh traversal.
"""
from __future__ import annotations

import hashlib
import json
import zlib
from base64 import urlsafe_b64encode

from cryptography.fernet import Fernet, InvalidToken
from django.core import signing
from django.db.models import Q
from django.utils.crypto import salted_hmac
from django.utils import timezone

CURSOR_VERSION = 2
CURSOR_LIFETIME = 3600
# Only one active bounded candidate round contributes identities. A single
# owner can nevertheless emit many actions; switch to a compact verified
# prefix instead of growing the token without bound.
MAX_SEEN_IDS = 64
_DONE = "done"


def _cipher():
    # Point candidates may include not-yet-authorized objects. Conceal their
    # internal traversal keys as well as authenticating the continuation.
    return Fernet(urlsafe_b64encode(
        salted_hmac("makolo.now.acquisition.v2", "cursor", algorithm="sha256").digest()
    ))


def encode_now_cursor(scope, state):
    return _cipher().encrypt(zlib.compress(json.dumps(
        {"v": CURSOR_VERSION, "scope": scope, "state": state},
        separators=(",", ":"),
    ).encode())).decode()


def decode_now_cursor(token, scope):
    if not token:
        return {}
    try:
        data = json.loads(zlib.decompress(_cipher().decrypt(
            token.encode(), ttl=CURSOR_LIFETIME,
        )))
        if data["v"] != CURSOR_VERSION or not isinstance(data["state"], dict):
            raise ValueError("Invalid Now continuation.")
        if data["scope"] != scope:
            raise ValueError("Continuation belongs to another context.")
        return data["state"]
    except (InvalidToken, UnicodeError, KeyError, TypeError, json.JSONDecodeError, zlib.error) as exc:
        raise signing.BadSignature("Invalid Now continuation.") from exc


class NowTraversalChanged(ValueError):
    """An active compacted batch changed; request a fresh traversal."""


def personal_scope(profile):
    return ["profile", str(profile.pk)]


def space_scope(profile, space, responsibility):
    # A still-reachable workspace can lose one Activity mandate or permission
    # while retaining another. An old token must then restart, rather than
    # silently combining already displayed rows with the reduced scope.
    from authorization.models import AuthorityScope
    from authorization.selectors import current_mandates

    authority = current_mandates().filter(profile=profile).filter(
        Q(scope_type=AuthorityScope.SPACE, space=space)
        | Q(scope_type=AuthorityScope.ACTIVITY, activity__space=space)
    ).order_by("pk", "role__role_permissions__permission_id").values_list(
        "pk", "role_id", "space_id", "activity_id",
        "role__role_permissions__permission__code",
        "role__role_permissions__permission__is_active",
    )
    fingerprint = hashlib.sha256(
        json.dumps(list(authority), default=str, separators=(",", ":")).encode()
    ).hexdigest()
    return ["space", str(profile.pk), str(space.pk), responsibility or "all", fingerprint]


class SourceAcquisition:
    """One bounded slice per source; continuation advances source keysets."""

    def __init__(self, state=None, *, observed_at=None):
        state = state or {}
        self.starts = dict(state.get("starts", {}))
        self.seen = set(state.get("seen", []))
        self.anchor = state.get("anchor")
        self.had_items = bool(state.get("had_items"))
        self.started_at = state.get("started_at") or (observed_at or timezone.now()).isoformat()
        self.drained = dict(state.get("drained", {}))
        self.frontiers = dict(self.drained)
        self.scanned = {}

    def window(self, source, queryset, *, limit, created_field=None):
        """Immutable PK, optionally preceded by creation time descending.

        Creation-time cursor is only used for domains with immutable created_at.
        Both branches use a strict PK tie-breaker; no unbounded OFFSET scan.
        """
        if source in self.drained:
            self.scanned[source] = 0
            return []
        start = self.starts.get(source)
        if start == _DONE:
            self.frontiers[source] = _DONE
            self.scanned[source] = 0
            return []
        if created_field:
            queryset = queryset.order_by(f"-{created_field}", "pk")
            if start is not None:
                instant, pk = start
                queryset = queryset.filter(
                    Q(**{f"{created_field}__lt": instant})
                    | Q(**{created_field: instant, "pk__gt": pk})
                )
        else:
            queryset = queryset.order_by("pk")
            if start is not None:
                queryset = queryset.filter(pk__gt=start)
        rows = list(queryset[:limit + 1])
        self.scanned[source] = len(rows)
        page = rows[:limit]
        if len(rows) <= limit:
            self.frontiers[source] = _DONE
        else:
            last = page[-1]
            self.frontiers[source] = (
                [getattr(last, created_field).isoformat(), str(last.pk)]
                if created_field else str(last.pk)
            )
        return page

    @property
    def sources_pending(self):
        return any(value != _DONE for value in self.frontiers.values())

    def page(self, items, *, limit, scope, lanes=None):
        # Re-read only the active bounded round while draining its admitted
        # items. Remember identities rather than an offset: a resolved item
        # disappearing between two reads cannot shift/drop another item.
        distinct = {}
        for item in items:
            distinct.setdefault(item["id"], item)
        keys = list(distinct)
        if self.anchor:
            digest = hashlib.sha256(
                json.dumps(keys, separators=(",", ":")).encode()
            ).hexdigest()
            offset = self.anchor["offset"]
            if self.anchor["digest"] != digest or not 0 <= offset <= len(keys):
                # Re-read actual owner facts, but never resume an offset in a
                # differently ordered/admitted batch. The client starts over.
                raise NowTraversalChanged("Active Now batch changed.")
            pending = list(distinct.values())[offset:]
        else:
            pending = [item for key, item in distinct.items() if key not in self.seen]
        rows = pending[:limit]
        had_items = self.had_items or bool(rows)
        if len(pending) > limit:
            state = {
                "starts": self.starts,
                "had_items": had_items,
                "drained": self.drained,
                "started_at": self.started_at,
            }
            if self.anchor:
                state["anchor"] = {
                    "digest": digest, "offset": offset + len(rows),
                }
            else:
                delivered = self.seen | {item["id"] for item in rows}
                if len(delivered) > MAX_SEEN_IDS:
                    # A digest plus position describes a prefix at constant
                    # size. If changes created holes, do not guess a position.
                    present = delivered.intersection(keys)
                    if present != set(keys[:len(present)]):
                        raise NowTraversalChanged("Active Now batch changed.")
                    state["anchor"] = {
                        "digest": hashlib.sha256(
                            json.dumps(keys, separators=(",", ":")).encode()
                        ).hexdigest(),
                        "offset": len(present),
                    }
                else:
                    # Avoid re-reading fully drained lanes while another lane
                    # still owns undelivered situations in this active round.
                    # Do not change the candidate set of an anchored batch.
                    lanes = lanes or {}
                    remaining_lanes = {
                        lanes.get(item.get("source", {}).get("kind"))
                        for item in pending[limit:]
                    }
                    drained = dict(self.drained)
                    if None not in remaining_lanes:
                        drained.update({
                            source: frontier
                            for source, frontier in self.frontiers.items()
                            if source not in remaining_lanes
                        })
                    state["drained"] = drained
                    state["seen"] = sorted(delivered)
        elif self.sources_pending:
            state = {
                "starts": self.frontiers,
                "seen": [],
                "had_items": had_items,
                "started_at": self.started_at,
            }
        else:
            state = None
        return rows, (
            {"state": "more", "token": encode_now_cursor(scope() if callable(scope) else scope, state)}
            if state is not None else {"state": "end", "token": None}
        ), had_items
