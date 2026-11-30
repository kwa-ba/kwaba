# F-08 (demande finale mobilité du 30 novembre 2026): the board and lodging of a driver abroad is set by an agent on
# each booking, never by a flat rate per night. The parameter at 0 F « à valider » is switched off.
from django.db import migrations

CLE = 'transfert_nuitee_chauffeur'
MOTIF = 'Demande finale mobilité du 30 novembre 2026 (F-08) : logement et repas fixés à la réservation'


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = %s', [CLE])
        c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                  'SELECT cle, valeur, valeur, now(), %s FROM finance_parametre WHERE cle = %s', [MOTIF, CLE])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = true WHERE cle = %s', [CLE])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0030_mobilite_delai_grace'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
