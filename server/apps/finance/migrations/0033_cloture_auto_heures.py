# Automatic end of the rides and rentals (demande finale mobilité du 30 novembre 2026, F-12, decision 16): without
# the mission end code, a ride or a rental is closed « Terminée » this many hours after its planned end; its payouts
# wait for an agent's confirmation.
from django.db import migrations

MOTIF = 'Demande finale mobilité du 30 novembre 2026 (F-12, décision 16) : clôture automatique des courses'
CLE = 'cloture_auto_heures'


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute("INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, actif, "
                  "maj_le) VALUES (%s, 24, 'heures', 'delai', NULL, %s, %s, true, now()) ON CONFLICT (cle) DO UPDATE "
                  "SET actif = true", [CLE, 'Mobilité : clôture automatique d\'une course ou d\'une location sans code '
                                            'de fin de mission, après la fin prévue', MOTIF])
        c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                  'VALUES (%s, NULL, 24, now(), %s)', [CLE, MOTIF])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = %s', [CLE])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0032_location_sans_chauffeur'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
