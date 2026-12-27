# Return from an event (ADR-083): when it can be booked and how long after the event it can leave.
# Read by apps.transferts.event_returns, changed in Finance → Paramètres.
from django.db import migrations

MOTIF = "Retour garanti après un événement : réservation (ADR-083, 27 décembre 2026)"
PARAMETRES = [
    ('retour_evenement_delai_heures', 24, 'heures', 'delai',
     "Retour d'événement : délai minimum entre la réservation et le départ (heures)"),
    ('retour_evenement_apres_fin_heures', 3, 'heures', 'delai',
     "Retour d'événement : dernier départ après la fin de l'événement (heures)"),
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
        ('finance', '0037_return_ride_night_bonus'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
