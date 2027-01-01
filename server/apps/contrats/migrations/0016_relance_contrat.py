from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('contrats', '0015_charte_sans_lien_direct'),
    ]

    operations = [
        migrations.CreateModel(
            name='RelanceContratModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('hote_id', models.UUIDField(unique=True)),
                ('envoyee_le', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'verbose_name': 'Relance de contrat',
                'verbose_name_plural': 'Relances de contrat',
                'db_table': 'contrats_relance',
            },
        ),
    ]
