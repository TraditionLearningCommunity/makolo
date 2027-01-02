"""Internal exact-key collision review for selected personal declarations.

Only the read side is implemented. Each business key comes from its owner
model/contract; no fuzzy match, inheritance of permission, transfer, deletion,
or normalization of old references is authorized. The caller must have
verified unanimous current preparation consent (see merge_preflight).
"""
from collections import Counter, defaultdict

from django.db.models import Q

from discovery.models import ActivityBookmark
from opportunities.models import OpportunitySave
from topics.models import ProfileInterest, ProfileOpenTo

# Resource cap per owner projection, not a limit of a Profile's legitimate
# holdings or a rule of the account consolidation contract. No truncated
# projection is presented as complete.
MAX_ROWS_PER_RELATION = 256


def _bounded_rows(queryset, fields):
    rows = list(queryset.order_by("pk").values(*fields)[:MAX_ROWS_PER_RELATION + 1])
    return rows if len(rows) <= MAX_ROWS_PER_RELATION else None


def _group_exact(*, source_rows, target_rows, owner_field, key_fields, flag_fields):
    """Group observed rows by exact business key; report facts, not a disposal order."""
    groups = defaultdict(list)
    for row in source_rows + target_rows:
        key = tuple(row[field] for field in key_fields)
        groups[key].append(row)
    target_ids = {row["pk"] for row in target_rows}

    entries = []
    for key, rows in sorted(groups.items(), key=lambda pair: tuple(str(x) for x in pair[0])):
        # A group unrelated to any source is not included in the review.
        source = [row for row in rows if row["pk"] not in target_ids]
        target = [row for row in rows if row["pk"] in target_ids]
        if not source:
            continue
        same_profile_duplicates = any(
            count > 1 for count in Counter(row[owner_field] for row in rows).values()
        )
        flags_differ = len({tuple(row[field] for field in flag_fields) for row in rows}) > 1

        if same_profile_duplicates:
            # In particular, NULL topic in ProfileOpenTo is not covered by
            # ordinary SQL uniqueness in all databases.
            finding = "owner_integrity_review"
        elif flags_differ:
            finding = "visibility_or_consent_conflict"
        elif target:
            finding = "target_same_key"
        elif len(source) > 1:
            finding = "sources_same_key"
        else:
            finding = "source_only"

        def describe(row):
            return {
                "record_id": str(row["pk"]),
                "profile_id": str(row[owner_field]),
                # Only typed booleans describing an explicit declaration,
                # never arbitrary payloads, titles, URLs or private text.
                "flags": {field: row[field] for field in flag_fields},
            }

        entries.append({
            "business_key": {
                field: None if value is None else str(value)
                for field, value in zip(key_fields, key)
            },
            "finding": finding,
            "source_rows": [describe(row) for row in source],
            "target_rows": [describe(row) for row in target],
            "same_profile_duplicates": same_profile_duplicates,
            "flags_differ": flags_differ,
            "owner_decision_required": True,
        })
    return entries


def _review(*, label, model, owner_field, key_fields, flag_fields, source_ids, target_id):
    fields = ("pk", owner_field, *key_fields, *flag_fields)
    sources = _bounded_rows(model.objects.filter(**{f"{owner_field}__in": source_ids}), fields)
    response = {
        "relation": label,
        "status": "complete_for_exact_keys",
        "owner_policy": "review_required",
        "target_access": "not_assessed",
        "entries": [],
    }
    if sources is None:
        return {**response, "status": "row_cap_exceeded"}
    if not sources:
        return {**response, "findings": {}}

    target = model.objects.filter(**{owner_field: target_id})
    source_keys = {tuple(row[field] for field in key_fields) for row in sources}
    if key_fields == ("kind", "topic_id"):
        # Query only matching (kind, topic) pairs, including NULL explicitly,
        # rather than creating a kind×topic cross product or using a nullable
        # unique-constraint optimization. Kinds are the owner's short enum.
        by_kind = defaultdict(set)
        for kind, topic_id in source_keys:
            by_kind[kind].add(topic_id)
        condition = Q(pk__in=[])
        for kind, topic_ids in by_kind.items():
            concrete = topic_ids - {None}
            topic_filter = Q(topic_id__in=concrete)
            if None in topic_ids:
                topic_filter |= Q(topic_id__isnull=True)
            condition |= Q(kind=kind) & topic_filter
        target = target.filter(condition)
    else:
        target = target.filter(**{f"{key_fields[0]}__in": [key[0] for key in source_keys]})
    targets = _bounded_rows(target, fields)
    if targets is None:
        return {**response, "status": "row_cap_exceeded"}

    entries = _group_exact(
        source_rows=sources,
        target_rows=targets,
        owner_field=owner_field,
        key_fields=key_fields,
        flag_fields=flag_fields,
    )
    return {
        **response,
        "entries": entries,
        "findings": dict(sorted(Counter(row["finding"] for row in entries).items())),
    }


def review_personal_declarations(*, source_ids, target_id):
    """Owner-defined exact keys from Discovery, Opportunities and Topics.

    ActivityBookmark has a user/activity unique key. OpportunitySave has a
    profile/opportunity key; its canonicalization/lifecycle is not inferred
    here. Topic interests and OpenTo are independent explicit declarations.
    No data or authority from an object being bookmarked is acquired.
    """
    return [
        _review(
            label="discovery.activitybookmark.user", model=ActivityBookmark,
            owner_field="user_id", key_fields=("activity_id",), flag_fields=(),
            source_ids=source_ids, target_id=target_id,
        ),
        _review(
            label="opportunities.opportunitysave.profile", model=OpportunitySave,
            owner_field="profile_id", key_fields=("opportunity_id",), flag_fields=(),
            source_ids=source_ids, target_id=target_id,
        ),
        _review(
            label="topics.profileinterest.profile", model=ProfileInterest,
            owner_field="profile_id", key_fields=("topic_id",), flag_fields=("is_public",),
            source_ids=source_ids, target_id=target_id,
        ),
        _review(
            label="topics.profileopento.profile", model=ProfileOpenTo,
            owner_field="profile_id", key_fields=("kind", "topic_id"),
            flag_fields=("is_active", "is_public", "is_searchable"),
            source_ids=source_ids, target_id=target_id,
        ),
    ]
