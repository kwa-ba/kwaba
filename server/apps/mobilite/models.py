import uuid

from django.core.files.storage import storages
from django.core.validators import MinValueValidator
from django.db import models


def stockage_prive():
    """Private storage (R2 bucket or local folder not served): a partner's document never has a public URL."""
    return storages['prive']


def _chemin_document(instance, filename):
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'bin'
    return f"mobilite/{instance.objet_type}/{instance.objet_id}/{uuid.uuid4()}.{extension}"


class GammeVehiculeModel(models.Model):
    """A vehicle range, the same word for a transfer and for a rental (T-H1): Citadine, Berline, SUV, 4×4, Minibus,
    Utilitaire. An automatic gearbox is an attribute of the vehicle, not a range. `places` and `bagages` are the
    capacity promised for a transfer in this range; a rented vehicle states its own."""
    code = models.SlugField(max_length=20, primary_key=True)
    libelle = models.CharField(max_length=60)
    libelle_en = models.CharField(max_length=60)
    description = models.CharField(max_length=160, blank=True, default='', help_text='Par ex. « Toyota Corolla ou similaire »')
    description_en = models.CharField(max_length=160, blank=True, default='')
    places = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)], help_text='Passagers en transfert')
    bagages = models.PositiveSmallIntegerField(help_text='Grandes valises en transfert')
    propose_transfert = models.BooleanField(default=False, help_text='Proposée en transfert aéroport')
    propose_location = models.BooleanField(default=True, help_text='Proposée en location')
    ordre = models.PositiveSmallIntegerField(default=0)
    actif = models.BooleanField(default=True)

    class Meta:
        db_table = 'mobilite_gamme_vehicule'
        ordering = ['ordre', 'code']
        verbose_name = 'Gamme de véhicule'
        verbose_name_plural = 'Gammes de véhicules'

    def __str__(self):
        return self.libelle


class DocumentPartenaireModel(models.Model):
    """A document of a mobility partner (harmonisation of 26 November 2026, lot 2: T-H4, T-H5, T-H6, T-H18 to T-H21):
    a driver (identity, licence, criminal record, Kwa-Ba training), a vehicle (registration card, insurance,
    roadworthiness test) or an owner (identity, trade register for a company).

    The file is kept in a private storage and deleted once the team has checked it (decision of 28 November 2026, as
    for the hosts): only the result stays, with the number, the dates and the details the rules need (validity for the
    expiry alerts, licence categories, countries covered by the insurance). A new document replaces the previous one of
    the same type, which stays in the history."""
    OBJETS = [('chauffeur', 'Chauffeur'), ('vehicule', 'Véhicule'), ('proprietaire', 'Propriétaire')]
    TYPES = [
        ('identite', "Pièce d'identité"),
        ('permis', 'Permis de conduire'),
        ('casier', 'Casier judiciaire ou attestation (moins de 3 mois)'),
        ('formation', 'Attestation de formation Kwa-Ba'),
        ('carte_grise', 'Carte grise'),
        ('assurance', "Attestation d'assurance"),
        ('visite_technique', 'Visite technique'),
        ('rccm', 'Registre du commerce (RCCM)'),
    ]
    STATUTS = [('soumis', 'À contrôler'), ('verifie', 'Vérifié'), ('refuse', 'Refusé')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    objet_type = models.CharField(max_length=12, choices=OBJETS)
    objet_id = models.BigIntegerField(help_text='Fiche chauffeur (transferts), véhicule ou propriétaire (locations)')
    type = models.CharField(max_length=20, choices=TYPES)
    numero = models.CharField(max_length=60, blank=True, default='')
    delivre_le = models.DateField(null=True, blank=True, help_text="Date de délivrance (ou d'obtention du permis)")
    valide_jusqu_au = models.DateField(null=True, blank=True)
    # Permis: {"categories": ["B"]}; assurance: {"type": "tous risques", "passagers": true, "pays": ["TG", "BJ"]};
    # carte grise: {"titulaire": "…"}
    meta = models.JSONField(default=dict, blank=True)
    fichier = models.FileField(upload_to=_chemin_document, storage=stockage_prive, blank=True)
    type_contenu = models.CharField(max_length=40, blank=True)
    statut = models.CharField(max_length=10, choices=STATUTS, default='soumis', db_index=True)
    motif_refus = models.TextField(blank=True, default='')
    actif = models.BooleanField(default=True, help_text="La pièce en vigueur (les remplacées restent pour l'historique)")
    depose_par_id = models.UUIDField(null=True, blank=True)
    depose_le = models.DateTimeField(auto_now_add=True)
    verifie_par_id = models.UUIDField(null=True, blank=True)
    verifie_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'mobilite_document_partenaire'
        ordering = ['-depose_le']
        verbose_name = 'Pièce de partenaire mobilité'
        verbose_name_plural = 'Pièces des partenaires mobilité'
        indexes = [models.Index(fields=['objet_type', 'objet_id'], name='mobilite_doc_objet')]
        constraints = [models.UniqueConstraint(fields=['objet_type', 'objet_id', 'type'], condition=models.Q(actif=True),
                                               name='une_piece_en_vigueur_par_type')]

    def __str__(self):
        return f"{self.get_type_display()} · {self.objet_type} {self.objet_id}"
