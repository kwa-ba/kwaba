# Airports abroad (Cotonou, Ouagadougou, Bamako, Niamey): kept, but their booking is closed until their real prices
# are validated and the cross-border framework checked by the lawyer (decision of 28 November 2026, T-H9); the team
# opens them from the back-office.
from django.db import migrations, models


def fermer_etranger(apps, schema_editor):
    apps.get_model('transferts', 'AeroportModel').objects.exclude(pays='TG').update(reservation_ouverte=False)


def rouvrir(apps, schema_editor):
    apps.get_model('transferts', 'AeroportModel').objects.update(reservation_ouverte=True)


class Migration(migrations.Migration):

    dependencies = [
        ('transferts', '0010_dossiers_partenaires'),
    ]

    operations = [
        migrations.AddField(
            model_name='aeroportmodel',
            name='reservation_ouverte',
            field=models.BooleanField(db_default=True, default=True),
        ),
        migrations.RunPython(fermer_etranger, rouvrir),
    ]
