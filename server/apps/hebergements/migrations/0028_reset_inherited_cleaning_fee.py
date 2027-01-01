# Cleaning fee of the older listings back to 0 (1 January 2027). Migration 0027 gave every listing of the time the scale
# of its type, which its host never chose. Only a listing created before 0027 ran and still at that exact amount is
# reset: a fee typed since by the host stays. The bookings keep their own frozen amount.
from django.db import migrations
from django.db.migrations.recorder import MigrationRecorder

# Default scale written by 0027 (written here: a migration must not follow later code)
SCALE = {'chambre_privee': 3000, 'studio': 5000, 'appartement': 7500, 'maison_entiere': 10000, 'villa': 15000}


def reset_inherited_fee(apps, schema_editor):
    Hebergement = apps.get_model('hebergements', 'HebergementModel')
    FraisMenage = apps.get_model('paiements', 'FraisMenageModel')
    inherited_at = (MigrationRecorder(schema_editor.connection).migration_qs
                    .filter(app='hebergements', name='0027_frais_menage_hote').values_list('applied', flat=True).first())
    if inherited_at is None:
        return
    team = dict(FraisMenage.objects.values_list('type_logement', 'montant'))
    for code, default in SCALE.items():
        # Archived listings too, as in 0027
        Hebergement._base_manager.filter(
            type=code, created_at__lt=inherited_at, frais_menage__in={default, team.get(code, default)},
        ).update(frais_menage=0)


class Migration(migrations.Migration):
    dependencies = [
        ('hebergements', '0027_frais_menage_hote'),
        ('paiements', '0017_fourchette_menage'),
    ]
    operations = [migrations.RunPython(reset_inherited_fee, migrations.RunPython.noop)]
