import uuid
from functools import cached_property

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.paiements.api import OPERATEUR_CHOICES, PAYS_CHOICES
from shared.coastal_zones.api import FRENCH_NAMES as NOMS_ZONES, GREATER_LOME, ZONES



GROUPES_SANGUINS = [('A+', 'A+'), ('A-', 'A−'), ('B+', 'B+'), ('B-', 'B−'), ('AB+', 'AB+'), ('AB-', 'AB−'),
                    ('O+', 'O+'), ('O-', 'O−'), ('inconnu', 'Inconnu')]


class AeroportModel(models.Model):
    code = models.CharField(max_length=3, primary_key=True, help_text='Code IATA, par ex. LFW')
    nom = models.CharField(max_length=120)
    ville = models.CharField(max_length=100)
    pays = models.CharField(max_length=2)
    fuseau = models.CharField(max_length=40, help_text='Fuseau horaire, par ex. Africa/Lome')
    actif = models.BooleanField(default=True)
    # Booking open to the travellers. The airports abroad (Cotonou, Ouagadougou, Bamako, Niamey) stay closed until
    # their real prices are validated and the cross-border framework checked by the lawyer (decision of 28 November
    # 2026, T-H9): the team opens them from the back-office
    reservation_ouverte = models.BooleanField(default=True, db_default=True)

    class Meta:
        app_label = 'transferts'
        ordering = ['ville']
        verbose_name = 'Aéroport'

    def __str__(self):
        return f"{self.ville} · {self.nom} ({self.code})"


class TarifTransfertModel(models.Model):
    """Base price of a transfer from the airport to the city, per vehicle category."""
    aeroport = models.ForeignKey(AeroportModel, on_delete=models.CASCADE, related_name='tarifs')
    categorie = models.CharField(max_length=20, help_text='Gamme du référentiel mobilité (code)')
    # Arrival zone (F-04, R5): the reference price is departure × arrival zone × range
    zone = models.CharField(max_length=20, choices=[(z, NOMS_ZONES[z]) for z in ZONES], default=GREATER_LOME,
                            db_default=GREATER_LOME, db_index=True)
    prix = models.PositiveIntegerField(help_text='En FCFA, hors majoration de nuit')
    actif = models.BooleanField(default=True)

    class Meta:
        app_label = 'transferts'
        verbose_name = 'Tarif'
        constraints = [models.UniqueConstraint(fields=['aeroport', 'zone', 'categorie'], name='tarif_unique_par_trajet')]

    def __str__(self):
        return f"{self.aeroport_id} · {self.categorie} : {self.prix} FCFA"


NIVEAUX = [('standard', 'Standard'), ('excellence', 'Excellence')]
# The history keeps the Confirmé level, removed on 26 November 2026 (driver charter B6, resolution 4)
NIVEAUX_HISTORIQUE = [*NIVEAUX, ('confirme', 'Confirmé (retiré)')]


class ChauffeurModel(models.Model):
    """Partner driver (self-employed), paid by Mobile Money after each ride or mission (driver contract):
    transfers with their vehicle, and day missions (an owner's car, the customer's vehicle)."""
    prenom = models.CharField(max_length=60)
    nom = models.CharField(max_length=60)
    telephone = models.CharField(max_length=20, help_text='Avec l\'indicatif, par ex. +228 90 00 00 00')
    email = models.EmailField(blank=True, help_text='Facultatif : reçoit le détail des courses attribuées')
    aeroports = models.ManyToManyField(AeroportModel, related_name='chauffeurs')
    # Kwa-Ba account of the driver (registry shared by transfers and rentals, T-H2): the same account may also be an
    # owner (module locations), the roles add up (decision 3 of 26 November 2026)
    compte_id = models.UUIDField(null=True, blank=True, unique=True)
    # The vehicle they drive, a vehicle record of the module locations (their own or an owner's): the range, the name
    # and the plate below follow it. Without it (drivers registered before the harmonisation), they are typed here.
    vehicule_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    categorie = models.CharField(max_length=20, help_text='Gamme du référentiel mobilité (code)')
    # Every range they can drive (codes of the mobility referential), the main one (`categorie`) first: a driver of
    # the owners' vehicles often drives a saloon as well as a SUV or a van. Empty for the records before the list
    gammes = models.JSONField(default=list, blank=True, help_text='Gammes conduites, la principale en premier')
    vehicule = models.CharField(max_length=120, help_text='Marque, modèle et couleur')
    immatriculation = models.CharField(max_length=20)
    actif = models.BooleanField(default=True)
    excellence = models.BooleanField(
        default=False, db_default=False,
        help_text='Statut « Chauffeur Excellence » (revu chaque trimestre) : 6 500 FCFA par jour au lieu de 6 000',
    )
    # Level (Standard, Excellence): proposed each quarter from the rides, the travellers' ratings and the incidents,
    # then validated by the team; `excellence` follows it (the driver's pay reads it)
    niveau = models.CharField(max_length=12, choices=NIVEAUX, default='standard', db_default='standard')
    niveau_depuis = models.DateTimeField(null=True, blank=True)
    # Founders Programme (the 10 first drivers, 6 months): Excellence from fewer missions. Dates entered by the team
    fondateur_debut = models.DateField(null=True, blank=True, help_text='Programme Fondateurs : premier jour')
    fondateur_fin = models.DateField(null=True, blank=True, help_text='Programme Fondateurs : dernier jour (6 mois)')
    # Profile photo: shown to the traveller once the driver is assigned; without a photo validated by the team, no ride
    photo = models.ImageField(upload_to='chauffeurs/', blank=True)
    photo_validee = models.BooleanField(default=False, db_default=False)
    photo_validee_le = models.DateTimeField(null=True, blank=True)
    photo_validee_par_id = models.UUIDField(null=True, blank=True)
    # Mobile Money account for their payouts
    pays_versement = models.CharField(max_length=2, choices=PAYS_CHOICES)
    operateur_versement = models.CharField(max_length=30, choices=OPERATEUR_CHOICES)
    numero_versement = models.CharField(max_length=15, help_text='Sans l\'indicatif')
    # F-16: optional; a district, never a precise address
    quartier = models.CharField(max_length=80, blank=True, default='', db_default='')
    nationalite = models.CharField(max_length=60, blank=True, default='', db_default='')
    titulaire_mobile_money = models.CharField(max_length=120, blank=True, default='', db_default='',
                                              help_text='Nom du titulaire du compte Mobile Money')
    # Driver record C4 part 2 (harmonisation of 26 November 2026, T-H4 / T-H18); the documents (identity, licence,
    # criminal record, training) are in the module mobilite
    date_naissance = models.DateField(null=True, blank=True, help_text='18 ans au moins')
    langues = models.JSONField(default=list, blank=True, help_text='Langues parlées, par ex. ["fr", "ee", "en"]')
    types_missions = models.JSONField(default=list, blank=True,
                                      help_text='transfert, avec_chauffeur (voiture avec chauffeur), chauffeur_seul')
    disponibilites = models.TextField(blank=True, default='', db_default='', help_text='Jours et horaires habituels')
    contact_urgence_nom = models.CharField(max_length=120, blank=True, default='', db_default='')
    contact_urgence_telephone = models.CharField(max_length=20, blank=True, default='', db_default='')
    # Optional, told to the emergency services after an accident; empty when not given
    groupe_sanguin = models.CharField(max_length=7, choices=GROUPES_SANGUINS, blank=True, default='', db_default='')
    # Consent to the processing of the personal data (law 2019-014, T-H22): when and which text
    consentement_donnees_le = models.DateTimeField(null=True, blank=True)
    consentement_donnees_version = models.CharField(max_length=20, blank=True, default='', db_default='')
    cree_le = models.DateTimeField(auto_now_add=True)

    TYPES_MISSIONS = [('transfert', 'Transferts aéroport'), ('avec_chauffeur', 'Voiture avec chauffeur'),
                      ('chauffeur_seul', 'Chauffeur pour le véhicule du client')]

    class Meta:
        app_label = 'transferts'
        ordering = ['prenom', 'nom']
        verbose_name = 'Chauffeur partenaire'
        verbose_name_plural = 'Chauffeurs partenaires'

    def __str__(self):
        return f"{self.prenom} {self.nom} · {self.vehicule} ({self.categorie})"

    def est_fondateur(self, jour=None) -> bool:
        from django.utils import timezone

        jour = jour or timezone.localdate()
        return bool(self.fondateur_debut and self.fondateur_fin and self.fondateur_debut <= jour <= self.fondateur_fin)


class TripType(models.TextChoices):
    AIRPORT_ARRIVAL = 'airport_arrival', "Arrivée à l'aéroport"
    EVENT_RETURN = 'event_return', "Retour d'événement"


class TransfertModel(models.Model):
    STATUTS = [
        ('en_attente_paiement', 'En attente de paiement'),
        ('confirme', 'À attribuer'),
        ('chauffeur_assigne', 'Attribuée'),
        ('termine', 'Terminée'),
        ('annule', 'Annulée'),
    ]
    ANNULE_PAR = [
        ('voyageur', 'Voyageur'),
        ('plateforme', 'Kwa-Ba'),
        ('expiration', 'Paiement non effectué à temps'),
    ]
    MOYENS = [('mobile_money', 'Mobile Money'), ('carte', 'Carte bancaire'), ('paypal', 'PayPal')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    voyageur_id = models.UUIDField(db_index=True)
    reservation_id = models.UUIDField(null=True, blank=True, db_index=True, help_text='Séjour Kwa-Ba associé (facultatif)')
    # What the ride is (ADR-083): from the airport after a flight, or back home from an event
    trip_type = models.CharField(max_length=20, choices=TripType.choices, default=TripType.AIRPORT_ARRIVAL,
                                 db_default=TripType.AIRPORT_ARRIVAL)
    # Also the base of a return from an event: its fares, its time zone, its country and its drivers
    aeroport = models.ForeignKey(AeroportModel, on_delete=models.PROTECT, related_name='transferts')
    arrivee = models.DateTimeField(help_text="Heure d'atterrissage prévue, ou de départ pour un retour d'événement")
    numero_vol = models.CharField(max_length=10, blank=True, help_text="Vide pour un retour d'événement")
    pickup_address = models.CharField(max_length=255, blank=True, default='', db_default='',
                                      help_text="Lieu de prise en charge d'un retour d'événement")
    # Event of the ticketing module (ADR-019: no foreign key), for a return only
    event_id = models.UUIDField(null=True, blank=True, db_index=True)
    passagers = models.PositiveSmallIntegerField()
    bagages = models.PositiveSmallIntegerField()
    categorie = models.CharField(max_length=20, help_text='Gamme du référentiel mobilité (code)')
    destination = models.CharField(max_length=255, help_text='Adresse de dépose')
    # Arrival zone of the reference price (F-04); its price and the rules are frozen in `tarifs_snapshot` at booking
    zone = models.CharField(max_length=20, choices=[(z, NOMS_ZONES[z]) for z in ZONES], default=GREATER_LOME,
                            db_default=GREATER_LOME)
    tarifs_snapshot = models.JSONField(default=dict, blank=True)
    # Abroad (R7, F-08): board and lodging of the driver, set by an agent before the payment; added to the price paid
    # and paid in full to the driver (Kwa-Ba's commission does not change)
    logement_repas = models.PositiveIntegerField(default=0, db_default=0)
    logement_fixe = models.BooleanField(default=False, db_default=False)
    telephone = models.CharField(max_length=20, help_text='Numéro du voyageur, joignable à l\'arrivée (WhatsApp)')
    message = models.TextField(blank=True)

    prix = models.PositiveIntegerField()
    commission = models.PositiveIntegerField()
    majoration_nuit = models.BooleanField(default=False)
    # Included in `prix`, frozen at the booking and paid in full to the driver (ADR-083, returns from an event only)
    night_bonus = models.PositiveIntegerField(default=0, db_default=0, help_text='Prime de nuit du chauffeur, en FCFA')
    moyen = models.CharField(max_length=20, choices=MOYENS, default='mobile_money')

    statut = models.CharField(max_length=20, choices=STATUTS, default='en_attente_paiement')
    expire_le = models.DateTimeField(null=True, blank=True)
    # Version of the terms of sale accepted at booking (CGV art. 23.1, ADR-067); empty for the bookings made before
    terms_of_sale_version_id = models.UUIDField(null=True, blank=True)
    # Pending payment emails: 0 none, 1 "to pay before", 2 reminder sent, 3 cancellation notified
    relance_paiement = models.PositiveSmallIntegerField(default=0, editable=False)
    annule_par = models.CharField(max_length=20, choices=ANNULE_PAR, blank=True)
    annule_le = models.DateTimeField(null=True, blank=True)
    chauffeur = models.ForeignKey(ChauffeurModel, on_delete=models.PROTECT, null=True, blank=True, related_name='transferts')
    # Split of the price by role, frozen at the assignment (T-H14, T-H25): the vehicle record driven and its owner,
    # the owner's price for this airport (the fare by default), the driver's part (fixed in Grand Lomé, day rate plus
    # allowance abroad) and the owner's part (85 % of their price, minus the driver's part). Kwa-Ba keeps the rest
    # (`commission`). Without a vehicle record (drivers registered before), the driver receives the whole 85 %.
    vehicule_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    proprietaire_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    prix_vehicule = models.PositiveIntegerField(null=True, blank=True)
    part_chauffeur = models.PositiveIntegerField(default=0, db_default=0)
    part_proprietaire = models.PositiveIntegerField(default=0, db_default=0)
    jours_mission = models.PositiveSmallIntegerField(default=1, db_default=1, help_text='Transfert transfrontalier')
    nuitees = models.PositiveSmallIntegerField(default=0, db_default=0, help_text='Transfert transfrontalier')
    # End of the mission (F-12, decision 16): the traveller gives the code to the driver, who enters it → « Terminée »,
    # invoice and payouts. Without it, closed automatically after the planned end; the payouts wait for an agent
    code_fin = models.CharField(max_length=6, blank=True, default='', db_default='')
    termine_le = models.DateTimeField(null=True, blank=True)
    cloture = models.CharField(max_length=10, blank=True, default='', db_default='', choices=[
        ('code', 'Code de fin de mission'), ('auto', 'Clôture automatique sans code'), ('agent', "Code saisi par l'agent")])
    fin_a_confirmer = models.BooleanField(default=False, db_default=False, help_text='Versements bloqués : à confirmer')
    fin_confirmee_le = models.DateTimeField(null=True, blank=True)
    fin_confirmee_par_id = models.UUIDField(null=True, blank=True)
    fin_litige = models.TextField(blank=True, default='', db_default='', help_text='Signalée en litige par un agent')
    # Emails sent by the worker (one flag per email: a failed sending is retried, never doubled)
    confirmation_notifiee = models.BooleanField(default=False, help_text='Paiement confirmé au voyageur')
    avis_chauffeur_demande = models.BooleanField(default=False, db_default=False,
                                                 help_text='Avis sur le chauffeur demandé au voyageur')
    admins_notifies = models.BooleanField(default=False, help_text='Administrateurs prévenus : chauffeur à attribuer')
    alerte_sans_chauffeur = models.BooleanField(default=False, help_text='Alerte : arrivée dans moins de 24 h sans chauffeur')
    chauffeur_notifie = models.BooleanField(default=False, help_text='Coordonnées du chauffeur envoyées au voyageur')
    course_envoyee_chauffeur = models.BooleanField(default=False, help_text='Détail de la course envoyé au chauffeur')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'transferts'
        ordering = ['-arrivee']
        verbose_name = 'Transfert aéroport'
        verbose_name_plural = 'Transferts aéroport'
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(trip_type=TripType.AIRPORT_ARRIVAL, pickup_address='')
                           | models.Q(trip_type=TripType.EVENT_RETURN, numero_vol='') & ~models.Q(pickup_address='')),
                name='transfer_pickup_matches_trip_type'),
            models.CheckConstraint(
                condition=models.Q(night_bonus=0) | models.Q(trip_type=TripType.EVENT_RETURN,
                                                             night_bonus__lte=models.F('prix')),
                name='transfer_night_bonus_on_returns_only'),
            models.CheckConstraint(
                condition=(models.Q(trip_type=TripType.AIRPORT_ARRIVAL, event_id__isnull=True)
                           | models.Q(trip_type=TripType.EVENT_RETURN, event_id__isnull=False)),
                name='transfer_event_on_returns_only'),
        ]

    def __str__(self):
        return f"{self.reference} · {self.aeroport_id} → {self.destination[:40]}"

    @cached_property
    def voyageur(self):
        from apps.users.api import compte
        return compte(self.voyageur_id)

    @property
    def reference(self):
        return f"TRF-{str(self.id)[:6].upper()}"

    @property
    def montant_chauffeur(self):
        """What the driver receives: their part frozen at the assignment (T-H14), else 85 % of the price."""
        return self.part_chauffeur or (self.prix - self.commission)


class VersementChauffeurModel(models.Model):
    """Payment of the driver after the ride (same rules as the payouts to hosts)."""
    STATUTS = [
        ('planifie', 'Planifié'),
        ('en_cours', 'En cours'),
        ('envoye', 'Envoyé'),
        ('echoue', 'Échoué'),
        ('annule', 'Annulé'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transfert = models.OneToOneField(TransfertModel, on_delete=models.PROTECT, related_name='versement')
    chauffeur = models.ForeignKey(ChauffeurModel, on_delete=models.PROTECT, related_name='versements')
    montant_brut = models.PositiveIntegerField()
    commission = models.PositiveIntegerField()
    montant = models.PositiveIntegerField()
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
    notifie = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'transferts'
        ordering = ['date_prevue']
        verbose_name = 'Versement à un chauffeur'
        verbose_name_plural = 'Versements aux chauffeurs'

    def __str__(self):
        return f"{self.montant} FCFA → {self.chauffeur} ({self.get_statut_display()})"


class VersementProprietaireTransfertModel(models.Model):
    """The owner's part of a transfer driven with their vehicle (T-H14): a payout line of its own, also when the owner
    drove (their driver's pay is the other line), so that the books keep driver's pay and owner's income apart. Same
    rules as the drivers' payouts."""
    STATUTS = VersementChauffeurModel.STATUTS

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transfert = models.OneToOneField(TransfertModel, on_delete=models.PROTECT, related_name='versement_proprietaire')
    proprietaire_id = models.BigIntegerField(db_index=True, help_text='Fiche propriétaire (module locations)')
    montant_brut = models.PositiveIntegerField()
    commission = models.PositiveIntegerField()
    montant = models.PositiveIntegerField()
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
    notifie = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_versement_proprietaire'
        ordering = ['date_prevue']
        verbose_name = "Versement à un propriétaire (transfert)"
        verbose_name_plural = 'Versements aux propriétaires (transferts)'

    def __str__(self):
        return f"{self.montant} FCFA → propriétaire {self.proprietaire_id} ({self.get_statut_display()})"


class PrixVehiculeTransfertModel(models.Model):
    """The owner's price of a vehicle for transfers from an airport (T-H25), within the band of the Kwa-Ba fare of
    its range: fare × (1 − margin) to fare × (1 + margin), margin `transfert_marge_proprio` (20 %). The traveller pays
    the fare of the range; the owner's part is computed on their price."""
    vehicule_id = models.BigIntegerField(db_index=True, help_text='Fiche Véhicule (module locations)')
    aeroport = models.ForeignKey(AeroportModel, on_delete=models.CASCADE, related_name='prix_vehicules')
    zone = models.CharField(max_length=20, choices=[(z, NOMS_ZONES[z]) for z in ZONES], default=GREATER_LOME,
                            db_default=GREATER_LOME)
    prix = models.PositiveIntegerField()
    maj_le = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_prix_vehicule'
        verbose_name = 'Prix de transfert d\'un véhicule'
        constraints = [models.UniqueConstraint(fields=['vehicule_id', 'aeroport', 'zone'], name='un_prix_par_vehicule_et_trajet')]


class AvisChauffeurModel(models.Model):
    """The traveller's rating of their driver after a ride (a transfer, or a rental with a driver): seen by the team,
    never public. One per ride."""
    OBJETS = [('transfert', 'Transfert'), ('location', 'Location avec chauffeur')]
    NOTE = [MinValueValidator(1), MaxValueValidator(5)]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    chauffeur = models.ForeignKey(ChauffeurModel, on_delete=models.PROTECT, related_name='avis')
    objet_type = models.CharField(max_length=10, choices=OBJETS)
    objet_id = models.UUIDField()
    voyageur_id = models.UUIDField()
    note = models.PositiveSmallIntegerField(validators=NOTE)
    ponctualite = models.PositiveSmallIntegerField(validators=NOTE)
    conduite = models.PositiveSmallIntegerField(validators=NOTE)
    amabilite = models.PositiveSmallIntegerField(validators=NOTE)
    commentaire = models.TextField(blank=True, default='')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_avis_chauffeur'
        ordering = ['-cree_le']
        verbose_name = 'Avis sur un chauffeur'
        constraints = [
            models.UniqueConstraint(fields=['objet_type', 'objet_id'], name='un_avis_chauffeur_par_course'),
            models.CheckConstraint(condition=models.Q(note__gte=1, note__lte=5, ponctualite__gte=1, ponctualite__lte=5,
                                                      conduite__gte=1, conduite__lte=5, amabilite__gte=1,
                                                      amabilite__lte=5), name='avis_chauffeur_notes_1_a_5'),
        ]


class IncidentChauffeurModel(models.Model):
    """An incident the team records on a driver: read by the level review. Any of them but « autre » within the period
    bars Excellence (driver charter B6); a serious one also takes Excellence away at once."""
    TYPES = [('grave', 'Incident grave'), ('retard', 'Retard de plus de 15 min'), ('absence', 'Absence'),
             ('plainte', 'Plainte fondée'), ('accident', 'Accident responsable'), ('autre', 'Autre')]

    id = models.BigAutoField(primary_key=True)
    chauffeur = models.ForeignKey(ChauffeurModel, on_delete=models.PROTECT, related_name='incidents')
    type = models.CharField(max_length=10, choices=TYPES)
    date = models.DateField()
    description = models.TextField()
    reference = models.CharField(max_length=40, blank=True, default='', help_text='Transfert ou location concerné')
    par_id = models.UUIDField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_incident_chauffeur'
        ordering = ['-date', '-id']
        verbose_name = 'Incident de chauffeur'


class NiveauChauffeurModel(models.Model):
    """A change of a driver's level, validated by the team: the level proposed, the one kept, why, and the figures it
    relied on. Append only."""
    id = models.BigAutoField(primary_key=True)
    chauffeur = models.ForeignKey(ChauffeurModel, on_delete=models.PROTECT, related_name='niveaux')
    avant = models.CharField(max_length=12, choices=NIVEAUX_HISTORIQUE)
    apres = models.CharField(max_length=12, choices=NIVEAUX_HISTORIQUE)
    propose = models.CharField(max_length=12, choices=NIVEAUX_HISTORIQUE)
    motif = models.TextField(blank=True, default='')
    chiffres = models.JSONField(default=dict)
    par_id = models.UUIDField(null=True, blank=True)
    le = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_niveau_chauffeur'
        ordering = ['-le']
        verbose_name = 'Niveau de chauffeur'


class ZoneTransfertModel(models.Model):
    """Arrival zone of the transfers (F-04): the zones of the shared referential (shared/coastal_zones, the same codes
    as Evasion, C-P1-10). The driver's part of a ride to the zone (F-07): Grand Lomé reads `transfert_part_chauffeur`;
    another zone has its own part, entered by the team, and stays closed to booking without it."""

    code = models.CharField(max_length=20, primary_key=True, choices=[(z, NOMS_ZONES[z]) for z in ZONES])
    actif = models.BooleanField(default=True)
    part_chauffeur = models.PositiveIntegerField(null=True, blank=True,
                                                 help_text='FCFA par course (Grand Lomé : paramètre transfert_part_chauffeur)')
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        app_label = 'transferts'
        ordering = ['ordre', 'code']
        verbose_name = "Zone d'arrivée"
        verbose_name_plural = "Zones d'arrivée"

    def __str__(self):
        return NOMS_ZONES.get(self.code, self.code)


from .event_return_models import EventReturnOfferModel  # noqa: E402, F401  (its own file, registered with the others)
from .return_guarantee_models import ReturnGuaranteeClaimModel  # noqa: E402, F401  (same)
