# Return from an event (ADR-083): waiting time included. Read by apps.transferts.trips, changed in Finance → Paramètres.
from django.db import migrations

MOTIF = "Retour garanti après un événement : attente incluse (ADR-083, 27 décembre 2026)"
PARAMETRES = [
    ('retour_evenement_attente_minutes', 30, 'minutes', 'delai',
     "Retour d'événement : attente du chauffeur incluse dans le prix (minutes)"),
]


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        for cle, valeur, unite, categorie, libelle in PARAMETRES:
            c.execute("INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, "
                      "actif, maj_le) VALUES (%s, %s, %s, %s, 'TRANSFERT', %s, %s, true, now()) "
                      "ON CONFLICT (cle) DO UPDATE SET actif = true", [cle, valeur, unite, categorie, libelle, MOTIF])
            c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                      'VALUES (%s, NULL, %s, now(), %s)', [cle, valeur, MOTIF])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = ANY(%s)', [[p[0] for p in PARAMETRES]])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0038_event_return_booking'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
