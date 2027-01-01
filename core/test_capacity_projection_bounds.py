from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db.models.signals import post_init
from django.test import TestCase

from activities.models import (
    Activity, ActivityStatus, ActivityVisibility, Occurrence, OccurrenceStatus,
    OccurrenceTimingKind,
)
from capacity.models import CapacityPool


class CapacityProjectionBoundsTests(TestCase):
    def _activity(self, count):
        owner = get_user_model().objects.create_user(username=f"capacity-owner-{count}")
        activity = Activity.objects.create(
            created_by=owner,
            owner_profile=owner,
            title="Synthetic capacity",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PUBLIC,
        )
        occurrences = Occurrence.objects.bulk_create([
            Occurrence(
                activity=activity,
                label=f"Date {index:03d}",
                status=OccurrenceStatus.SCHEDULED,
                timing_kind=OccurrenceTimingKind.DATE_ONLY,
                start_date=date(2027, 1, 1) + timedelta(days=index),
            )
            for index in range(count)
        ])
        return activity, occurrences

    def test_activity_detail_only_materializes_capacity_in_returned_window(self):
        activity, occurrences = self._activity(120)
        general = CapacityPool.objects.create(
            activity=activity, label="General", total_quantity=20,
        )
        pools = CapacityPool.objects.bulk_create([
            CapacityPool(
                activity=activity, occurrence=row, label="Limited", total_quantity=5,
            )
            for row in occurrences
        ])
        CapacityPool.objects.bulk_create([
            CapacityPool(
                activity=activity, occurrence=row, label="Inactive",
                total_quantity=5, is_active=False,
            )
            for row in occurrences
        ])
        materialized = []
        dates = []

        def observe_pool(sender, instance, **kwargs):
            materialized.append(instance.pk)

        def observe_date(sender, instance, **kwargs):
            dates.append(instance.pk)

        post_init.connect(observe_pool, sender=CapacityPool)
        post_init.connect(observe_date, sender=Occurrence)
        try:
            response = self.client.get(f"/api/v1/activities/{activity.pk}/")
        finally:
            post_init.disconnect(observe_pool, sender=CapacityPool)
            post_init.disconnect(observe_date, sender=Occurrence)
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(len(data["occurrences"]), 50)
        self.assertTrue(data["occurrences_page"]["has_more"])
        visible = {row["id"] for row in data["occurrences"]}
        self.assertEqual(visible, {str(row.pk) for row in occurrences[:50]})
        expected = {str(general.pk), *(
            str(pool.pk) for pool in pools if str(pool.occurrence_id) in visible
        )}
        self.assertEqual({row["id"] for row in data["capacity"]}, expected)
        self.assertTrue(all(row["state"] == "available" for row in data["capacity"]))
        print(
            f"CAPACITY_ACTIVITY returned={len(expected)} loaded={len(materialized)} "
            f"dates_loaded={len(dates)}"
        )
        self.assertEqual({str(pk) for pk in materialized}, expected)
        self.assertEqual(len(materialized), len(expected))
        self.assertEqual(len(dates), 51)
        self.assertEqual(set(dates), {row.pk for row in occurrences[:51]})

    def test_occurrence_without_own_pool_loads_only_general_capacity(self):
        activity, occurrences = self._activity(80)
        general = CapacityPool.objects.create(
            activity=activity, label="General", total_quantity=20,
        )
        CapacityPool.objects.bulk_create([
            CapacityPool(
                activity=activity, occurrence=row, label="Limited", total_quantity=5,
            )
            for row in occurrences[2:]
        ])
        # Inactive own pool must NOT cause fallback to general capacity.
        inactive = CapacityPool.objects.create(
            activity=activity, occurrence=occurrences[1], label="Inactive",
            total_quantity=5, is_active=False,
        )
        materialized = []

        def observe_pool(sender, instance, **kwargs):
            materialized.append(instance.pk)

        post_init.connect(observe_pool, sender=CapacityPool)
        try:
            fallback = self.client.get(f"/api/v1/occurrences/{occurrences[0].pk}/")
            fallback_loaded = materialized[:]
            materialized.clear()
            direct = self.client.get(f"/api/v1/occurrences/{occurrences[1].pk}/")
        finally:
            post_init.disconnect(observe_pool, sender=CapacityPool)
        self.assertEqual(fallback.status_code, 200)
        self.assertEqual(direct.status_code, 200)
        self.assertEqual(
            [row["id"] for row in fallback.json()["data"]["capacity"]],
            [str(general.pk)],
        )
        self.assertEqual(direct.json()["data"]["capacity"], [])
        self.assertEqual(materialized, [inactive.pk])
        print(f"CAPACITY_OCCURRENCE returned=1 loaded={len(fallback_loaded)}")
        self.assertEqual(fallback_loaded, [general.pk])
