# Cleaning fee set by the host (17 December 2026), within the range of the listing's type. The listings already
# published keep what they charged until now: the scale of their type (the team's amount, else the default one); a
# hotel, a serviced residence or a hostel never charges any.
from django.db import migrations, models

# Default scale of apps/paiements/tarifs.py on 17 December 2026 (written here: a migration must not follow later code)
GRILLE = {'chambre_privee': 3000, 'studio': 5000, 'appartement': 7500, 'maison_entiere': 10000, 'villa': 15000}


def reprendre_le_bareme(apps, schema_editor):
    Hebergement = apps.get_model('hebergements', 'HebergementModel')
    FraisMenage = apps.get_model('paiements', 'FraisMenageModel')
    bareme = {**GRILLE, **{code: montant for code, montant in FraisMenage.objects.values_list('type_logement', 'montant')
                           if code in GRILLE}}
    for code, montant in bareme.items():
        # Archived listings too: a booking computed again from its listing finds the same amount
        Hebergement._base_manager.filter(type=code).update(frais_menage=montant)


class Migration(migrations.Migration):
    dependencies = [
        ('hebergements', '0026_blocagemodel_uid_externe_and_more'),
        ('paiements', '0017_fourchette_menage'),
    ]
    operations = [
        migrations.AddField(
            model_name='hebergementmodel', name='frais_menage',
            field=models.PositiveIntegerField(default=0, db_default=0, help_text='Frais de ménage (FCFA), choisis par l’hôte'),
        ),
        migrations.RunPython(reprendre_le_bareme, migrations.RunPython.noop),
    ]
