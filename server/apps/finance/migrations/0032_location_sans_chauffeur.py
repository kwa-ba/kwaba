# Self-drive rental open at launch (demande finale mobilité du 30 novembre 2026, R11, F-10, F-11): the deposit cap,
# the halved deposit of a loyal customer, the driver's age and licence, the withholdings computed from the return
# check-in report (lateness, fuel), the contestation period, the photos of the check-in report and of a vehicle.
# Read everywhere, changed in Finance → Paramètres (shown in Mobilité → Tarifs & règles).
from django.db import migrations

MOTIF = 'Demande finale mobilité du 30 novembre 2026 (R11, F-10, F-11) : location sans chauffeur'
PARAMETRES = [
    ('caution_vehicule_plafond', 100000, 'fcfa', 'plafond', 'Location sans chauffeur : plafond de la caution'),
    ('caution_fidele_nb_locations', 3, 'code', 'seuil',
     'Location sans chauffeur : locations sans incident pour la caution réduite (client fidèle)'),
    ('caution_fidele_reduction', 50, 'pourcentage', 'seuil', 'Location sans chauffeur : réduction de la caution du client fidèle'),
    ('conducteur_age_min', 23, 'code', 'seuil', 'Location sans chauffeur : âge minimum du conducteur (ans)'),
    ('conducteur_anciennete_permis', 2, 'code', 'seuil', 'Location sans chauffeur : ancienneté minimum du permis (ans)'),
    ('retard_tolerance_minutes', 30, 'code', 'seuil', 'Location sans chauffeur : retard toléré au retour (minutes)'),
    ('retard_pct_heure', 10, 'pourcentage', 'seuil', 'Location sans chauffeur : retenue par heure de retard (% du prix par jour)'),
    ('retard_seuil_journee_heures', 3, 'heures', 'delai',
     'Location sans chauffeur : au-delà de ce retard, une journée entière est retenue'),
    ('carburant_forfait_service', 2000, 'fcfa', 'forfait',
     'Location sans chauffeur : forfait de service ajouté au carburant manquant'),
    ('contestation_retenue_heures', 72, 'heures', 'delai', 'Location sans chauffeur : délai de contestation d\'une retenue'),
    ('etat_des_lieux_photos_min', 5, 'code', 'seuil',
     'Location sans chauffeur : photos obligatoires de l\'état des lieux (plus un gros plan de chaque défaut)'),
    ('vehicule_photos_min_publication', 4, 'code', 'seuil',
     'Véhicule : photos minimum pour la mise en ligne (8 recommandées)'),
]


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        for cle, valeur, unite, categorie, libelle in PARAMETRES:
            c.execute("INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, "
                      "actif, maj_le) VALUES (%s, %s, %s, %s, 'VOITURE_SANS', %s, %s, true, now()) "
                      "ON CONFLICT (cle) DO UPDATE SET actif = true", [cle, valeur, unite, categorie, libelle, MOTIF])
            c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                      'VALUES (%s, NULL, %s, now(), %s)', [cle, valeur, MOTIF])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = ANY(%s)', [[p[0] for p in PARAMETRES]])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0031_nuitee_chauffeur_fixee_a_la_reservation'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
