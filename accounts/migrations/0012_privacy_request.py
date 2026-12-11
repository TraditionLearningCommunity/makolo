import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0011_merge_20261104_1006")]

    operations = [
        migrations.CreateModel(
            name="PrivacyRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("topic", models.CharField(choices=[
                    ("access", "Accès à mes données"),
                    ("rectification", "Rectification de mes données"),
                    ("deletion", "Suppression de mon compte ou de mes données"),
                    ("restriction", "Limitation ou opposition à un traitement"),
                    ("other", "Autre question"),
                ], max_length=20)),
                ("contact_email", models.EmailField(max_length=254)),
                ("message", models.TextField(blank=True, max_length=2000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("closed_at", models.DateTimeField(blank=True, null=True)),
                ("resolution", models.TextField(blank=True, max_length=2000)),
                ("requester", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="privacy_requests", to=settings.AUTH_USER_MODEL,
                )),
                ("closed_by", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="closed_privacy_requests", to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                "ordering": ["created_at", "id"],
                "indexes": [models.Index(fields=["closed_at", "created_at"], name="acct_privacy_queue_idx")],
            },
        ),
    ]
