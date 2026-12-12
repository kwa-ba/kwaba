# F-04 / F-05 (demande finale mobilité du 30 novembre 2026): the arrival zones of the transfers, from the shared
# referential (the same codes as Evasion), all open: a zone is booked only with a price and a driver's part. The
# prices copied on Lomé for the airports abroad are taken off (Cotonou will get its own, entered by the team; Bamako,
# Niamey and Ouagadougou stay closed).
from django.db import migrations

ZONES = ['grand_lome', 'lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho']


def apply(apps, schema_editor):
    Zone = apps.get_model('transferts', 'ZoneTransfertModel')
    for ordre, code in enumerate(ZONES):
        Zone.objects.get_or_create(code=code, defaults={'ordre': ordre, 'actif': True})
    Tarif = apps.get_model('transferts', 'TarifTransfertModel')
    Tarif.objects.exclude(aeroport__pays='TG').update(actif=False)


def revert(apps, schema_editor):
    Tarif = apps.get_model('transferts', 'TarifTransfertModel')
    Tarif.objects.exclude(aeroport__pays='TG').filter(zone='grand_lome').update(actif=True)


class Migration(migrations.Migration):

    dependencies = [
        ('transferts', '0015_zones_et_logement'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
