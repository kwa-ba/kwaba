# Transfers split by role (harmonisation of 26 November 2026, lot 4): the owner sets the price of their vehicle within
# a band around the Kwa-Ba fare (decision 5, T-H25: ± 20 %), and a cross-border driver is paid board and lodging per
# night (decision 7, T-H14: amount to validate, 0 until then).
from django.db import migrations

MOTIF = 'Décisions des associés du 26 novembre 2026 : prix de transfert et part du chauffeur transfrontalier'
PARAMETRES = [
    ('transfert_marge_proprio', 20, 'pourcentage', 'tarif',
     'Transfert : écart permis du prix du propriétaire autour du barème Kwa-Ba'),
    ('transfert_nuitee_chauffeur', 0, 'fcfa', 'forfait',
     'Transfert transfrontalier : logement et repas du chauffeur par nuitée (a valider)'),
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
        ('finance', '0028_niveaux_chauffeurs_livre'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
