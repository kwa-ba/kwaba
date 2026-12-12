# Single referential of the places (harmonisation of 26 November 2026, lot 4: T-H8): a handover place may be an airport
# of the transfers. The obvious ones are linked: a place whose name says « aéroport » in the town of exactly one
# airport (« Aéroport de Lomé » → LFW). Reads the airports of the module transferts, writes only this module's table.
import unicodedata

from django.db import migrations, models


def _simple(texte: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', (texte or '').lower()) if unicodedata.category(c) != 'Mn')


def lier(apps, schema_editor):
    Lieu = apps.get_model('locations', 'LieuRemiseModel')
    Aeroport = apps.get_model('transferts', 'AeroportModel')
    par_ville = {}
    for code, ville in Aeroport.objects.values_list('code', 'ville'):
        par_ville.setdefault(_simple(ville), []).append(code)
    for lieu in Lieu.objects.filter(aeroport_code=''):
        codes = par_ville.get(_simple(lieu.ville), [])
        if 'aeroport' in _simple(lieu.nom) and len(codes) == 1:
            lieu.aeroport_code = codes[0]
            lieu.save(update_fields=['aeroport_code'])


class Migration(migrations.Migration):

    dependencies = [
        ('locations', '0015_cycle_unifie'),
        ('transferts', '0013_cycle_unifie'),
    ]

    operations = [
        migrations.AddField(
            model_name='lieuremisemodel',
            name='aeroport_code',
            field=models.CharField(blank=True, db_default='', db_index=True, default='', max_length=3),
        ),
        # Back: the column goes with its links
        migrations.RunPython(lier, migrations.RunPython.noop),
    ]
