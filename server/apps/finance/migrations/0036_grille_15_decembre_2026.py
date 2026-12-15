# Price grid of 15 December 2026 (decision of the associates): individual host 10 % (was 8 %), Founders Programme 8 %
# (was 5 %) for 3 months (was 6). Hotel 12 %, traveller's fees 6 % / 3 % and transfers 15 % do not change.
# A value is changed only if it is still the former one (a value the team changed since is kept), with its history:
# the bookings already made keep their frozen amounts, and the founders already in the programme keep their dates.
from django.db import migrations

MOTIF = 'Grille tarifaire du 15 décembre 2026 (décision des associés)'
CHANGEMENTS = [
    # (key, former value, new value)
    ('commission_hote', 8, 10),
    ('commission_hote_fondateur', 5, 8),
    ('fondateurs_duree_mois', 6, 3),
]


def _changer(schema_editor, sens):
    with schema_editor.connection.cursor() as c:
        for cle, ancien, nouveau in CHANGEMENTS:
            avant, apres = (ancien, nouveau) if sens == 'apply' else (nouveau, ancien)
            c.execute('UPDATE finance_parametre SET valeur = %s, maj_le = now() WHERE cle = %s AND valeur = %s',
                      [apres, cle, avant])
            if c.rowcount:
                c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                          'VALUES (%s, %s, %s, now(), %s)',
                          [cle, avant, apres, MOTIF if sens == 'apply' else f'Retour arrière : {MOTIF}'])


def apply(apps, schema_editor):
    _changer(schema_editor, 'apply')


def revert(apps, schema_editor):
    _changer(schema_editor, 'revert')


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0035_terrain_delais_missions'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
