from django.db import migrations, models

OBJECTS = ('reservation_id', 'transfert_id', 'don_id', 'location_id', 'billet_id')


def exactly_one(names):
    condition = models.Q()
    for filled in names:
        condition |= models.Q(**{f'{name}__isnull': name != filled for name in names})
    return models.CheckConstraint(condition=condition, name='paiement_un_seul_objet')


class Migration(migrations.Migration):
    """Orders of tickets paid online (ADR-092)."""

    dependencies = [
        ('paiements', '0020_payment_issue'),
    ]

    operations = [
        migrations.AddField(
            model_name='paiementmodel',
            name='billet_id',
            field=models.UUIDField(blank=True, db_index=True, null=True),
        ),
        migrations.AddField(
            model_name='remboursementmodel',
            name='billet_id',
            field=models.UUIDField(blank=True, db_index=True, null=True),
        ),
        migrations.RemoveConstraint(model_name='paiementmodel', name='paiement_un_seul_objet'),
        migrations.AddConstraint(model_name='paiementmodel', constraint=exactly_one(OBJECTS)),
    ]
