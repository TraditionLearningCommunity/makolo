from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("sharing", "0009_rename_inbound_capture_bundle_index"),
        ("space_assets", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="inboundcapture",
            name="absorbed_space_document",
            field=models.OneToOneField(
                blank=True, null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="inbound_capture_origin",
                to="space_assets.spacedocument",
            ),
        ),
    ]
