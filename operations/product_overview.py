from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.utils import timezone

from automation.models import (
    AutomationRun,
    AutomationRunStatus,
    CRMWorkflowActionRun,
    CRMWorkflowActionRunStatus,
)
from events.models import Event, EventStatus
from core.demo_markers import DEMO_SEED, without_demo_seed as _without_demo_seed
from notifications.models import NotificationDelivery
from notifications.selectors import operator_delivery_observation
from organizations.models import Organization, SpaceLifecycle
from payments.models import Payment, PaymentEvent, PaymentStatus, Refund, RefundStatus
from scanner.models import ScanLog, ScanResult

from .models import (
    IncidentSeverity,
    IncidentStatus,
    OperationsAuditLog,
    OperationsIncident,
    WorkerHeartbeat,
    WorkerState,
)
from .permissions import user_can_access_operations
from .selectors import get_worker_heartbeats, pending_organization_verifications


TERMINAL_INCIDENT_STATUSES = {IncidentStatus.RESOLVED, IncidentStatus.DISMISSED}

def _signal(code, severity, domain, title, detail, count=0, action_url=""):
    return {
        "code": code,
        "severity": severity,
        "domain": domain,
        "title": title,
        "detail": detail,
        "count": count,
        "action_url": action_url,
    }


def _observed_counts(queryset, *, field, choices, start, end):
    """One grouped query per source; only recognized labels and counts leave Operations."""
    counts = dict(queryset.order_by().values_list(field).annotate(total=Count("pk")))
    total = sum(counts.values())
    rows = [{"label": label, "count": counts.get(code, 0)} for code, label in choices]
    other = total - sum(row["count"] for row in rows)
    if other:
        rows.append({"label": "Autres états enregistrés", "count": other})
    return counts, {"total": total, "rows": rows, "start": start, "end": end}


WORKER_PAGE_SIZE = 30
WORKER_STALE_AFTER = timedelta(minutes=2)


def _operational_worker_population(user):
    return _without_demo_seed(get_worker_heartbeats(user))


def _stale_workers(queryset, *, at):
    return queryset.filter(last_seen_at__lt=at - WORKER_STALE_AFTER).exclude(
        state=WorkerState.STOPPED
    )


def _worker_values(queryset):
    # Raw errors and metadata belong to technical tools, not this product view.
    return queryset.order_by("worker_name", "instance_id", "pk").values(
        "id", "worker_name", "instance_id", "state", "last_seen_at",
    )


def _worker_rows(rows, *, at):
    return [
        dict(row, stale=row["last_seen_at"] < at - WORKER_STALE_AFTER
             and row["state"] != WorkerState.STOPPED)
        for row in rows
    ]


def operator_worker_observation(user, *, at=None, status="", page=None):
    if not user_can_access_operations(user):
        raise PermissionDenied("Autorité Operations requise.")
    at = at or timezone.now()
    population = _operational_worker_population(user)
    status = status or "all"
    invalid = status not in {"all", "stale"}
    queryset = (
        population.none() if invalid else
        _stale_workers(population, at=at) if status == "stale" else population
    )
    result = Paginator(_worker_values(queryset), WORKER_PAGE_SIZE).get_page(page)
    result.object_list = _worker_rows(result, at=at)
    return {
        "worker_page": result, "worker_filter": status if not invalid else "",
        "worker_filter_invalid": invalid, "worker_observed_at": at,
    }


def build_product_operations_overview(user):
    """Build Operations health from real records while retaining demo history.

    Demo rows remain in their source tables and dedicated history pages. They
    are simply excluded from the health calculation whenever the seed marker is
    present, so a demonstration scenario cannot masquerade as a production
    outage.
    """
    if not user_can_access_operations(user):
        raise PermissionDenied("Le Makolo Operations Center est réservé au staff plateforme.")

    now = timezone.now()
    since_24h = now - timedelta(hours=24)
    since_15m = now - timedelta(minutes=15)
    stale_webhook_before = now - timedelta(minutes=10)
    stale_queue_before = now - timedelta(minutes=15)

    incidents = _without_demo_seed(OperationsIncident.objects.all())
    open_incidents = incidents.exclude(status__in=list(TERMINAL_INCIDENT_STATUSES))
    critical_incidents = open_incidents.filter(severity=IncidentSeverity.CRITICAL).count()

    organizations = _without_demo_seed(Organization.objects.all(), "created_by__metadata")
    pending_orgs = pending_organization_verifications(organizations)
    suspended_orgs = organizations.filter(
        lifecycle=SpaceLifecycle.SUSPENDED
    ).count()

    payments = _without_demo_seed(Payment.objects.all())
    recent_payments = payments.filter(created_at__range=(since_24h, now))
    payment_counts, payment_observation = _observed_counts(
        recent_payments, field="status", choices=PaymentStatus.choices, start=since_24h, end=now,
    )
    payment_attempts = payment_observation["total"]
    failed_payments = payment_counts.get(PaymentStatus.FAILED, 0)
    pending_payments = payments.filter(
        status__in=[PaymentStatus.PENDING, PaymentStatus.PROCESSING],
        created_at__lt=stale_queue_before,
    ).count()
    payment_failure_rate = (
        round((failed_payments / payment_attempts) * 100, 1) if payment_attempts else 0.0
    )

    payment_events = _without_demo_seed(PaymentEvent.objects.all(), "payment__metadata")
    invalid_webhooks = payment_events.filter(
        received_at__gte=since_24h,
        signature_valid=False,
    ).count()
    stuck_webhooks = payment_events.filter(
        processed=False,
        received_at__lt=stale_webhook_before,
    ).count()
    failed_refunds = _without_demo_seed(
        Refund.objects.all(), "payment__metadata"
    ).filter(
        status=RefundStatus.FAILED,
        created_at__gte=since_24h,
    ).count()

    scans = _without_demo_seed(ScanLog.objects.all())
    recent_scans = scans.filter(scanned_at__range=(since_15m, now))
    scan_counts, scan_observation = _observed_counts(
        recent_scans, field="result", choices=ScanResult.choices, start=since_15m, end=now,
    )
    scan_total = scan_observation["total"]
    rejected_scans = scan_total - scan_counts.get(ScanResult.ACCEPTED, 0)
    duplicate_scans = scan_counts.get(ScanResult.DUPLICATE, 0)
    invalid_scans = sum(scan_counts.get(result, 0) for result in (
        ScanResult.INVALID_TOKEN, ScanResult.UNKNOWN_TICKET, ScanResult.WRONG_EVENT,
    ))
    scan_rejection_rate = (
        round((rejected_scans / scan_total) * 100, 1) if scan_total else 0.0
    )

    automation_runs = _without_demo_seed(AutomationRun.objects.all(), "payload")
    automation_failures = automation_runs.filter(
        status=AutomationRunStatus.FAILED,
        created_at__gte=since_24h,
    ).count()
    crm_action_runs = _without_demo_seed(CRMWorkflowActionRun.objects.all(), "output")
    crm_action_failures = crm_action_runs.filter(
        status=CRMWorkflowActionRunStatus.FAILED,
        updated_at__gte=since_24h,
    ).count()
    overdue_crm_actions = crm_action_runs.filter(
        status__in=[
            CRMWorkflowActionRunStatus.QUEUED,
            CRMWorkflowActionRunStatus.PROCESSING,
        ],
        scheduled_for__lt=stale_queue_before,
    ).count()

    notification_observation = operator_delivery_observation(user, at=now)
    failed_deliveries = notification_observation["failed_24h"]
    overdue_deliveries = notification_observation["overdue"]

    workers = _operational_worker_population(user)
    stale_workers = _stale_workers(workers, at=now)
    stale_worker_count = stale_workers.count()

    signals = []
    if critical_incidents:
        signals.append(_signal("critical_incidents", "critical", "incidents", "Incidents critiques ouverts", "Des incidents critiques nécessitent une prise en charge immédiate.", critical_incidents, "/operations/incidents/?status=active&severity=critical&population=operational"))
    if invalid_webhooks:
        signals.append(_signal("invalid_webhooks", "critical", "payments", "Signatures webhook invalides", "Des événements de paiement ont été reçus avec une signature invalide. Aucun payload brut n'est exposé ici.", invalid_webhooks, "/operations/"))
    if stuck_webhooks:
        signals.append(_signal("stuck_webhooks", "high", "payments", "Webhooks non traités", "Des événements de paiement restent non traités au-delà de 10 minutes.", stuck_webhooks, "/operations/"))
    if payment_attempts >= 5 and payment_failure_rate >= 30:
        signals.append(_signal("payment_failure_rate", "high", "payments", "Taux d'échec paiement élevé", f"{payment_failure_rate}% des tentatives des dernières 24 h ont échoué.", failed_payments, "/operations/"))
    if pending_payments:
        signals.append(_signal("stale_payments", "medium", "payments", "Paiements bloqués", "Des paiements pending/processing dépassent 15 minutes.", pending_payments, "/operations/"))
    if failed_refunds:
        signals.append(_signal("failed_refunds", "high", "payments", "Remboursements en échec", "Des remboursements ont échoué dans les dernières 24 h.", failed_refunds, "/operations/"))
    if scan_total >= 10 and scan_rejection_rate >= 30:
        signals.append(_signal("scan_rejection_rate", "high", "access", "Taux de refus scanner élevé", f"{scan_rejection_rate}% des scans des 15 dernières minutes ont été refusés.", rejected_scans, "/operations/"))
    if invalid_scans >= 5:
        signals.append(_signal("invalid_scans", "high", "access", "Scans invalides répétés", "Plusieurs QR invalides, inconnus ou associés au mauvais événement ont été présentés.", invalid_scans, "/operations/"))
    if automation_failures or crm_action_failures:
        signals.append(_signal("automation_failures", "high", "automation", "Échecs d'automatisation", "Autopilot ou CRM Workflow a enregistré des échecs dans les dernières 24 h.", automation_failures + crm_action_failures, "/operations/"))
    if overdue_crm_actions:
        signals.append(_signal("overdue_crm", "medium", "automation", "Actions CRM en retard", "Des actions CRM sont toujours en attente après leur échéance.", overdue_crm_actions, "/operations/"))
    if failed_deliveries:
        signals.append(_signal("notification_failures", "high", "notifications", "Livraisons de notifications en échec", "Des livraisons e-mail/SMS/push ont échoué dans les dernières 24 h.", failed_deliveries, "/operations/"))
    if overdue_deliveries:
        signals.append(_signal("notification_backlog", "medium", "notifications", "File de notifications en retard", "Des livraisons restent en attente plus de 15 minutes.", overdue_deliveries, "/operations/"))
    if stale_worker_count:
        signals.append(_signal("stale_workers", "critical", "workers", "Worker sans heartbeat", "Un worker déclaré actif n'a plus émis de heartbeat depuis plus de 2 minutes.", stale_worker_count, "/operations/"))
    if pending_orgs.exists():
        signals.append(_signal("verification_queue", "medium", "moderation", "Organisations à vérifier", "La file de vérification contient des organisations réelles nouvelles ou en attente.", pending_orgs.count(), "/operations/organizations/?verification=to_review&population=operational"))

    severity_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1}
    signals.sort(key=lambda row: (-severity_rank[row["severity"]], row["domain"], row["code"]))
    if any(row["severity"] == "critical" for row in signals):
        health = "critical"
    elif any(row["severity"] == "high" for row in signals):
        health = "degraded"
    else:
        health = "healthy"

    org_queue = list(
        pending_orgs.annotate(
            event_count=Count("activities__event_vertical", distinct=True),
            member_count=Count("memberships", distinct=True),
        )
        .order_by("created_at")
        .values(
            "id",
            "slug",
            "name",
            "verification_status",
            "created_at",
            "event_count",
            "member_count",
        )[:12]
    )
    incident_rows = list(
        open_incidents.order_by("-created_at").values(
            "id",
            "title",
            "category",
            "severity",
            "status",
            "organization_id",
            "event_id",
            "created_at",
        )[:12]
    )
    worker_preview = list(_worker_values(workers)[:WORKER_PAGE_SIZE + 1])
    worker_rows = _worker_rows(worker_preview[:WORKER_PAGE_SIZE], at=now)
    recent_audit = list(
        _without_demo_seed(OperationsAuditLog.objects.all())
        .values("id", "action", "target_type", "target_id", "summary", "created_at")[:12]
    )

    demo_summary = {
        "incidents": OperationsIncident.objects.filter(metadata__seed=DEMO_SEED).count(),
        "workers": WorkerHeartbeat.objects.filter(metadata__seed=DEMO_SEED).count(),
        "payments": Payment.objects.filter(metadata__seed=DEMO_SEED).count(),
        "scans": ScanLog.objects.filter(metadata__seed=DEMO_SEED).count(),
        "notification_deliveries": NotificationDelivery.objects.filter(
            notification__metadata__seed=DEMO_SEED
        ).count(),
        "events": Event.objects.filter(metadata__seed=DEMO_SEED).count(),
    }
    demo_data_present = any(demo_summary.values())

    return {
        "health": health,
        "generated_at": now,
        "demo_data_present": demo_data_present,
        "demo_summary": demo_summary,
        "notification_delivery_observation": notification_observation,
        "payment_observation": payment_observation,
        "scan_observation": scan_observation,
        "metrics": {
            "open_incidents": open_incidents.count(),
            "critical_incidents": critical_incidents,
            "pending_organizations": pending_orgs.count(),
            "suspended_organizations": suspended_orgs,
            "published_events": _without_demo_seed(Event.objects.all()).filter(status=EventStatus.PUBLISHED).count(),
            "payment_attempts_24h": payment_attempts,
            "failed_payments_24h": failed_payments,
            "payment_failure_rate_24h": payment_failure_rate,
            "stale_payments": pending_payments,
            "invalid_webhooks_24h": invalid_webhooks,
            "stuck_webhooks": stuck_webhooks,
            "failed_refunds_24h": failed_refunds,
            "scans_15m": scan_total,
            "rejected_scans_15m": rejected_scans,
            "duplicate_scans_15m": duplicate_scans,
            "invalid_scans_15m": invalid_scans,
            "scan_rejection_rate_15m": scan_rejection_rate,
            "automation_failures_24h": automation_failures + crm_action_failures,
            "overdue_crm_actions": overdue_crm_actions,
            "failed_deliveries_24h": failed_deliveries,
            "overdue_deliveries": overdue_deliveries,
            "stale_workers": stale_worker_count,
        },
        "signals": signals,
        "organization_queue": org_queue,
        "incidents": incident_rows,
        "workers": worker_rows,
        "workers_truncated": len(worker_preview) > WORKER_PAGE_SIZE,
        "recent_audit": recent_audit,
    }
