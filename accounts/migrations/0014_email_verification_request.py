from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("accounts", "0013_google_native_challenge")]
    operations = [
        migrations.CreateModel(
            name="EmailVerificationRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("digest", models.CharField(max_length=64, null=True, unique=True)),
                ("fingerprint", models.CharField(blank=True, max_length=64)),
                ("expires_at", models.DateTimeField()),
                ("last_requested_at", models.DateTimeField()),
                ("window_started_at", models.DateTimeField()),
                ("request_count", models.PositiveSmallIntegerField(default=0)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
