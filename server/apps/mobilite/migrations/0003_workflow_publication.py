# Verification and publication workflow of the mobility partners (harmonisation of 26 November 2026, lot 3: T-H7),
# cross-border clearance (T-H15), expiry alerts (T-H17).
#
# The partners already registered get their workflow row: an active one is « Publié » with a grace period of 30 days
# (decision of 28 November 2026) — then suspended by the daily pass if their record or contract is still incomplete —,
# an inactive one is « Inscrit». Read only from the modules transferts and locations (their tables are not written).
import datetime

import django.db.models.deletion

from django.db import migrations, models

GRACE_JOURS = 30


def creer_lignes(apps, schema_editor):
    from django.utils import timezone

    Verification = apps.get_model('mobilite', 'VerificationPartenaireModel')
    maintenant = timezone.now()
    grace = timezone.localdate() + datetime.timedelta(days=GRACE_JOURS)
    sources = (('chauffeur', apps.get_model('transferts', 'ChauffeurModel')),
               ('proprietaire', apps.get_model('locations', 'PartenaireLocationModel')),
               ('vehicule', apps.get_model('locations', 'CategorieVehiculeModel')))
    for objet_type, modele in sources:
        for pk, actif in modele.objects.values_list('pk', 'actif'):
            Verification.objects.get_or_create(objet_type=objet_type, objet_id=pk, defaults=(
                {'statut': 'publie', 'publie_le': maintenant, 'grace_jusqu_au': grace} if actif else {'statut': 'inscrit'}))




class Migration(migrations.Migration):

    dependencies = [
        ('mobilite', '0002_dossiers_partenaires'),
        ('transferts', '0011_workflow_publication'),
        ('locations', '0014_dossiers_partenaires'),
    ]

    operations = [
        migrations.CreateModel(
            name='HabilitationTransfrontaliereModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('chauffeur_id', models.BigIntegerField(unique=True)),
                ('pays', models.JSONField(default=list, help_text='Codes des pays autorisés, par ex. ["BJ", "BF"]')),
                ('valide_jusqu_au', models.DateField()),
                ('autorisation', models.CharField(blank=True, default='', help_text='Autorisation de sortie, si exigée', max_length=200)),
                ('actif', models.BooleanField(default=True)),
                ('accorde_par_id', models.UUIDField(blank=True, null=True)),
                ('accorde_le', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Habilitation transfrontalière',
                'db_table': 'mobilite_habilitation_transfrontaliere',
            },
        ),
        migrations.AlterField(
            model_name='documentpartenairemodel',
            name='type',
            field=models.CharField(choices=[('identite', "Pièce d'identité"), ('permis', 'Permis de conduire'), ('casier', 'Casier judiciaire ou attestation (moins de 3 mois)'), ('formation', 'Attestation de formation Kwa-Ba'), ('carte_grise', 'Carte grise'), ('assurance', "Attestation d'assurance"), ('visite_technique', 'Visite technique'), ('rccm', 'Registre du commerce (RCCM)'), ('passeport', 'Pièce de voyage (passeport)')], max_length=20),
        ),
        migrations.CreateModel(
            name='VerificationPartenaireModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('objet_type', models.CharField(choices=[('chauffeur', 'Chauffeur'), ('vehicule', 'Véhicule'), ('proprietaire', 'Propriétaire')], max_length=12)),
                ('objet_id', models.BigIntegerField()),
                ('statut', models.CharField(choices=[('inscrit', 'Inscrit'), ('visite_planifiee', 'Visite planifiée'), ('verifie', 'Vérifié'), ('contrat_signe', 'Contrat signé'), ('publie', 'Publié'), ('suspendu', 'Suspendu')], db_index=True, default='inscrit', max_length=20)),
                ('visite_prevue_le', models.DateTimeField(blank=True, help_text='Visite du véhicule, ou entretien et essai de conduite du chauffeur', null=True)),
                ('verifie_le', models.DateTimeField(blank=True, null=True)),
                ('verifie_par_id', models.UUIDField(blank=True, null=True)),
                ('publie_le', models.DateTimeField(blank=True, null=True)),
                ('publie_par_id', models.UUIDField(blank=True, null=True)),
                ('suspendu_le', models.DateTimeField(blank=True, null=True)),
                ('suspendu_motif', models.CharField(blank=True, default='', max_length=300)),
                ('grace_jusqu_au', models.DateField(blank=True, null=True)),
                ('derniere_verification_le', models.DateField(blank=True, null=True)),
                ('maj_le', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Vérification de partenaire mobilité',
                'db_table': 'mobilite_verification_partenaire',
                'constraints': [models.UniqueConstraint(fields=('objet_type', 'objet_id'), name='une_verification_par_partenaire')],
            },
        ),
        migrations.CreateModel(
            name='EtapeVerificationModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('avant', models.CharField(choices=[('inscrit', 'Inscrit'), ('visite_planifiee', 'Visite planifiée'), ('verifie', 'Vérifié'), ('contrat_signe', 'Contrat signé'), ('publie', 'Publié'), ('suspendu', 'Suspendu')], max_length=20)),
                ('apres', models.CharField(choices=[('inscrit', 'Inscrit'), ('visite_planifiee', 'Visite planifiée'), ('verifie', 'Vérifié'), ('contrat_signe', 'Contrat signé'), ('publie', 'Publié'), ('suspendu', 'Suspendu')], max_length=20)),
                ('par_id', models.UUIDField(blank=True, help_text='Vide : automatique (contrat signé, échéance)', null=True)),
                ('motif', models.CharField(blank=True, default='', max_length=300)),
                ('le', models.DateTimeField(auto_now_add=True)),
                ('verification', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='etapes', to='mobilite.verificationpartenairemodel')),
            ],
            options={
                'verbose_name': 'Étape de vérification',
                'db_table': 'mobilite_etape_verification',
                'ordering': ['-le', '-id'],
            },
        ),
        migrations.CreateModel(
            name='AlerteExpirationModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('palier', models.PositiveSmallIntegerField(choices=[(30, 'J-30'), (15, 'J-15'), (7, 'J-7'), (0, 'Échéance')])),
                ('envoye_le', models.DateTimeField(auto_now_add=True)),
                ('document', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='alertes', to='mobilite.documentpartenairemodel')),
            ],
            options={
                'db_table': 'mobilite_alerte_expiration',
                'constraints': [models.UniqueConstraint(fields=('document', 'palier'), name='une_alerte_par_palier')],
            },
        ),
        # Back: the tables are dropped with their rows
        migrations.RunPython(creer_lignes, migrations.RunPython.noop),
    ]
