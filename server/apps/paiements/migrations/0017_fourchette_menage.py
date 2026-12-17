# Cleaning fee set by the host (17 December 2026): the team sets, by listing type, the range within which the host
# chooses the fee of their listing. Empty bounds: half and twice the suggested amount (tarifs.fourchette_par_defaut).
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('paiements', '0016_grille_15_decembre_2026')]
    operations = [
        migrations.AddField(
            model_name='fraismenagemodel', name='minimum',
            field=models.PositiveIntegerField(blank=True, null=True, help_text="Minimum que l'hôte peut demander (FCFA)"),
        ),
        migrations.AddField(
            model_name='fraismenagemodel', name='maximum',
            field=models.PositiveIntegerField(blank=True, null=True, help_text="Maximum que l'hôte peut demander (FCFA)"),
        ),
        migrations.AlterField(
            model_name='fraismenagemodel', name='montant',
            field=models.PositiveIntegerField(help_text='Montant conseillé, FCFA par séjour et par logement'),
        ),
    ]
