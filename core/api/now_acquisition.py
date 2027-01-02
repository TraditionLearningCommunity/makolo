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
from datetime import timedelta, timezone as datetime_timezone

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


def now_title_query(raw):
    """A bounded owner-context title search, distinct from the field cursor."""
    raw = (raw or "").strip()
    if len(raw) > 120:
        raise ValueError("Invalid Now title query.")
    return " ".join(raw.split())


def now_category(raw):
    value = (raw or "").strip()
    if value not in ("", "day_of", "live"):
        raise ValueError("Invalid Now category.")
    return value


def occurrence_now_categories(occurrence, observed_at):
    """Classify an already authorized Jour J handoff; never grant one."""
    from operations.occurrence_live import occurrence_day_of_eligible, occurrence_live_available

    if occurrence is None or not occurrence_day_of_eligible(occurrence):
        return []
    return ["day_of"] + (["live"] if occurrence_live_available(occurrence, now=observed_at) else [])


def _search_scope(scope, query, category=""):
    if category:
        return [*scope, "category_search", category, query]
    return [*scope, "title_search", query] if query else scope


def now_coverage_scope(acquisition):
    query, category = acquisition.title_query, acquisition.category
    return {
        "kind": "owner_category_search" if category else "owner_title_search" if query else "owner_traversal",
        "started_at": acquisition.started_at,
        "categories": ["day_of", "live"],
        **({"query": query} if query or category else {}),
        **({"category": category} if category else {}),
    }


def personal_scope(profile, query="", category=""):
    return _search_scope(["profile", str(profile.pk)], query, category)


def space_scope(profile, space, responsibility, query="", category=""):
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
    return _search_scope(["space", str(profile.pk), str(space.pk), responsibility or "all", fingerprint], query, category)


class SourceAcquisition:
    """One bounded slice per source; continuation advances source keysets."""

    def __init__(self, state=None, *, observed_at=None, title_query="", search_context=None, category=""):
        state = state or {}
        self.starts = dict(state.get("starts", {}))
        self.seen = set(state.get("seen", []))
        self.anchor = state.get("anchor")
        self.had_items = bool(state.get("had_items"))
        self.observed_at = observed_at or timezone.now()
        self.started_at = state.get("started_at") or self.observed_at.isoformat()
        self.drained = dict(state.get("drained", {}))
        self.frontiers = dict(self.drained)
        self.scanned = {}
        self.title_query = title_query
        self.search_context = search_context
        self.category = category

    def _targeted_queryset(self, source, queryset):
        if self.category:
            from activities.models import OccurrenceStatus, OccurrenceTimingKind
            from spatiotemporal.temporal import soon_threshold
            from operations.checkpoint_selectors import INELIGIBLE_JOURNEY_STATUSES

            occurrence_fields = {
                "profile": {"journey": "occurrence__", "personal_occurrence": ""},
                "space": {"occurrence": "", "operations_incident": "occurrence__",
                          "access_use": "access__occurrence__", "capacity_pool": "occurrence__"},
            }.get(self.search_context, {})
            if source not in occurrence_fields:
                return queryset.none()
            prefix = occurrence_fields[source]
            queryset = queryset.filter(**{f"{prefix}status__isnull": False}).exclude(
                **{f"{prefix}status": OccurrenceStatus.DRAFT})
            if source == "journey":
                queryset = queryset.exclude(status__in=INELIGIBLE_JOURNEY_STATUSES)
            if self.category == "live":
                queryset = queryset.filter(**{
                    f"{prefix}status": OccurrenceStatus.SCHEDULED,
                    f"{prefix}live_enabled": True,
                })
                # Narrow by the same exact-time arrival/live window; overselect
                # all-day candidates across UTC offsets, then apply the owner's
                # IANA-zone phase to each admitted occurrence.
                utc_date = self.observed_at.astimezone(datetime_timezone.utc).date()
                low, high = utc_date - timedelta(days=1), utc_date + timedelta(days=1)
                queryset = queryset.filter(
                    Q(**{f"{prefix}start_at__lte": self.observed_at + soon_threshold()})
                    & (
                        Q(**{f"{prefix}end_at__gt": self.observed_at})
                        | Q(**{f"{prefix}end_at__isnull": True})
                    )
                    | Q(**{
                        f"{prefix}timing_kind": OccurrenceTimingKind.ALL_DAY,
                        f"{prefix}start_at__isnull": True,
                        f"{prefix}start_date__lte": high,
                    }) & (
                        Q(**{f"{prefix}end_date__gte": low})
                        | Q(**{f"{prefix}end_date__isnull": True, f"{prefix}start_date__gte": low})
                    )
                )
        if not self.title_query:
            return queryset
        # Only fields already projected as the human context by the owner.
        # Unmapped sources are not crawled; this remains a partial complement.
        fields = {
            "profile": {
                "journey": "activity__title",
                "dossier": "title",
                "action_proposal": "need__title",
                "recognition": "reward__name",
                "waitlist": "ticket_type__event__title",
                "ticket_transfer": "ticket__event__title",
                "personal_payment": "label",
            },
            "space": {
                "journey_request": "journey__activity__title",
                "service_case": "activity__title",
                "operations_incident": "activity__title",
                "access_use": "access__activity__title",
                "capacity_pool": "activity__title",
                "payment_obligation": "journey__activity__title",
                "automation_execution": "rule__activity__title",
                "space_recognition": "reward__name",
                "space_dossier": "title",
            },
        }.get(self.search_context, {})
        field = fields.get(source)
        if source == ("personal_occurrence" if self.search_context == "profile" else "occurrence"):
            for term in self.title_query.split():
                queryset = queryset.filter(
                    Q(label__icontains=term)
                    | Q(label="", activity__title__icontains=term)
                )
            return queryset
        if field is None:
            return queryset.none()
        for term in self.title_query.split():
            queryset = queryset.filter(**{f"{field}__icontains": term})
        return queryset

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
        queryset = self._targeted_queryset(source, queryset)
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
