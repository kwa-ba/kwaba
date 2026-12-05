# Drafts of the partners' wizards (driver, owner, new vehicle), resumed on any device.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('mobilite', '0003_workflow_publication'),
    ]

    operations = [
        migrations.CreateModel(
            name='BrouillonParcoursModel',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('compte_id', models.UUIDField()),
                ('parcours', models.CharField(choices=[('chauffeur', 'Chauffeur'), ('proprietaire', 'Propriétaire'), ('vehicule', 'Véhicule')], max_length=12)),
                ('donnees', models.JSONField(blank=True, default=dict)),
                ('etape', models.CharField(blank=True, default='', max_length=30)),
                ('modifie_le', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Brouillon de parcours partenaire',
                'db_table': 'mobilite_brouillon_parcours',
                'constraints': [models.UniqueConstraint(fields=('compte_id', 'parcours'), name='brouillon_parcours_unique')],
            },
        ),
    ]
