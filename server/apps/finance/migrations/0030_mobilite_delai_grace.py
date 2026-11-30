# R4 (demande finale mobilité du 30 novembre 2026, F-02): the grace period of the mobility partners is for the tests
# only. Off by default and in production: a partner is online only at the « Publié » step. The team may switch it on
# in the preprod (Finance → Paramètres).
from django.db import migrations

MOTIF = 'Demande finale mobilité du 30 novembre 2026 (R4, F-02) : délai de grâce réservé aux tests'
PARAMETRES = [
    ('mobilite_delai_grace_actif', 0, 'code', 'seuil',
     'Mobilité : délai de grâce des partenaires (1 = actif, pour les tests ; 0 en production)'),
]


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        for cle, valeur, unite, categorie, libelle in PARAMETRES:
            c.execute("INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, "
                      "actif, maj_le) VALUES (%s, %s, %s, %s, NULL, %s, %s, true, now()) "
                      "ON CONFLICT (cle) DO UPDATE SET actif = true", [cle, valeur, unite, categorie, libelle, MOTIF])
            c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                      'VALUES (%s, NULL, %s, now(), %s)', [cle, valeur, MOTIF])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = ANY(%s)', [[p[0] for p in PARAMETRES]])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0029_transfert_marge_nuitee'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
