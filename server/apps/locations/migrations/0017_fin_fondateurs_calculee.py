# F-03 (demande finale mobilité du 30 novembre 2026): the end of the Founders Programme is the start + 6 months,
# computed from now on; the ends already entered are aligned on it.
import calendar
from datetime import date

from django.db import migrations


def _fin(debut):
    rang = debut.month - 1 + 6
    annee, mois = debut.year + rang // 12, rang % 12 + 1
    return date(annee, mois, min(debut.day, calendar.monthrange(annee, mois)[1]))


def aligner(apps, schema_editor):
    Modele = apps.get_model('locations', 'PartenaireLocationModel')
    for objet in Modele.objects.filter(fondateur_debut__isnull=False):
        fin = _fin(objet.fondateur_debut)
        if objet.fondateur_fin != fin:
            objet.fondateur_fin = fin
            objet.save(update_fields=['fondateur_fin'])


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0016_lieux_unifies'),
    ]

    operations = [
        migrations.RunPython(aligner, migrations.RunPython.noop),
    ]
