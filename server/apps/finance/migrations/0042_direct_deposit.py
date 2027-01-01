# Deposit handed directly to the host or the owner (ADR-095): the values of the new scale of the terms of sale that
# differ from the deposit held by Kwa-Ba, the contestation period of a vehicle withholding (7 days), and the driver's
# extra hour. The former keys keep their values: the terms in force and the deposits already held still read them.
from django.db import migrations

MOTIF = 'Caution en remise directe, CGV v2 (ADR-095, 1er janvier 2027)'
NEW = [
    ('direct_deposit_ceiling_nights', 1, 'nuits', 'plafond', 'COURTE_DUREE',
     "Caution (remise directe à l'hôte) : plafond en nuits, 0 = pas de plafond en nuits"),
    ('direct_deposit_ceiling_fcfa', 50000, 'fcfa', 'plafond', 'COURTE_DUREE',
     "Caution (remise directe à l'hôte) : plafond absolu"),
    ('direct_deposit_return_hours', 48, 'heures', 'delai', 'COURTE_DUREE',
     "Caution (remise directe à l'hôte) : délai maximal de restitution par l'hôte après le départ"),
    ('direct_deposit_reply_hours', 72, 'heures', 'delai', 'COURTE_DUREE',
     "Caution (remise directe à l'hôte) : délai de réponse du client à un dommage déclaré"),
    ('chauffeur_heure_sup', 1000, 'fcfa', 'tarif', 'VOITURE_CH', 'Heure supplémentaire du chauffeur'),
]
LABELS = {
    'caution_pct_reco': ("Caution séquestrée : taux proposé à l'hôte",
                         "Caution (remise directe au prestataire) : taux proposé à l'hôte"),
    'caution_pct_plafond': ('Caution séquestrée : taux maximal du prix des nuitées',
                            'Caution (remise directe au prestataire) : taux maximal du prix des nuitées'),
    'caution_pct_alerte': ("Caution séquestrée : avertissement à l'hôte au-delà",
                           "Caution (remise directe au prestataire) : avertissement à l'hôte au-delà"),
    'caution_min_fcfa': ('Caution séquestrée : montant minimum (en dessous, pas de caution)',
                         'Caution (remise directe au prestataire) : montant minimum (en dessous, pas de caution)'),
    'caution_arrondi_fcfa': ('Caution séquestrée : arrondi du montant',
                             'Caution (remise directe au prestataire) : arrondi du montant'),
    'caution_plafond_fcfa': ('Plafond de la caution sequestree',
                             'Ancien modèle (caution détenue par Kwa-Ba) : plafond absolu'),
    'caution_restitution_heures': ('Delai de restitution apres le depart',
                                   'Obsolète, ancien modèle (caution détenue par Kwa-Ba) : délai de restitution. '
                                   'Ne pas modifier'),
}
CONTEST_KEY, CONTEST_BEFORE, CONTEST_AFTER = 'contestation_retenue_heures', 72, 168


def _record(cursor, key, before, after):
    cursor.execute('INSERT INTO finance_parametre_histo (cle, valeur_avant, valeur_apres, date_effet, motif) '
                   'VALUES (%s, %s, %s, now(), %s)', [key, before, after, MOTIF])


def _change_contest_period(cursor, before, after):
    """Only from the expected value: a period the team has set since is kept."""
    cursor.execute('UPDATE finance_parametre SET valeur = %s, maj_le = now() WHERE cle = %s AND valeur = %s',
                   [after, CONTEST_KEY, before])
    if cursor.rowcount:
        _record(cursor, CONTEST_KEY, before, after)


def apply(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        for key, value, unit, category, offer, label in NEW:
            c.execute('INSERT INTO finance_parametre (cle, valeur, unite, categorie, offre_code, libelle, source, '
                      'actif, maj_le) VALUES (%s, %s, %s, %s, %s, %s, %s, true, now()) '
                      'ON CONFLICT (cle) DO UPDATE SET actif = true', [key, value, unit, category, offer, label, MOTIF])
            _record(c, key, None, value)
        for key, (_, label) in LABELS.items():
            c.execute('UPDATE finance_parametre SET libelle = %s WHERE cle = %s', [label, key])
        _change_contest_period(c, CONTEST_BEFORE, CONTEST_AFTER)


def revert(apps, schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('UPDATE finance_parametre SET actif = false WHERE cle = ANY(%s)', [[p[0] for p in NEW]])
        for key, (label, _) in LABELS.items():
            c.execute('UPDATE finance_parametre SET libelle = %s WHERE cle = %s', [label, key])
        _change_contest_period(c, CONTEST_AFTER, CONTEST_BEFORE)


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0041_semoa_money_account'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
