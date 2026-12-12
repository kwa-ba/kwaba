# Demande finale mobilité du 30 novembre 2026, lot C: the roadworthiness test tolerated 7 days with an appointment
# (decision 15, F-14), the criminal record receipt (original within 30 days, F-16), and the accents put back in the
# labels of the mobility settings (F-17).
from django.db import migrations

MOTIF = 'Demande finale mobilité du 30 novembre 2026 (lot C : F-14, F-16, F-17)'
PARAMETRES = [
    ('visite_technique_tolerance_jours', 7, 'jours', 'delai',
     "Véhicule : jours en ligne après la fin de la visite technique, seulement avec une date de rendez-vous"),
    ('casier_recepisse_delai_jours', 30, 'jours', 'delai',
     "Chauffeur : délai pour remettre l'original du casier judiciaire après le récépissé"),
]
LIBELLES = {
    'commission_vehicule': 'Commission du propriétaire de véhicule',
    'commission_vehicule_fidele': 'Propriétaire Fidèle, après 20 locations',
    'commission_vehicule_fondateur': '20 premiers propriétaires, 6 mois',
    'chauffeur_prix_jour': 'Prix du chauffeur par jour, payé par le client',
    'chauffeur_prime_pays': 'Prime de déplacement dans le pays, au chauffeur',
    'chauffeur_prime_hors_pays': 'Prime de déplacement hors du pays, au chauffeur',
    'transfert_part_chauffeur': 'Part du chauffeur partenaire, Grand Lomé',
    'caution_vehicule_plafond': 'Location sans chauffeur : plafond de la caution',
    'caution_vehicule_jours': 'Caution standard, en journées de location',
    'penalite_carburant': 'Supplément carburant manquant',
    'penalite_retard_horaire': 'Retard par heure au-delà de 30 min',
    'forfait_remise_cles': 'Forfait remise des clés',
    'direct_vehicule': 'Lien Kwa-Ba Direct, propriétaire',
    'transfert_nuitee_chauffeur': 'Transfert transfrontalier : logement et repas du chauffeur par nuitée (fixés à la réservation)',
}


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        for cle, valeur, unite, categorie, libelle in PARAMETRES:
            c.execute("INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, actif, "
                      "maj_le) VALUES (%s, %s, %s, %s, NULL, %s, %s, true, now()) ON CONFLICT (cle) DO UPDATE SET "
                      "actif = true", [cle, valeur, unite, categorie, libelle, MOTIF])
            c.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                      'VALUES (%s, NULL, %s, now(), %s)', [cle, valeur, MOTIF])
        for cle, libelle in LIBELLES.items():
            c.execute('UPDATE finance_parametre SET libelle = %s WHERE cle = %s', [libelle, cle])


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = ANY(%s)', [[p[0] for p in PARAMETRES]])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0033_cloture_auto_heures'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
