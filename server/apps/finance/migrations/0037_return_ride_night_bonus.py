# Return from an event (ADR-083): the bonus of a ride by night, paid in full to the driver, and the hours of the night.
# Read by apps.transferts.night, changed in Finance → Paramètres.
from django.db import migrations

MOTIF = "Retour garanti après un événement : prime de nuit (ADR-083, 27 décembre 2026)"
PARAMETRES = [
    ('transfert_nuit_prime', 2000, 'fcfa', 'forfait',
     "Retour d'événement : prime de nuit, versée en entier au chauffeur"),
    ('transfert_nuit_debut_heure', 22, 'heures', 'seuil', "Retour d'événement : heure où la nuit commence (0 à 23)"),
    ('transfert_nuit_fin_heure', 6, 'heures', 'seuil', "Retour d'événement : heure où la nuit finit (0 à 23)"),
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
        ('finance', '0036_grille_15_decembre_2026'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
