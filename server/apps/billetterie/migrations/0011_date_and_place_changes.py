import uuid

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('billetterie', '0010_main_phone'),
    ]

    operations = [
        migrations.AddField('householdmodel', 'warned_at', models.DateTimeField(blank=True, null=True)),
        migrations.AddField('ordermodel', 'language', models.CharField(default='fr', max_length=5)),
        migrations.AddField('ordermodel', 'warned_at', models.DateTimeField(blank=True, null=True)),
        migrations.AddField('ordermodel', 'warning_failures', models.PositiveSmallIntegerField(default=0)),
        migrations.AddField('ordermodel', 'refund_asked_at', models.DateTimeField(blank=True, null=True)),
        # No event could change before: the recordings already there say the right date
        migrations.AddField('voicemodel', 'created_at',
                            models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
                            preserve_default=False),
        migrations.CreateModel(
            name='EventChangeModel',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('former', models.JSONField()),
                ('made_at', models.DateTimeField()),
                ('made_by_id', models.UUIDField(blank=True, null=True)),
                ('event', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='changes',
                                            to='billetterie.eventmodel')),
            ],
            options={'ordering': ['made_at']},
        ),
    ]
