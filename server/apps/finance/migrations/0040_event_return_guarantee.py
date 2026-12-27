# Guarantee of a return from an event (ADR-083): when the driver is considered absent, and the taxi paid back.
# Read by apps.transferts.return_guarantee, changed in Finance → Paramètres.
from django.db import migrations

MOTIF = "Retour garanti après un événement : garantie (ADR-083, 27 décembre 2026)"
PARAMETRES = [
    ('retour_garantie_retard_minutes', 45, 'minutes', 'delai',
     "Retour garanti : retard à partir duquel le chauffeur est absent (minutes)"),
    ('retour_garantie_taxi_plafond', 10000, 'fcfa', 'plafond',
     "Retour garanti : plafond du taxi remboursé sur justificatif"),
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
        ('finance', '0039_event_return_waiting'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
