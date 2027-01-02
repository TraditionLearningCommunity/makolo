"""Shared marker used to keep demonstration observations out of operational health."""
from django.db.models import Q

DEMO_SEED = "makolo-demo"


def without_demo_seed(queryset, json_prefix="metadata"):
    """Retain rows whose marker is absent as well as non-demo marker values."""
    lookup = f"{json_prefix}__seed"
    return queryset.filter(Q(**{f"{lookup}__isnull": True}) | ~Q(**{lookup: DEMO_SEED}))
