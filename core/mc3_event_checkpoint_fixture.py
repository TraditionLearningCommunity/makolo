"""Synthetic DomainEvent checkpoint: no provider invocation."""
import json
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from domain_events.contracts import DomainEventType
from domain_events.models import (
    DomainEventConsumption, DomainEventConsumptionStatus as CS,
    DomainEventOutbox, DomainEventStatus as ES,
)
from domain_events.registry import register_consumer, registered_consumers_for, unregister_consumer
from domain_events.services import emit_domain_event, process_domain_events, recover_stale_domain_events

SUCCESS = "tests.mc3.checkpoint-success"
INTERRUPTED = "tests.mc3.checkpoint-interrupted"
EVENT_TYPE = DomainEventType.REQUEST_CREATED


def _date(value):
    return value.isoformat() if value else None


def _fact(e):
    return [str(e.pk), e.event_type, e.source_type, e.source_id, e.payload, e.payload_version,
            e.idempotency_key, str(e.space_id), str(e.activity_id),
            _date(e.occurred_at), _date(e.created_at)]


def _receipt(r):
    return [str(r.pk), r.consumer, r.status, r.attempts, r.max_attempts,
            _date(r.processed_at), r.last_error, _date(r.created_at), _date(r.updated_at)]


def _snapshot(e):
    return {"fact": _fact(e), "status": e.status, "attempts": e.attempts,
            "max_attempts": e.max_attempts, "claimed": _date(e.claimed_at),
            "processed": _date(e.processed_at), "error": e.last_error,
            "updated": _date(e.updated_at),
            "receipts": [_receipt(r) for r in e.consumptions.order_by("consumer")]}


def _read_manifest(path):
    assert settings.IS_TEST
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    assert len(entries) == 4
    rows = {row["label"]: row for row in entries}
    assert set(rows) == {"stale", "exhausted", "fresh", "completed"}
    events = {k: DomainEventOutbox.objects.get(pk=r["snapshot"]["fact"][0]) for k, r in rows.items()}
    assert set(DomainEventOutbox.objects.values_list("pk", flat=True)) == {e.pk for e in events.values()}
    for k, e in events.items():
        assert _snapshot(e) == rows[k]["snapshot"]
    return rows, events


@contextmanager
def synthetic_event_checkpoint(test, source, manifest_path):
    test.assertTrue(settings.IS_TEST)
    test.assertFalse(DomainEventOutbox.objects.exists())
    point = timezone.now()
    events = {}
    for label, status, attempts, claimed, processed in (
        ("stale", ES.PROCESSING, 1, point - timedelta(minutes=30), None),
        ("exhausted", ES.PROCESSING, 5, point - timedelta(minutes=30), None),
        ("fresh", ES.PROCESSING, 1, point, None),
        ("completed", ES.PROCESSED, 1, None, point),
    ):
        e = emit_domain_event(event_type=EVENT_TYPE, source_type="mc3.synthetic.request",
                              source_id=label, idempotency_key="test:mc3:checkpoint:" + label,
                              payload={"synthetic_case": label}, occurred_at=point, process_on_commit=False)
        # Deliberate synthetic interruption checkpoint. No real effect claimed.
        DomainEventOutbox.objects.filter(pk=e.pk).update(
            status=status, attempts=attempts, claimed_at=claimed, processed_at=processed,
        )
        e.refresh_from_db()
        events[label] = e
    DomainEventConsumption.objects.create(
        event=events["stale"], consumer=SUCCESS, status=CS.PROCESSED,
        attempts=1, processed_at=point - timedelta(minutes=30),
    )
    DomainEventConsumption.objects.create(
        event=events["stale"], consumer=INTERRUPTED, status=CS.PROCESSING, attempts=1,
    )
    DomainEventConsumption.objects.create(
        event=events["completed"], consumer=SUCCESS, status=CS.PROCESSED, attempts=1, processed_at=point,
    )
    manifest = [{"label": label, "checkpoint": point.isoformat(), "snapshot": _snapshot(e)}
                for label, e in events.items()]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    _read_manifest(manifest_path)
    yield manifest


def verify_event_checkpoint(manifest_path, root):
    rows, events = _read_manifest(manifest_path)
    point = datetime.fromisoformat(rows["stale"]["checkpoint"])
    ids = [e.pk for e in events.values()]
    calls = []
    register_consumer(SUCCESS, lambda e: calls.append((SUCCESS, str(e.pk))), event_types={EVENT_TYPE})
    register_consumer(INTERRUPTED, lambda e: calls.append((INTERRUPTED, str(e.pk))), event_types={EVENT_TYPE})
    try:
        consumers = tuple(c for c in registered_consumers_for(EVENT_TYPE) if c.name in {SUCCESS, INTERRUPTED})
        assert {c.name for c in consumers} == {SUCCESS, INTERRUPTED}
        # Isolate the test consumers from product providers, not the owner processor.
        with patch("domain_events.services.registered_consumers_for", return_value=consumers):
            assert recover_stale_domain_events(now=point, stale_minutes=15) == 1
            assert process_domain_events(event_ids=ids, limit=4) == {
                "claimed": 1, "processed": 1, "retry": 0, "failed": 0,
            }
            assert process_domain_events(event_ids=ids, limit=4) == {
                "claimed": 0, "processed": 0, "retry": 0, "failed": 0,
            }
    finally:
        unregister_consumer(SUCCESS)
        unregister_consumer(INTERRUPTED)
    for label, e in events.items():
        e.refresh_from_db()
        assert _fact(e) == rows[label]["snapshot"]["fact"]
    stale, exhausted = events["stale"], events["exhausted"]
    assert calls == [(INTERRUPTED, str(stale.pk))]
    assert stale.status == ES.PROCESSED and stale.attempts == 2
    assert stale.claimed_at is None and stale.processed_at is not None and not stale.last_error
    before = {r[1]: r for r in rows["stale"]["snapshot"]["receipts"]}
    after = {r.consumer: r for r in stale.consumptions.all()}
    assert set(after) == {SUCCESS, INTERRUPTED}
    assert _receipt(after[SUCCESS]) == before[SUCCESS]
    assert str(after[INTERRUPTED].pk) == before[INTERRUPTED][0]
    assert after[INTERRUPTED].status == CS.PROCESSED
    assert after[INTERRUPTED].attempts == 2 and after[INTERRUPTED].processed_at is not None
    assert exhausted.status == ES.FAILED and exhausted.attempts == 5
    assert exhausted.claimed_at is None and exhausted.last_error
    assert _snapshot(events["fresh"]) == rows["fresh"]["snapshot"]
    assert _snapshot(events["completed"]) == rows["completed"]["snapshot"]

    kwargs = dict(event_type=stale.event_type, source_type=stale.source_type, source_id=stale.source_id,
                  idempotency_key=stale.idempotency_key, process_on_commit=False)
    replay = emit_domain_event(**kwargs, payload=stale.payload)
    assert replay.pk == stale.pk and _snapshot(replay) == _snapshot(stale)
    try:
        emit_domain_event(**kwargs, payload={"synthetic_case": "different"})
    except ValidationError:
        pass
    else:
        raise AssertionError("Divergent replay accepted.")
    assert DomainEventOutbox.objects.count() == 4
    return len(rows)
