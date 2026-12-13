import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0014_email_verification_request")]

    operations = [
        migrations.CreateModel(
            name="AccountMergeRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("status", models.CharField(choices=[("open", "En préparation"), ("cancelled", "Annulée"), ("declined", "Refusée")], default="open", max_length=16)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("closed_at", models.DateTimeField(blank=True, null=True)),
                ("target", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="account_merges_targeted", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=(
                            models.Q(status="open", closed_at__isnull=True)
                            | models.Q(status__in=["cancelled", "declined"], closed_at__isnull=False)
                        ),
                        name="acct_merge_req_closed_shape",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="AccountMergeParticipant",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("consented_at", models.DateTimeField(blank=True, null=True)),
                ("consent_fingerprint", models.CharField(blank=True, default="", max_length=64)),
                ("request", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="participants", to="accounts.accountmergerequest")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="merge_participations", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=["request", "user"], name="acct_merge_participant_unique"),
                    models.CheckConstraint(
                        condition=(
                            models.Q(consented_at__isnull=True, consent_fingerprint="")
                            | (models.Q(consented_at__isnull=False) & ~models.Q(consent_fingerprint=""))
                        ),
                        name="acct_merge_consent_shape",
                    ),
                ],
            },
        ),
    ]
