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
        ('passeport', 'Pièce de voyage (passeport)'),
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
    # The back of a two-sided document (identity card, licence…): same rules as the front, deleted with it
    fichier_verso = models.FileField(upload_to=_chemin_document, storage=stockage_prive, blank=True)
    type_contenu_verso = models.CharField(max_length=40, blank=True)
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


class VerificationPartenaireModel(models.Model):
    """Where a partner stands in the verification and publication workflow (lot 3, T-H7; labels of EX-09, plus the
    signed contract of EX-06): Inscrit → Visite planifiée → Vérifié → Contrat signé → Publié, or Suspendu. Golden rule:
    nothing is published (vehicle offered, driver receiving rides, owner active) without a complete record checked by
    an agent and a signed contract (B4 owner and vehicle, B5 driver).

    Records already online on 28 November 2026 got a grace period (`grace_jusqu_au`): they stay online meanwhile, then
    are suspended if their record or contract is still incomplete."""
    STATUTS = [('inscrit', 'Inscrit'), ('visite_planifiee', 'Visite planifiée'), ('verifie', 'Vérifié'),
               ('contrat_signe', 'Contrat signé'), ('publie', 'Publié'), ('suspendu', 'Suspendu')]
    OBJETS = DocumentPartenaireModel.OBJETS

    objet_type = models.CharField(max_length=12, choices=OBJETS)
    objet_id = models.BigIntegerField()
    statut = models.CharField(max_length=20, choices=STATUTS, default='inscrit', db_index=True)
    visite_prevue_le = models.DateTimeField(null=True, blank=True, help_text='Visite du véhicule, ou entretien et essai '
                                                                             'de conduite du chauffeur')
    verifie_le = models.DateTimeField(null=True, blank=True)
    verifie_par_id = models.UUIDField(null=True, blank=True)
    publie_le = models.DateTimeField(null=True, blank=True)
    publie_par_id = models.UUIDField(null=True, blank=True)
    suspendu_le = models.DateTimeField(null=True, blank=True)
    suspendu_motif = models.CharField(max_length=300, blank=True, default='')
    grace_jusqu_au = models.DateField(null=True, blank=True)
    # Re-verification every 12 months (T-H23): the date of the last check by an agent
    derniere_verification_le = models.DateField(null=True, blank=True)
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'mobilite_verification_partenaire'
        verbose_name = 'Vérification de partenaire mobilité'
        constraints = [models.UniqueConstraint(fields=['objet_type', 'objet_id'], name='une_verification_par_partenaire')]

    def __str__(self):
        return f"{self.objet_type} {self.objet_id} : {self.get_statut_display()}"


class EtapeVerificationModel(models.Model):
    """Each step of the workflow, who and when (the agent's action is traced, T-H7). Append only."""
    verification = models.ForeignKey(VerificationPartenaireModel, on_delete=models.CASCADE, related_name='etapes')
    avant = models.CharField(max_length=20, choices=VerificationPartenaireModel.STATUTS)
    apres = models.CharField(max_length=20, choices=VerificationPartenaireModel.STATUTS)
    par_id = models.UUIDField(null=True, blank=True, help_text='Vide : automatique (contrat signé, échéance)')
    motif = models.CharField(max_length=300, blank=True, default='')
    le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'mobilite_etape_verification'
        ordering = ['-le', '-id']
        verbose_name = 'Étape de vérification'


class HabilitationTransfrontaliereModel(models.Model):
    """A driver allowed to drive outside Togo (T-H15): the countries, until when, and the authorisation the lawyer may
    require. Valid only with a valid travel document (document « passeport ») and, for a transfer, a vehicle whose
    insurance covers the country. An expired document takes it away."""
    chauffeur_id = models.BigIntegerField(unique=True)
    pays = models.JSONField(default=list, help_text='Codes des pays autorisés, par ex. ["BJ", "BF"]')
    valide_jusqu_au = models.DateField()
    autorisation = models.CharField(max_length=200, blank=True, default='', help_text='Autorisation de sortie, si exigée')
    actif = models.BooleanField(default=True)
    accorde_par_id = models.UUIDField(null=True, blank=True)
    accorde_le = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'mobilite_habilitation_transfrontaliere'
        verbose_name = 'Habilitation transfrontalière'


class AlerteExpirationModel(models.Model):
    """An expiry alert sent (T-H17): J-30, J-15, J-7 before the end of a document, once each; J0 when the partner was
    suspended for it."""
    PALIERS = [(30, 'J-30'), (15, 'J-15'), (7, 'J-7'), (0, 'Échéance')]

    document = models.ForeignKey(DocumentPartenaireModel, on_delete=models.CASCADE, related_name='alertes')
    palier = models.PositiveSmallIntegerField(choices=PALIERS)
    envoye_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'mobilite_alerte_expiration'
        constraints = [models.UniqueConstraint(fields=['document', 'palier'], name='une_alerte_par_palier')]


class BrouillonParcoursModel(models.Model):
    """The answers of a partner's wizard not sent yet (driver, owner, new vehicle), kept for the account so that the
    partner resumes on another device. One per account and wizard; deleted once the wizard is sent. Never the payout
    number nor the consent: they are typed again (see brouillons.SENSIBLES)."""
    PARCOURS = [('chauffeur', 'Chauffeur'), ('proprietaire', 'Propriétaire'), ('vehicule', 'Véhicule')]

    id = models.BigAutoField(primary_key=True)
    compte_id = models.UUIDField()
    parcours = models.CharField(max_length=12, choices=PARCOURS)
    donnees = models.JSONField(default=dict, blank=True)
    # Key of the screen to resume from (client/src/features/mobilite/espace/assistant-*/etapes.ts)
    etape = models.CharField(max_length=30, blank=True, default='')
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'mobilite_brouillon_parcours'
        constraints = [models.UniqueConstraint(fields=['compte_id', 'parcours'], name='brouillon_parcours_unique')]
        verbose_name = 'Brouillon de parcours partenaire'

    def __str__(self):
        return f'{self.parcours} · {self.compte_id}'
