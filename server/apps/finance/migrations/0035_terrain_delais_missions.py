# Agent space: the time given to handle each kind of field mission, from the request. Past it, the mission shows as
# overdue and comes first in the queue. Read by apps.terrain, changed in Finance → Paramètres.
from django.db import migrations

MOTIF = 'Espace agent : échéance des missions de terrain (10 décembre 2026)'
PARAMETRES = [
    ('terrain_delai_piece_heures', 24, "Espace agent : délai pour contrôler une pièce d'identité (heures)"),
    ('terrain_delai_photos_heures', 48, 'Espace agent : délai pour contrôler des photos ajoutées (heures)'),
    ('terrain_delai_logement_heures', 72, 'Espace agent : délai pour visiter un logement (heures)'),
]


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        for cle, valeur, libelle in PARAMETRES:
            c.execute("INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, "
                      "actif, maj_le) VALUES (%s, %s, 'heures', 'delai', NULL, %s, %s, true, now()) "
                      "ON CONFLICT (cle) DO UPDATE SET actif = true", [cle, valeur, libelle, MOTIF])
            c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                      'VALUES (%s, NULL, %s, now(), %s)', [cle, valeur, MOTIF])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = ANY(%s)', [[p[0] for p in PARAMETRES]])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0034_mobilite_lot_c'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
