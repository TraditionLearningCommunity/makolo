from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("notifications", "0005_push_endpoint_device_name")]
    operations = [
        migrations.AddField(
            model_name="pushendpoint", name="registration_generation",
            field=models.PositiveBigIntegerField(default=1),
        ),
    ]
