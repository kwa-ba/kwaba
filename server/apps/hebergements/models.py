import uuid
from functools import cached_property

from django.db import models

from config import prelancement


def contrat_hote_exige() -> bool:
    """Once the company is registered (RCCM and NIF), a listing is public only if its host signed the agreement."""
    from apps.documents.api import societe_immatriculee  # local import: documents and contrats load the bookings

    return societe_immatriculee()


class HebergementQuerySet(models.QuerySet):
    def publiees(self):
        """Listings visible to the public: verified by a field agent, not hidden by the host, whose account is active
        (a closed or banned host's listings leave the site, and come back if the account is reactivated)."""
        if prelancement.actif():
            return self.none()  # pre-launch: verified listings wait for the opening
        # Once the company is registered, listings verified before wait for their host's signed agreement. The rules are
        # SQL conditions, evaluated by the database at each query: this queryset can be built at import time
        # (serializer fields), before the tables exist, and must follow a registration made while the API runs.
        from apps.contrats.api import condition_contrat_signe  # local import: contrats loads the payment rates
        from apps.documents.api import condition_societe_immatriculee
        from apps.users.api import condition_compte_actif

        return (self.filter(is_available=True, statut_verification='verifiee')
                .filter(condition_compte_actif('host_id'))
                .filter(~condition_societe_immatriculee() | condition_contrat_signe('host_id')))


class HebergementManager(models.Manager.from_queryset(HebergementQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(archivee_le__isnull=True)


class HebergementModel(models.Model):
    STATUTS_VERIFICATION = [
        ('en_attente', 'En attente de vérification'),
        ('verifiee', 'Vérifiée'),
        ('refusee', 'Refusée'),
    ]
    # Changing one of these fields after the visit puts the listing back into verification (what the agent checked)
    CHAMPS_VERIFIES = ('city', 'location', 'latitude', 'longitude', 'image_url', 'images')

    # Kwa-Ba taxonomy (brief AN-TAX of 2026-11-03): the words used in Lomé, no T1/T2 and no surface
    TYPE_CHOICES = [
        ('chambre_privee', 'Chambre privée'),
        ('studio', 'Studio'),
        ('appartement', 'Appartement'),
        ('maison_entiere', 'Maison entière'),
        ('villa', 'Villa'),
        ('chambre_hotel', "Chambre d'hôtel"),
        ('residence', 'Résidence hôtelière'),
        ('auberge', 'Auberge'),
    ]
    # Former values, still found in old links (?type=hotel)
    ANCIENS_TYPES = {'maison': 'maison_entiere', 'hotel': 'chambre_hotel'}
    # Rooms by type with their stock (TypeLogementModel), not the bedrooms and beds of a house
    ETABLISSEMENTS = ('chambre_hotel', 'residence', 'auberge')

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    type = models.CharField(max_length=50, choices=TYPE_CHOICES, default='chambre_hotel')
    # What the traveller gets: the whole place, or a private room in a place the host shares. Follows the type
    # since the type "chambre_privee" exists (save())
    ESPACES = [('entier', 'Logement entier'), ('chambre_privee', 'Chambre privée')]
    espace = models.CharField(max_length=20, choices=ESPACES, default='entier', db_default='entier')
    city = models.CharField(max_length=100)
    location = models.CharField(max_length=200, blank=True)
    # How people find the place in Lomé ("Derrière le CHU Sylvanus Olympio, Tokoin"): almost the exact address, so
    # only for the agent and for travellers once their booking is paid (never on the public listing)
    point_repere = models.CharField(max_length=200, blank=True, default='', db_default='')
    # Exact position placed by the host, for the agent's visit: travellers only get positions.approchee()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    rating = models.FloatField(default=0.0)
    review_count = models.IntegerField(default=0)
    image_url = models.URLField(blank=True)
    images = models.JSONField(default=list, blank=True)
    # Room shown by each photo, {url: code} ("chambre_1", "salon"…, see serializers.PIECES): travellers know what
    # they look at. Null for the listings published before
    legendes_photos = models.JSONField(null=True, blank=True)
    # Photos added by the host after the agent's visit, without removing the photos the agent saw: shown at once, then
    # checked by an agent from a distance (mission "photos"), who may remove some. Null: nothing to check.
    photos_a_controler = models.JSONField(null=True, blank=True)
    # Position measured or corrected by a Kwa-Ba agent (visit, or correction from the agent space); None while it is
    # the host's point, and again as soon as the host moves it
    position_relevee_le = models.DateTimeField(null=True, blank=True)
    max_guests = models.PositiveIntegerField(default=4)
    # Details shown on the page; required for a new listing, empty for the oldest ones. surface_m2 is no longer
    # used (not a local practice): column kept until a later release drops it
    surface_m2 = models.PositiveIntegerField(null=True, blank=True)
    chambres = models.PositiveSmallIntegerField(null=True, blank=True)
    salles_de_bain = models.PositiveSmallIntegerField(null=True, blank=True)
    lits_doubles = models.PositiveSmallIntegerField(default=0)
    lits_simples = models.PositiveSmallIntegerField(default=0)
    canapes_lits = models.PositiveSmallIntegerField(default=0)
    PETIT_DEJEUNER = [('non', 'Non proposé'), ('inclus', 'Inclus'), ('option', 'En option')]
    petit_dejeuner = models.CharField(max_length=10, choices=PETIT_DEJEUNER, blank=True)
    petit_dejeuner_prix = models.PositiveIntegerField(null=True, blank=True, help_text='FCFA par personne et par jour (option)')
    arrivee_a_partir = models.TimeField(null=True, blank=True, help_text="Heure d'arrivée à partir de")
    depart_avant = models.TimeField(null=True, blank=True, help_text='Heure de départ au plus tard')
    # Cancellation policy chosen by the host (terms of sale, appendix 1): see apps/paiements/tarifs.py
    POLITIQUES_ANNULATION = [('souple', 'Souple'), ('moderee', 'Modérée'), ('ferme', 'Ferme')]
    politique_annulation = models.CharField(max_length=10, choices=POLITIQUES_ANNULATION, default='moderee', db_default='moderee')
    # Deposit chosen by the host (ADR-036, ADR-096): none, enhanced guarantee (a fee, option b), escrowed deposit or
    # deposit handed to the host (a rate of the nights' price). Rules and amounts: apps/paiements/deposit.py. A booking
    # keeps its own snapshot
    deposit_option = models.CharField(max_length=20, default='none', db_default='none', choices=[
        ('none', 'Sans caution'), ('enhanced_guarantee', 'Garantie Kwa-Ba renforcée'),
        ('escrow', 'Caution séquestrée'), ('direct', "Caution remise à l'hôte")])
    deposit_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                       help_text="Caution séquestrée ou remise à l'hôte : % du prix des nuitées")
    guarantee_fee = models.PositiveIntegerField(null=True, blank=True,
                                                help_text='Garantie renforcée : forfait non remboursable (FCFA)')
    # Cleaning fee set by the host, per stay and per unit, within the range of the type set by the team
    # (apps/paiements/tarifs.py, fourchette_menage); 0: the host charges none. Always 0 for a hotel, a serviced
    # residence or a hostel. A booking keeps its own amount
    frais_menage = models.PositiveIntegerField(default=0, db_default=0, help_text='Frais de ménage (FCFA), choisis par l’hôte')
    amenities = models.JSONField(default=list)
    is_available = models.BooleanField(default=True)
    # Published only after the visit of a field agent (apps.verifications)
    statut_verification = models.CharField(max_length=20, choices=STATUTS_VERIFICATION, default='en_attente', db_index=True)
    verifiee_le = models.DateTimeField(null=True, blank=True)
    motif_refus = models.TextField(blank=True)
    validated_without_visit_at = models.DateTimeField(null=True, blank=True)
    validated_without_visit_by_id = models.UUIDField(null=True, blank=True)
    validated_without_visit_reason = models.TextField(blank=True, default='', db_default='')
    # Statements of the host when sending the listing (cameras, animals, works), and when they certified it
    declarations = models.JSONField(null=True, blank=True)
    attestation_le = models.DateTimeField(null=True, blank=True)
    host_id = models.UUIDField(db_index=True)
    archivee_le = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = HebergementManager()
    tous = HebergementQuerySet.as_manager()

    class Meta:
        app_label = 'hebergements'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.city})"

    def save(self, *args, **kwargs):
        self.espace = 'chambre_privee' if self.type == 'chambre_privee' else 'entier'
        if kwargs.get('update_fields') is not None and 'type' in kwargs['update_fields']:
            kwargs['update_fields'] = {*kwargs['update_fields'], 'espace'}
        super().save(*args, **kwargs)

    @cached_property
    def host(self):
        from apps.users.api import compte
        return compte(self.host_id)

    @property
    def est_publiee(self) -> bool:
        """Same rule as HebergementQuerySet.publiees, for one listing already loaded."""
        if not (self.is_available and self.statut_verification == 'verifiee') or prelancement.actif():
            return False
        if not (self.host and self.host.is_active):
            return False  # account of the host closed or banned
        from apps.contrats.api import hote_a_signe

        return not contrat_hote_exige() or hote_a_signe(self.host_id)

    @property
    def statut_annonce(self) -> str:
        """The one status shown to the host. `validee`: checked by an agent, but not online yet (pre-launch, or agreement
        to sign). Drafts are another table: the host space shows them apart."""
        if self.statut_verification == 'refusee':
            return 'refusee'
        if self.statut_verification != 'verifiee':
            return 'en_verification'
        if not self.is_available:
            return 'masquee'
        return 'publiee' if self.est_publiee else 'validee'


def _photo_upload_path(instance, filename):
    # Name generated by the server: the file's original name is never reused
    return f"hebergements/{instance.owner_id}/{instance.id}.jpg"


class HebergementPhotoModel(models.Model):
    """Photo uploaded by a host. Its URL is then referenced in a listing's image_url / images."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_id = models.UUIDField(db_index=True)
    # Filled when a wizard draft is sent; empty for the photos of a draft and for the older listings
    hebergement_id = models.UUIDField(null=True, blank=True, db_index=True)
    image = models.ImageField(upload_to=_photo_upload_path)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'hebergements'
        ordering = ['-created_at']

    def __str__(self):
        return f"Photo {self.id} ({self.owner_id})"


class TypeLogementModel(models.Model):
    """What a traveller books in an establishment: a unit type with its stock (Booking model).

    A house is an establishment with a single type of quantity 1; a 200-room hotel has a few types ("Double
    standard", "Suite"…) whose quantity is the number of identical units. The establishment (HebergementModel)
    keeps the address, general photos and amenities.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hebergement = models.ForeignKey(HebergementModel, on_delete=models.CASCADE, related_name='types')
    nom = models.CharField(max_length=120, help_text='Par ex. « Double standard », « Suite », « Logement entier »')
    description = models.TextField(blank=True)
    capacite = models.PositiveSmallIntegerField(default=2, help_text='Voyageurs par unité')
    prix_nuit = models.DecimalField(max_digits=10, decimal_places=2, help_text='Prix par nuit et par unité (FCFA)')
    quantite = models.PositiveSmallIntegerField(default=1, help_text="Nombre d'unités identiques")
    photos = models.JSONField(default=list, blank=True, help_text="Photos propres au type ; vides : celles de l'établissement")
    actif = models.BooleanField(default=True)
    ordre = models.PositiveSmallIntegerField(default=0)
    # Secret of the iCal export address (ADR-051, lot 4); empty: no export
    ical_jeton = models.CharField(max_length=64, blank=True, default='', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'hebergements'
        ordering = ['ordre', 'prix_nuit']
        verbose_name = 'Type de logement'
        verbose_name_plural = 'Types de logement'
        constraints = [
            models.CheckConstraint(condition=models.Q(quantite__gte=1), name='type_logement_quantite_positive'),
            models.CheckConstraint(condition=models.Q(capacite__gte=1), name='type_logement_capacite_positive'),
        ]

    def __str__(self):
        return f"{self.nom} × {self.quantite} ({self.hebergement})"


class BlocageModel(models.Model):
    """Period closed to booking by the host. Like a booking, `fin` is exclusive (departure day).

    Without a unit type, the whole establishment is closed; with one, only that type.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hebergement = models.ForeignKey(HebergementModel, on_delete=models.CASCADE, related_name='blocages')
    type_logement = models.ForeignKey(TypeLogementModel, on_delete=models.CASCADE, null=True, blank=True,
                                      related_name='blocages')
    debut = models.DateField()
    fin = models.DateField()
    # Some units of the type only (a hotel's rooms sold elsewhere): they count as taken, the others stay bookable.
    # Empty: the whole type (or the whole establishment without a type) is closed
    quantite = models.PositiveSmallIntegerField(null=True, blank=True)
    motif = models.CharField(max_length=120, blank=True)
    # Night taken on another platform, imported by iCal (ADR-051, lot 4): replaced at each synchronisation
    source_externe = models.ForeignKey('CalendrierExterneModel', on_delete=models.CASCADE, null=True, blank=True,
                                       related_name='blocages')
    uid_externe = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'hebergements'
        ordering = ['debut']
        constraints = [
            models.CheckConstraint(condition=models.Q(fin__gt=models.F('debut')), name='blocage_fin_apres_debut'),
        ]

    def __str__(self):
        return f"Blocage {self.hebergement_id} {self.debut} → {self.fin}"


class InscriptionLancementModel(models.Model):
    """Waiting list: visitors to notify by email when the first listings are online."""
    email = models.EmailField(unique=True)
    langue = models.CharField(max_length=2, default='fr')
    cree_le = models.DateTimeField(auto_now_add=True)
    prevenu_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-cree_le']
        verbose_name = "Inscription à l'ouverture des logements"

    def __str__(self):
        return self.email


class BrouillonAnnonceModel(models.Model):
    """New listing being filled in by its host, resumed later. Never a listing: no unit type, no visit, invisible to
    travellers and agents. Submitting it creates the listing (full checks) and deletes it."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host_id = models.UUIDField(db_index=True)
    # Fields of the listing form as entered, incomplete (see brouillons.CHAMPS)
    donnees = models.JSONField(default=dict, blank=True)
    # Wizard: key of the screen to resume from (client/src/features/hebergements/assistant/etapes.ts)
    etape = models.CharField(max_length=30, blank=True, default='', db_default='')
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'hebergements'
        ordering = ['-modifie_le']
        verbose_name = "Brouillon d'annonce"

    def __str__(self):
        return f"Brouillon {self.donnees.get('name') or self.pk}"


def _jeton_alerte() -> str:
    import secrets
    return secrets.token_urlsafe(32)


class AlerteDisponibiliteModel(models.Model):
    """A traveller to notify by email when the dates of a full listing can be booked again.

    Signed-in traveller: active at once. Visitor without an account: active once the address is confirmed through the
    emailed link (double opt-in). Expires when the arrival date has passed; one email at most per alert.
    """
    STATUTS = [
        ('a_confirmer', 'Adresse à confirmer'),
        ('active', 'Active'),
        ('notifiee', 'Prévenu'),
        ('expiree', 'Expirée'),
        ('annulee', 'Désinscrit'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hebergement = models.ForeignKey(HebergementModel, on_delete=models.CASCADE, related_name='alertes')
    # None: any unit type of the establishment
    type_logement = models.ForeignKey(TypeLogementModel, on_delete=models.CASCADE, null=True, blank=True, related_name='alertes')
    utilisateur_id = models.UUIDField(null=True, blank=True, db_index=True)
    email = models.EmailField()
    langue = models.CharField(max_length=2, default='fr')
    date_debut = models.DateField()
    date_fin = models.DateField()
    nb_unites = models.PositiveSmallIntegerField(default=1)
    statut = models.CharField(max_length=12, choices=STATUTS, default='a_confirmer')
    # Confirmation and unsubscribe links
    jeton = models.CharField(max_length=64, unique=True, default=_jeton_alerte, editable=False)
    # Set when dates of the listing may have become free: checked by the worker at its next pass
    a_verifier = models.BooleanField(default=False)
    confirmation_envoyee = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    notifiee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'hebergements'
        ordering = ['-cree_le']
        verbose_name = 'Alerte de disponibilité'
        indexes = [models.Index(fields=['hebergement', 'statut'])]
        constraints = [
            models.CheckConstraint(condition=models.Q(date_fin__gt=models.F('date_debut')), name='alerte_fin_apres_debut'),
        ]

    def __str__(self):
        return f"Alerte {self.email} {self.hebergement_id} {self.date_debut} → {self.date_fin}"


class TarifPeriodeModel(models.Model):
    """Price by period and/or minimum stay of a unit type (ADR-051, lot 2): rules in tarifs_periode.py. `fin` is
    exclusive, like a booking; `jours` limits the period to some nights of the week (0 = Monday … 6 = Sunday)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_logement = models.ForeignKey(TypeLogementModel, on_delete=models.CASCADE, related_name='tarifs')
    libelle = models.CharField(max_length=60, blank=True, default='')
    debut = models.DateField()
    fin = models.DateField()
    jours = models.JSONField(default=list, blank=True)
    prix_nuit = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                    help_text='Prix par nuit et par unité (FCFA) ; vide : le prix du type')
    sejour_min = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Nuits au moins, pour une arrivée dans la période")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'hebergements'
        ordering = ['debut', 'created_at']
        verbose_name = 'Tarif par période'
        verbose_name_plural = 'Tarifs par période'
        constraints = [
            models.CheckConstraint(condition=models.Q(fin__gt=models.F('debut')), name='tarif_periode_fin_apres_debut'),
            models.CheckConstraint(condition=models.Q(prix_nuit__isnull=False) | models.Q(sejour_min__isnull=False),
                                   name='tarif_periode_prix_ou_minimum'),
        ]

    def __str__(self):
        return f"{self.type_logement} {self.debut} → {self.fin}"


class CalendrierExterneModel(models.Model):
    """Calendar of the same rooms on another platform (Booking, Airbnb…), read by iCal (ADR-051, lot 4): its events
    become closures of one unit of the type. Rules in ical.py."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type_logement = models.ForeignKey(TypeLogementModel, on_delete=models.CASCADE, related_name='calendriers_externes')
    nom = models.CharField(max_length=60)
    url = models.URLField(max_length=500)
    cree_le = models.DateTimeField(auto_now_add=True)
    derniere_synchro = models.DateTimeField(null=True, blank=True)
    dernier_statut = models.CharField(max_length=10, blank=True, default='')
    # Key of the text shown to the host (shared/language), empty when the last reading worked
    derniere_erreur = models.CharField(max_length=80, blank=True, default='')
    nb_evenements = models.PositiveIntegerField(default=0)

    class Meta:
        app_label = 'hebergements'
        verbose_name = 'Calendrier externe (iCal)'
        verbose_name_plural = 'Calendriers externes (iCal)'

    def __str__(self):
        return f"{self.nom} → {self.type_logement}"
