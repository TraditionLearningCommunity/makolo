from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("sharing", "0008_inbound_capture_bundle"),
    ]

    operations = [
        migrations.RenameIndex(
            model_name="inboundcapturebundle",
            old_name="sharing_bundle_owner_received_idx",
            new_name="sharing_bundle_recv_idx",
        ),
    ]
