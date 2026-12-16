# Price grid of 15 December 2026 (decision of the associates): individual host 10 % (was 8 %), Founders Programme 8 %
# (was 5 %, 3 months instead of 6). The rates in force are the row the team sets on the Tarifs page: a rate still at
# its former value takes the new one; a rate the team changed since is kept. The bookings already made keep their
# frozen amounts. The referential of the finance module changes with them (finance 0036).
from decimal import Decimal

from django.db import migrations, models

CHANGEMENTS = [
    # (field, former rate, new rate)
    ('commission_particulier', Decimal('0.08'), Decimal('0.10')),
    ('commission_fondateur', Decimal('0.05'), Decimal('0.08')),
]


def _changer(apps, sens):
    Reglages = apps.get_model('paiements', 'ReglagesTarifsModel')
    for champ, ancien, nouveau in CHANGEMENTS:
        avant, apres = (ancien, nouveau) if sens == 'apply' else (nouveau, ancien)
        Reglages.objects.filter(**{champ: avant}).update(**{champ: apres})


def apply(apps, schema_editor):
    _changer(apps, 'apply')


def revert(apps, schema_editor):
    _changer(apps, 'revert')


class Migration(migrations.Migration):

    dependencies = [
        ('paiements', '0015_payout_account_change'),
        ('finance', '0036_grille_15_decembre_2026'),
    ]

    operations = [
        migrations.AlterField(
            model_name='reglagestarifsmodel',
            name='commission_particulier',
            field=models.DecimalField(decimal_places=4, default=Decimal('0.10'), max_digits=5),
        ),
        migrations.AlterField(
            model_name='reglagestarifsmodel',
            name='commission_fondateur',
            field=models.DecimalField(decimal_places=4, default=Decimal('0.08'), max_digits=5),
        ),
        migrations.AlterField(
            model_name='conditionshotemodel',
            name='fondateur_debut',
            field=models.DateField(blank=True, help_text='Programme Fondateurs : premier jour à 8 %', null=True),
        ),
        migrations.AlterField(
            model_name='conditionshotemodel',
            name='fondateur_fin',
            field=models.DateField(blank=True, help_text='Programme Fondateurs : dernier jour à 8 % (3 mois)', null=True),
        ),
        migrations.RunPython(apply, revert),
    ]
