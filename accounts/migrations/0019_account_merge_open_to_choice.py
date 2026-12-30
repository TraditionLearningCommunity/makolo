import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0018_account_merge_security_epoch'),
    ]

    operations = [
        migrations.CreateModel(
            name='AccountMergeOpenToChoice',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('open_to_id', models.UUIDField()),
                ('sequence', models.PositiveIntegerField()),
                ('scope_fingerprint', models.CharField(max_length=64)),
                ('disposition', models.CharField(choices=[('exclude', 'Ne pas proposer le transfert'), ('request_review', 'Soumettre à examen propriétaire')], max_length=24)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('participant', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='open_to_choices', to='accounts.accountmergeparticipant')),
            ],
            options={
                'constraints': [
                    models.UniqueConstraint(fields=('participant', 'open_to_id', 'sequence'), name='acct_merge_open_to_seq_unique'),
                    models.CheckConstraint(condition=models.Q(sequence__gt=0), name='acct_merge_open_to_seq_positive'),
                    models.CheckConstraint(condition=models.Q(disposition__in=['exclude', 'request_review']), name='acct_merge_open_to_choice_valid'),
                ],
            },
        ),
    ]
