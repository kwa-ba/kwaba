from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('billetterie', '0011_date_and_place_changes'),
    ]

    operations = [
        migrations.AddField('ordermodel', 'sent_at', models.DateTimeField(blank=True, null=True)),
        migrations.AddField('ordermodel', 'send_asked_at', models.DateTimeField(blank=True, null=True)),
        migrations.AddField('ordermodel', 'sending_failures', models.PositiveSmallIntegerField(default=0)),
        migrations.AddIndex('ordermodel', models.Index(fields=['email'], name='billetterie_order_email')),
    ]
