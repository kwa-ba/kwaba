import uuid
from decimal import Decimal
from functools import cached_property

from django.db import models

from .operateurs import OPERATEUR_CHOICES, PAYS_CHOICES
from .payout_change_models import PayoutAccountChangeModel  # noqa: F401  (re-exported: one place for the models)


class ProfilVersementModel(models.Model):
    """Where the host receives their money."""
    hote_id = models.UUIDField(unique=True)
    pays = models.CharField(max_length=2, choices=PAYS_CHOICES)
    operateur = models.CharField(max_length=30, choices=OPERATEUR_CHOICES)
    numero = models.CharField(max_length=15, help_text="Numéro local, sans l'indicatif du pays")
    titulaire = models.CharField(max_length=120, help_text='Nom du titulaire du compte Mobile Money')
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        verbose_name = 'Profil de versement'
        verbose_name_plural = 'Profils de versement'

    def __str__(self):
        return f"{self.hote_id} · {self.get_operateur_display()} {self.numero}"


class ConditionsHoteModel(models.Model):
    """Host's commission, set by the team: individual host (10 %), hotel or serviced residence (12 %), and
    Founders Programme (8 % between two dates, first 50 individual hosts). Without a row: individual host."""
    CATEGORIES = [('particulier', 'Hôte particulier'), ('hotel', 'Hôtel ou résidence hôtelière')]

    hote_id = models.UUIDField(unique=True)
    categorie = models.CharField(max_length=20, choices=CATEGORIES, default='particulier')
    fondateur_debut = models.DateField(null=True, blank=True, help_text='Programme Fondateurs : premier jour à 8 %')
    fondateur_fin = models.DateField(null=True, blank=True, help_text='Programme Fondateurs : dernier jour à 8 % (3 mois)')
    mis_a_jour_le = models.DateTimeField(auto_now=True)
    mis_a_jour_par_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        app_label = 'paiements'
        verbose_name = "Conditions d'un hôte"
        verbose_name_plural = 'Conditions des hôtes'

    def __str__(self):
        return f"{self.hote_id} · {self.get_categorie_display()}"

    def fondateur_le(self, jour) -> bool:
        return bool(self.categorie == 'particulier' and self.fondateur_debut and self.fondateur_fin
                    and self.fondateur_debut <= jour <= self.fondateur_fin)


class ReglagesTarifsModel(models.Model):
    """Kwa-Ba's rates, changed by the team in the back-office without a new deployment (EX-11, EX-42). A single row.
    A new rate applies to the bookings made afterwards: the amounts of a booking are frozen when it is made."""
    frais_voyageur = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.06'))
    # Loyal customer and Stay Pack + Driver
    frais_reduits = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.03'))
    commission_particulier = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.10'))
    # Hotel or aparthotel (ConditionsHoteModel.categorie)
    commission_hotel = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.12'))
    # Founders Programme (ConditionsHoteModel dates)
    commission_fondateur = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.08'))
    # Airport transfers: share of the price kept by Kwa-Ba, the rest goes to the driver
    commission_transfert = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal('0.15'))
    mis_a_jour_le = models.DateTimeField(auto_now=True)
    mis_a_jour_par_id = models.UUIDField(null=True, blank=True)

    TAUX = ('frais_voyageur', 'frais_reduits', 'commission_particulier', 'commission_hotel', 'commission_fondateur',
            'commission_transfert')

    class Meta:
        app_label = 'paiements'
        verbose_name = 'Tarifs Kwa-Ba'
        verbose_name_plural = 'Tarifs Kwa-Ba'

    def __str__(self):
        return 'Tarifs Kwa-Ba'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from .tarifs import oublier  # the next read takes the new rates

        oublier()

    @classmethod
    def actuels(cls) -> 'ReglagesTarifsModel':
        """The rates in force (the defaults before the row is written)."""
        return cls.objects.order_by('pk').first() or cls()


class FraisMenageModel(models.Model):
    """Cleaning fee of a listing type (brief AN-TAX), set by the team: the suggested amount and the range within which
    the host sets the fee of their listing (HebergementModel.frais_menage). Added once per stay and per unit, paid back
    in full to the host (no service fee nor commission on it), refunded if the traveller does not come. Empty bounds:
    half and twice the suggested amount (tarifs.fourchette_par_defaut)."""
    type_logement = models.CharField(max_length=50, unique=True, help_text="Code du type d'annonce (chambre_privee, studio…)")
    montant = models.PositiveIntegerField(help_text='Montant conseillé, FCFA par séjour et par logement')
    minimum = models.PositiveIntegerField(null=True, blank=True, help_text="Minimum que l'hôte peut demander (FCFA)")
    maximum = models.PositiveIntegerField(null=True, blank=True, help_text="Maximum que l'hôte peut demander (FCFA)")
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        ordering = ['montant', 'type_logement']
        verbose_name = 'Frais de ménage'
        verbose_name_plural = 'Frais de ménage'

    def __str__(self):
        return f"{self.type_logement} · {self.montant} FCFA"


class ObjetPayeMixin:
    """What is paid: a listing booking, an airport transfer, a car rental, a donation or an order of tickets,
    described by its module (paiements.registre)."""
    TYPES_OBJETS = ('reservation', 'transfert', 'location', 'don', 'billet')

    @property
    def type_objet(self) -> str:
        return next(t for t in self.TYPES_OBJETS if getattr(self, f'{t}_id', None))

    @property
    def objet_id(self):
        return getattr(self, f'{self.type_objet}_id')

    @property
    def description(self) -> dict:
        from .registre import PRODUITS

        if not hasattr(self, '_description'):
            self._description = PRODUITS[self.type_objet].decrire(self.objet_id)
        return self._description

    @property
    def payeur(self):
        return self.description['payeur']

    @property
    def reference(self):
        return self.description['reference']

    @property
    def libelle(self):
        return self.description['libelle']


class PaiementModel(ObjetPayeMixin, models.Model):
    """A collection attempt (the same object may have several: failure then new try)."""
    PRESTATAIRES = [
        ('semoa', 'Semoa (Mobile Money, carte)'),
        ('fedapay', 'FedaPay (Mobile Money, carte)'),
        ('paypal', 'PayPal'),
    ]
    STATUTS = [
        ('en_attente', 'En attente'),
        ('reussi', 'Réussi'),
        ('echoue', 'Échoué'),
        ('annule', 'Annulé'),
    ]
    # Same codes as CollectionIssue (application/ports)
    ISSUES = [
        ('amount_mismatch', 'Payé pour un autre montant'),
        ('partial', 'Payé en partie'),
        ('overpaid', 'Payé en trop'),
        ('unknown_state', 'État à vérifier chez le prestataire'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # The paid object, by id (the modules of the products keep their objects): exactly one is filled
    reservation_id = models.UUIDField(null=True, blank=True, db_index=True)
    transfert_id = models.UUIDField(null=True, blank=True, db_index=True)
    don_id = models.UUIDField(null=True, blank=True, db_index=True)
    location_id = models.UUIDField(null=True, blank=True, db_index=True)
    # Order of tickets (billetterie), whose buyer has no account
    billet_id = models.UUIDField(null=True, blank=True, db_index=True)
    montant = models.PositiveIntegerField()
    devise = models.CharField(max_length=3, default='XOF')
    prestataire = models.CharField(max_length=20, choices=PRESTATAIRES, default='fedapay')
    # Id at the provider: FedaPay transaction or PayPal order
    transaction_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    # PayPal: amount actually charged in euros, and capture id (used for refunds)
    montant_eur = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    capture_id = models.CharField(max_length=64, blank=True)
    url_paiement = models.URLField(max_length=500, blank=True)
    statut = models.CharField(max_length=20, choices=STATUTS, default='en_attente')
    # Method used and number charged, returned by FedaPay: used for refunds
    mode = models.CharField(max_length=40, blank=True)
    telephone = models.CharField(max_length=20, blank=True)
    pays_telephone = models.CharField(max_length=2, blank=True)
    # Payment by a third party (someone else than the traveller pays): the payment is theirs, so are its receipt and
    # its refunds, which never go to the traveller. Null: the traveller paid.
    payeur_id = models.UUIDField(null=True, blank=True, db_index=True)
    # Confirmation emails sent by the worker (one flag per recipient: no duplicate if one fails)
    notifie = models.BooleanField(default=False)
    notifie_hote = models.BooleanField(default=False)
    notifie_payeur = models.BooleanField(default=False, db_default=False)
    # What the team must look at, from the last reading at the provider (ADR-085)
    issue = models.CharField(max_length=20, choices=ISSUES, blank=True, default='', db_default='')
    issue_seen_at = models.DateTimeField(null=True, blank=True)
    issue_handled_at = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        ordering = ['-cree_le']
        verbose_name = 'Paiement'
        # Exactly one paid object
        constraints = [models.CheckConstraint(
            condition=models.Q(reservation_id__isnull=False, transfert_id__isnull=True, don_id__isnull=True, location_id__isnull=True, billet_id__isnull=True)
            | models.Q(reservation_id__isnull=True, transfert_id__isnull=False, don_id__isnull=True, location_id__isnull=True, billet_id__isnull=True)
            | models.Q(reservation_id__isnull=True, transfert_id__isnull=True, don_id__isnull=False, location_id__isnull=True, billet_id__isnull=True)
            | models.Q(reservation_id__isnull=True, transfert_id__isnull=True, don_id__isnull=True, location_id__isnull=False, billet_id__isnull=True)
            | models.Q(reservation_id__isnull=True, transfert_id__isnull=True, don_id__isnull=True, location_id__isnull=True, billet_id__isnull=False),
            name='paiement_un_seul_objet',
        )]

    def __str__(self):
        return f"{self.montant} FCFA · {self.get_statut_display()} · {self.reference}"

    @property
    def payeur(self):
        """Who paid: the third party if there is one, otherwise the traveller of the paid object."""
        if self.payeur_id:
            from apps.users.api import compte
            return compte(self.payeur_id)
        return self.description['payeur']


class VersementModel(models.Model):
    """Payout of the host's share, triggered after the traveller's arrival."""
    STATUTS = [
        ('planifie', 'Planifié'),
        ('en_cours', 'En cours'),
        ('envoye', 'Envoyé'),
        ('echoue', 'Échoué'),
        ('annule', 'Annulé'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation_id = models.UUIDField(unique=True)
    hote_id = models.UUIDField(db_index=True)
    montant_brut = models.PositiveIntegerField(help_text='Prix des nuits revenant à l\'hôte, avant commission')
    commission = models.PositiveIntegerField()
    montant = models.PositiveIntegerField(help_text='Montant versé à l\'hôte')
    # Withheld on this payout to recover a payout of a stay cancelled after it was paid (GL-23); montant is net of it
    retenue = models.PositiveIntegerField(default=0)
    devise = models.CharField(max_length=3, default='XOF')
    date_prevue = models.DateTimeField()
    statut = models.CharField(max_length=20, choices=STATUTS, default='planifie')
    payout_id = models.CharField(max_length=64, blank=True)
    # Payment provider that created payout_id: it is read again there, whoever sends the new payouts (ADR-075)
    provider = models.CharField(max_length=20, blank=True, default='', db_default='')
    mode = models.CharField(max_length=30, blank=True)
    numero = models.CharField(max_length=20, blank=True)
    tentatives = models.PositiveSmallIntegerField(default=0)
    derniere_erreur = models.TextField(blank=True)
    envoye_le = models.DateTimeField(null=True, blank=True)
    # Email sent for the final state (paid to the host, or failure reported to the administrators)
    notifie = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        ordering = ['date_prevue']
        verbose_name = 'Versement à un hôte'
        verbose_name_plural = 'Versements aux hôtes'

    def __str__(self):
        return f"{self.montant} FCFA → {self.hote.email if self.hote else self.hote_id} ({self.get_statut_display()})"

    @cached_property
    def hote(self):
        from apps.users.api import compte
        return compte(self.hote_id)


class RemboursementModel(ObjetPayeMixin, models.Model):
    """Refund of a payment, to whoever paid it (the third party who paid in the traveller's place, if any)."""
    STATUTS = [
        ('attente_numero', 'En attente du numéro du voyageur'),
        ('a_envoyer', 'À envoyer'),
        ('en_cours', 'En cours'),
        ('envoye', 'Envoyé'),
        ('a_traiter', 'À traiter manuellement'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation_id = models.UUIDField(null=True, blank=True, db_index=True)
    transfert_id = models.UUIDField(null=True, blank=True, db_index=True)
    location_id = models.UUIDField(null=True, blank=True, db_index=True)
    billet_id = models.UUIDField(null=True, blank=True, db_index=True)
    paiement = models.ForeignKey(PaiementModel, on_delete=models.PROTECT, related_name='remboursements')
    montant = models.PositiveIntegerField()
    devise = models.CharField(max_length=3, default='XOF')
    motif = models.CharField(max_length=255)
    statut = models.CharField(max_length=20, choices=STATUTS, default='a_envoyer')
    # Mobile Money account given by the traveller (FedaPay does not give the charged number)
    pays = models.CharField(max_length=2, blank=True, choices=PAYS_CHOICES)
    operateur = models.CharField(max_length=30, blank=True, choices=OPERATEUR_CHOICES)
    numero = models.CharField(max_length=15, blank=True)
    payout_id = models.CharField(max_length=64, blank=True)
    # Payment provider that created payout_id: it is read again there, whoever sends the new payouts (ADR-075)
    provider = models.CharField(max_length=20, blank=True, default='', db_default='')
    tentatives = models.PositiveSmallIntegerField(default=0)
    derniere_erreur = models.TextField(blank=True)
    envoye_le = models.DateTimeField(null=True, blank=True)
    # Email sent for the final state (refunded, or manual handling reported to the administrators)
    notifie = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        ordering = ['-cree_le']
        verbose_name = 'Remboursement'

    def __str__(self):
        return f"{self.montant} FCFA · {self.reference} ({self.get_statut_display()})"

    @property
    def payeur(self):
        return self.paiement.payeur


class RecuperationModel(models.Model):
    """Money paid to a host for a stay cancelled and refunded afterwards (GL-23, case FF-04): Kwa-Ba recovers it on the
    host's next payouts, and while nothing is due to them, a repayment request is traced and sent again. Never a
    negative balance nobody sees."""
    STATUTS = [('en_cours', 'À récupérer'), ('soldee', 'Récupérée'), ('annulee', 'Sans objet')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hote_id = models.UUIDField(db_index=True)
    reservation_id = models.UUIDField()
    # The payout already made (or on its way) for the cancelled stay
    versement = models.ForeignKey(VersementModel, on_delete=models.PROTECT, related_name='recuperations')
    montant = models.PositiveIntegerField(help_text='À récupérer auprès de l\'hôte')
    recupere = models.PositiveIntegerField(default=0)
    statut = models.CharField(max_length=10, choices=STATUTS, default='en_cours')
    motif = models.CharField(max_length=200)
    relances = models.PositiveSmallIntegerField(default=0)
    derniere_relance_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        db_table = 'paiements_recuperation'
        ordering = ['cree_le']
        verbose_name = 'Récupération auprès d\'un hôte'
        constraints = [
            models.CheckConstraint(condition=models.Q(montant__gt=0), name='paiements_recuperation_montant_positif'),
            models.CheckConstraint(condition=models.Q(recupere__lte=models.F('montant')),
                                   name='paiements_recuperation_bornee'),
        ]

    @property
    def reste(self) -> int:
        return self.montant - self.recupere


class RetenueVersementModel(models.Model):
    """The part of a host's payout withheld for a recovery."""
    id = models.BigAutoField(primary_key=True)
    recuperation = models.ForeignKey(RecuperationModel, on_delete=models.PROTECT, related_name='retenues')
    versement = models.ForeignKey(VersementModel, on_delete=models.PROTECT, related_name='retenues')
    montant = models.PositiveIntegerField()
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'paiements'
        db_table = 'paiements_retenue_versement'
        ordering = ['cree_le']
        verbose_name = 'Retenue sur un versement'


class DamagePayoutModel(models.Model):
    """Payout to the host of the part of a stay's escrowed deposit withheld for a damage (ADR-038): one per booking,
    sent by the worker once the deposit is settled, followed like the other payouts."""
    STATUTS = VersementModel.STATUTS

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation_id = models.UUIDField(unique=True)
    hote_id = models.UUIDField(db_index=True)
    montant = models.PositiveIntegerField(help_text="Retenue sur la caution, versée à l'hôte")
    motif = models.CharField(max_length=300)
    statut = models.CharField(max_length=20, choices=STATUTS, default='planifie')
    payout_id = models.CharField(max_length=64, blank=True)
    # Payment provider that created payout_id: it is read again there, whoever sends the new payouts (ADR-075)
    provider = models.CharField(max_length=20, blank=True, default='', db_default='')
    mode = models.CharField(max_length=30, blank=True)
    numero = models.CharField(max_length=20, blank=True)
    tentatives = models.PositiveSmallIntegerField(default=0)
    derniere_erreur = models.TextField(blank=True)
    envoye_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'paiements'
        db_table = 'paiements_damage_payout'
        ordering = ['cree_le']
        verbose_name = 'Versement d’une indemnité de dommage'
        constraints = [models.CheckConstraint(condition=models.Q(montant__gt=0), name='damage_payout_positive')]

    @cached_property
    def hote(self):
        from apps.users.api import compte
        return compte(self.hote_id)
