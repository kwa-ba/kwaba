"""Car hire, with or without a driver, and driver for the customer's vehicle (mobility offer of
18 October 2026, terms of sale art. 6.5 and 14).

Each vehicle is the listing of a partner owner, entered by the team: the owner sets their price per day and
their deposit (none, one or two days, 100,000 FCFA at most); they stay invisible to the traveller. The driver
(Kwa-Ba partner driver) is charged separately: 7,000 FCFA per day, travel allowances on top. Nothing is offered
until the administration has filled in the settings, at least one vehicle with a price and a place.
"""
import uuid
from functools import cached_property

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.paiements.api import OPERATEUR_CHOICES, PAYS_CHOICES

FUSEAUX = [
    ('Africa/Lome', 'Togo, Ghana, Burkina Faso, Mali, Côte d\'Ivoire, Sénégal (UTC)'),
    ('Africa/Porto-Novo', 'Bénin, Niger, Nigeria (UTC+1)'),
]
CAUTION_MAX = 100_000  # FCFA, deposit cap (terms of sale, art. 14.3): the default of `caution_vehicule_plafond`


def plafond_caution() -> int:
    """Deposit cap, Finance → Paramètres (`caution_vehicule_plafond`, F-10)."""
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return int(finance.parametre('caution_vehicule_plafond'))
    except ValueError:
        return CAUTION_MAX


def _fourchettes_defaut() -> dict:
    return {'citadine': [20000, 30000], 'suv': [35000, 50000], 'minibus': [60000, 80000]}


class ParametresLocationModel(models.Model):
    """Rental rules (a single row): without it, rental is not offered."""
    # No longer read (T-H10, 28 November 2026): the commission is the parameter `commission_vehicule` of Finance →
    # Paramètres. Kept so that the migration can be undone; to drop once the harmonisation is in production.
    commission_pourcent = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)],
        default=15, db_default=15,
        help_text='Obsolète : la commission se règle dans Finance → Paramètres (commission_vehicule)',
    )
    delai_min_jours = models.PositiveSmallIntegerField(
        default=2, validators=[MinValueValidator(1)],
        help_text='Réservation au plus tard N jours avant la prise du véhicule (temps de préparation du propriétaire)',
    )
    duree_max_jours = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)], help_text='Durée maximale d\'une location')
    annulation_gratuite_heures = models.PositiveSmallIntegerField(
        help_text='Remboursement intégral si le voyageur annule au moins N heures avant la prise (48) ; 50 % ensuite '
                  "jusqu'à 24 heures avant, rien après",
    )
    conditions = models.TextField(
        blank=True, help_text='Affiché au voyageur avant de réserver : âge minimum, permis, carburant, kilométrage…',
    )
    caution_en_ligne = models.BooleanField(
        default=True, db_default=True,
        help_text="La caution est payée en ligne avec la location et gardée par Kwa-Ba jusqu'au retour du véhicule "
                  "(sinon, le voyageur la règle au propriétaire à la remise)",
    )
    restitution_caution_heures = models.PositiveSmallIntegerField(
        default=48, db_default=48, validators=[MinValueValidator(1)],
        help_text='Après le retour, délai laissé au propriétaire pour signaler un dommage ; la caution, moins la retenue, '
                  'est ensuite remboursée au voyageur',
    )
    # F-11: market price range shown next to the price of a vehicle, never a refusal ({gamme: [min, max]})
    fourchettes_prix = models.JSONField(default=_fourchettes_defaut, blank=True,
                                        help_text='Fourchette de prix du marché par gamme (indication) : {"suv": [35000, 50000]}')
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Paramètres de la location'
        verbose_name_plural = 'Paramètres de la location'

    def __str__(self):
        return 'Paramètres de la location'

    def save(self, *args, **kwargs):
        self.pk = 1  # a single row
        super().save(*args, **kwargs)

    @classmethod
    def courants(cls):
        return cls.objects.filter(pk=1).first()


class CategorieVehiculeModel(models.Model):
    """A real vehicle of a partner owner (T-H3: one record per vehicle, the range is an attribute): offered to the
    traveller in rental with their price, deposit and options, and/or driven by a partner driver for the transfers.

    Historical technical name ("category"): until 22 October 2026, it was a Kwa-Ba fixed-price category.
    """
    BOITES = [('manuelle', 'Manuelle'), ('automatique', 'Automatique')]
    CARBURANTS = [('essence', 'Essence'), ('diesel', 'Diesel'), ('hybride', 'Hybride'), ('electrique', 'Électrique')]
    CAUTIONS = [(0, 'Sans caution'), (1, 'Une journée de location'), (2, 'Deux journées de location')]

    nom = models.CharField(max_length=80, help_text='Par ex. « Toyota RAV4 2019 »')
    # Range of the mobility referential (T-H1), the same word as for the transfers
    gamme = models.CharField(max_length=20, db_index=True, help_text='Gamme du référentiel mobilité (code)')
    exemple_modele = models.CharField(max_length=120, blank=True, help_text='Marque et modèle, par ex. « Toyota RAV4 »')
    description = models.TextField(blank=True)
    places = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    bagages = models.PositiveSmallIntegerField(default=2, help_text='Grandes valises')
    boite = models.CharField(max_length=20, choices=BOITES, default='manuelle')
    carburant = models.CharField(max_length=20, choices=CARBURANTS, default='essence')
    climatisation = models.BooleanField(default=True)
    proprietaire = models.ForeignKey(
        'PartenaireLocationModel', on_delete=models.PROTECT, null=True, blank=True, related_name='vehicules',
        help_text='Propriétaire partenaire (jamais montré au voyageur)',
    )
    prix_jour = models.PositiveIntegerField(null=True, blank=True, help_text='FCFA par jour, fixé par le propriétaire (sans le chauffeur)')
    sans_chauffeur = models.BooleanField(default=True, db_default=True, help_text='Proposé sans chauffeur (le voyageur conduit)')
    avec_chauffeur = models.BooleanField(default=True, db_default=True, help_text='Proposé avec un chauffeur partenaire (7 000 FCFA par jour en plus)')
    caution_jours = models.PositiveSmallIntegerField(
        choices=CAUTIONS, default=0, db_default=0,
        help_text='Choisie par le propriétaire (sans chauffeur seulement) ; plafonnée à 100 000 FCFA',
    )
    caution = models.PositiveIntegerField(
        default=0, help_text="FCFA, calculée : journées de caution × prix par jour, 100 000 au plus. Payée en ligne et "
                             "gardée par Kwa-Ba jusqu'au retour",
    )
    # Self-drive (R11, F-10): the excess charged to the driver, shown on the listing and the summary (0 accepted), and
    # the owner's undertakings on their insurance (no proof: contract B4 recalls their responsibility)
    franchise = models.PositiveIntegerField(
        null=True, blank=True, help_text="Franchise à la charge du conducteur (FCFA, 0 si aucune) : obligatoire sans chauffeur")
    assurance_autre_conducteur = models.BooleanField(
        default=False, db_default=False, help_text='Engagement du propriétaire : « Mon assurance couvre un autre conducteur »')
    assurance_chauffeur_passagers = models.BooleanField(
        default=False, db_default=False,
        help_text='Engagement du propriétaire : « Mon assurance couvre la conduite par un chauffeur partenaire et le '
                  'transport de mes passagers » (B4 art. 5.2)')
    immatriculation = models.CharField(max_length=20, blank=True, default='', db_default='')
    annee = models.PositiveSmallIntegerField(null=True, blank=True)
    assurance_fin = models.DateField(null=True, blank=True, help_text="Fin de validité de l'assurance : véhicule retiré après")
    visite_technique_fin = models.DateField(null=True, blank=True, help_text='Fin de validité de la visite technique : véhicule retiré après')
    # Decision 15 (F-14): with an appointment for the new test, the vehicle stays online 7 days after the end
    visite_technique_rdv = models.DateField(null=True, blank=True, help_text='Rendez-vous de la nouvelle visite technique')
    # Vehicle record C4 / owner contract B4 (harmonisation of 26 November 2026, T-H5 / T-H20); the documents (registration
    # card, insurance, roadworthiness test) are in the module mobilite, their validity copied in the two dates above
    numero_chassis = models.CharField(max_length=30, blank=True, default='', db_default='', help_text='Numéro VIN')
    premiere_circulation = models.DateField(null=True, blank=True, help_text='Première mise en circulation')
    couleur = models.CharField(max_length=40, blank=True, default='', db_default='')
    kilometrage = models.PositiveIntegerField(null=True, blank=True)
    equipements_securite = models.JSONField(default=list, blank=True,
                                            help_text='Par ex. ["ceintures_arriere", "airbags", "siege_enfant", "trousse", "extincteur"]')
    km_inclus_jour = models.PositiveIntegerField(null=True, blank=True, help_text='Kilomètres inclus par jour (vide : illimité)')
    sortie_territoire = models.BooleanField(default=False, db_default=False, help_text='Peut sortir du Togo (assurance des pays traversés)')
    zone_prise_en_charge = models.CharField(max_length=160, blank=True, default='', db_default='')
    fumeur = models.BooleanField(default=False, db_default=False, help_text='Fumer est permis dans le véhicule')
    animaux = models.BooleanField(default=False, db_default=False, help_text='Animaux acceptés')
    actif = models.BooleanField(default=False, help_text='Proposé aux voyageurs (avec un prix)')
    ordre = models.PositiveSmallIntegerField(default=0)

    EQUIPEMENTS = [('ceintures_arriere', 'Ceintures à l\'arrière'), ('airbags', 'Airbags'),
                   ('siege_enfant', 'Siège enfant disponible'), ('trousse', 'Trousse de secours'),
                   ('extincteur', 'Extincteur'), ('triangle', 'Triangle de signalisation'), ('roue', 'Roue de secours')]

    class Meta:
        ordering = ['ordre', 'places', 'nom']
        verbose_name = 'Véhicule'
        verbose_name_plural = 'Véhicules'

    def __str__(self):
        return f"{self.nom} ({self.gamme}, {self.places} places)"

    def save(self, *args, **kwargs):
        self.caution = min(self.caution_jours * (self.prix_jour or 0), plafond_caution())
        super().save(*args, **kwargs)

    @property
    def sans_chauffeur_possible(self) -> bool:
        """Self-drive needs the excess entered and the owner's undertaking on their insurance (F-10, R-22, R-29)."""
        return self.sans_chauffeur and self.franchise is not None and self.assurance_autre_conducteur

    def propose(self, formule: str) -> bool:
        return bool(self.prix_jour) and (self.avec_chauffeur if formule == 'avec_chauffeur' else self.sans_chauffeur_possible)


class PhotoVehiculeModel(models.Model):
    """Photos of a vehicle; the first one (lowest order) is the main photo. The 8 angles of record C4 (T-H5) are each
    required once before the vehicle is published; other photos have no angle."""
    MAX_PAR_CATEGORIE = 12
    ANGLES = [('avant', 'Avant'), ('arriere', 'Arrière'), ('gauche', 'Côté gauche'), ('droite', 'Côté droit'),
              ('interieur_avant', 'Intérieur avant'), ('interieur_arriere', 'Intérieur arrière'),
              ('tableau_de_bord', 'Tableau de bord (compteur)'), ('coffre', 'Coffre')]

    categorie = models.ForeignKey(CategorieVehiculeModel, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='locations/')
    angle = models.CharField(max_length=20, choices=ANGLES, blank=True, default='', db_default='')
    ordre = models.PositiveSmallIntegerField(default=0)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Photo de véhicule'
        verbose_name_plural = 'Photos de véhicules'

    def __str__(self):
        return f"{self.categorie.nom} · photo {self.ordre + 1}"


class LieuRemiseModel(models.Model):
    """Where the vehicle (or the driver) is handed over and returned: airport, agency, or delivery to the traveller's address."""
    nom = models.CharField(max_length=120, help_text='Par ex. « Aéroport de Lomé » ou « Livraison à votre adresse, Lomé »')
    ville = models.CharField(max_length=100)
    fuseau = models.CharField(max_length=40, choices=FUSEAUX, help_text='Heure locale des réservations')
    adresse_requise = models.BooleanField(default=False, help_text='Le voyageur indique une adresse (livraison)')
    frais = models.PositiveIntegerField(default=0, help_text='FCFA ajoutés à la location, à la remise et au retour')
    # Single referential of the places (T-H8): this handover place is an airport of the transfers (IATA code). Its
    # name, town and time zone then follow the airport: « Aéroport de Lomé » exists once, used by both products.
    aeroport_code = models.CharField(max_length=3, blank=True, default='', db_default='', db_index=True)
    actif = models.BooleanField(default=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['ville', 'ordre', 'nom']
        verbose_name = 'Lieu de remise'
        verbose_name_plural = 'Lieux de remise'

    def __str__(self):
        return f"{self.nom} ({self.ville})"


class PartenaireLocationModel(models.Model):
    """Partner vehicle owner (individual or agency), paid by Mobile Money after each rental, minus the commission:
    15 %, 10 % during the Founders Programme, 12 % with the Loyal Owner status."""
    nom = models.CharField(max_length=120, help_text="Nom du propriétaire ou de l'agence")
    contact = models.CharField(max_length=120, help_text='Personne à contacter')
    telephone = models.CharField(max_length=20, help_text="Avec l'indicatif, par ex. +228 90 00 00 00")
    email = models.EmailField(blank=True, help_text='Facultatif : reçoit le détail des locations attribuées')
    # Kwa-Ba account of the owner: the same account may also be a partner driver (module transferts), the roles add
    # up (decision 3 of 26 November 2026)
    compte_id = models.UUIDField(null=True, blank=True, unique=True)
    categories = models.ManyToManyField(CategorieVehiculeModel, related_name='partenaires', blank=True,
                                        help_text='Ancien catalogue : véhicules sans propriétaire que ce partenaire peut fournir')
    lieux = models.ManyToManyField(LieuRemiseModel, related_name='partenaires', help_text='Lieux où il remet ses véhicules')
    actif = models.BooleanField(default=True)
    fondateur_debut = models.DateField(null=True, blank=True, help_text='Programme Fondateurs (20 premiers) : premier jour à 10 %')
    fondateur_fin = models.DateField(null=True, blank=True, help_text='Programme Fondateurs : dernier jour à 10 % (6 mois)')
    pays_versement = models.CharField(max_length=2, choices=PAYS_CHOICES)
    operateur_versement = models.CharField(max_length=30, choices=OPERATEUR_CHOICES)
    numero_versement = models.CharField(max_length=15, help_text="Sans l'indicatif")
    titulaire_mobile_money = models.CharField(max_length=120, blank=True, default='', db_default='',
                                              help_text='Nom du titulaire du compte Mobile Money')
    # Owner record (EX-06, harmonisation of 26 November 2026, T-H6 / T-H19): an individual or a company; the identity
    # document (and the trade register of a company) are in the module mobilite
    TYPES = [('particulier', 'Particulier'), ('entreprise', 'Entreprise (agence de location)')]
    type_partenaire = models.CharField(max_length=12, choices=TYPES, default='particulier', db_default='particulier')
    rccm = models.CharField(max_length=40, blank=True, default='', db_default='', help_text='Entreprise : RCCM')
    nif = models.CharField(max_length=40, blank=True, default='', db_default='', help_text='Entreprise : NIF')
    representant = models.CharField(max_length=120, blank=True, default='', db_default='',
                                    help_text='Entreprise : représentant légal')
    # Consent to the processing of the personal data (law 2019-014, T-H22): when and which text
    consentement_donnees_le = models.DateTimeField(null=True, blank=True)
    consentement_donnees_version = models.CharField(max_length=20, blank=True, default='', db_default='')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom']
        verbose_name = 'Propriétaire de véhicules'
        verbose_name_plural = 'Propriétaires de véhicules'

    def __str__(self):
        return self.nom


class LocationModel(models.Model):
    STATUTS = [
        ('en_attente_paiement', 'En attente de paiement'),
        ('confirmee', 'À attribuer'),
        ('partenaire_assigne', 'Attribuée'),
        ('terminee', 'Terminée'),
        ('annulee', 'Annulée'),
    ]
    FORMULES = [('sans_chauffeur', 'Voiture seule'), ('avec_chauffeur', 'Avec chauffeur'),
                ('chauffeur_seul', 'Chauffeur pour votre véhicule')]
    ANNULEE_PAR = [('voyageur', 'Voyageur'), ('plateforme', 'Kwa-Ba'), ('expiration', 'Paiement non effectué à temps')]
    MOYENS = [('mobile_money', 'Mobile Money'), ('carte', 'Carte bancaire'), ('paypal', 'PayPal')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    voyageur_id = models.UUIDField(db_index=True)
    reservation_id = models.UUIDField(
        null=True, blank=True, db_index=True,
        help_text='Séjour Kwa-Ba associé (facultatif) : avec un chauffeur, Pack Séjour (frais du logement à 3 %)',
    )
    categorie = models.ForeignKey(CategorieVehiculeModel, on_delete=models.PROTECT, null=True, blank=True,
                                  related_name='locations', help_text='Véhicule ; vide pour un chauffeur seul')
    formule = models.CharField(max_length=20, choices=FORMULES)
    lieu_prise = models.ForeignKey(LieuRemiseModel, on_delete=models.PROTECT, related_name='+')
    adresse_prise = models.CharField(max_length=255, blank=True)
    lieu_retour = models.ForeignKey(LieuRemiseModel, on_delete=models.PROTECT, related_name='+')
    adresse_retour = models.CharField(max_length=255, blank=True)
    debut = models.DateTimeField(help_text='Prise du véhicule (ou début de la mission)')
    fin = models.DateTimeField(help_text='Retour du véhicule (ou fin de la mission)')
    passagers = models.PositiveSmallIntegerField()
    telephone = models.CharField(max_length=20, help_text='Numéro du voyageur (WhatsApp)')
    precisions = models.TextField(help_text='Ce que le voyageur veut : trajets prévus, siège enfant, horaires…')
    # Car only: the driver
    conducteur = models.CharField(max_length=120, blank=True)
    # Declared at booking (F-10): blocked under 23 years old or 2 years of licence (settings). The number and the photo
    # of the licence are checked at the handover of the keys, on the check-in report (not online)
    conducteur_naissance = models.DateField(null=True, blank=True)
    permis_obtenu_le = models.DateField(null=True, blank=True)
    permis_numero = models.CharField(max_length=40, blank=True)
    permis_pays = models.CharField(max_length=60, blank=True)
    permis_verifie_le = models.DateTimeField(null=True, blank=True, help_text='Permis vu en original à la remise des clés')
    franchise = models.PositiveIntegerField(null=True, blank=True, help_text='Franchise du véhicule, figée à la réservation')
    # With a driver: days outside Lomé (travel allowances) and driver asked for again ("My driver")
    jours_hors_lome = models.PositiveSmallIntegerField(default=0, db_default=0, help_text='Jours dans le pays hors de Lomé')
    jours_hors_pays = models.PositiveSmallIntegerField(default=0, db_default=0)
    chauffeur_demande_id = models.BigIntegerField(
        null=True, blank=True, db_index=True, help_text='« Mon chauffeur » : chauffeur que le voyageur redemande',
    )

    # Prices frozen at booking (rates may change afterwards). prix = vehicle + places + driver + allowances
    jours = models.PositiveSmallIntegerField()
    prix_jour = models.PositiveIntegerField(help_text='Prix du véhicule par jour (0 pour un chauffeur seul)')
    frais_lieux = models.PositiveIntegerField()
    prix_chauffeur = models.PositiveIntegerField(default=0, db_default=0, help_text='7 000 FCFA par jour')
    primes = models.PositiveIntegerField(default=0, db_default=0, help_text='Primes de déplacement, reversées au chauffeur')
    prix = models.PositiveIntegerField(help_text='Total payé par le voyageur (hors caution)')
    commission = models.PositiveIntegerField(help_text='Commission de Kwa-Ba sur le prix du véhicule (payée par le propriétaire)')
    part_kwaba_chauffeur = models.PositiveIntegerField(default=0, db_default=0, help_text='1 000 FCFA par jour, 500 en Excellence ou en « Mon chauffeur »')
    caution = models.PositiveIntegerField(default=0)
    caution_reduite = models.BooleanField(
        default=False, db_default=False,
        help_text='Caution divisée par deux : client fidèle, 3 locations sans incident (CGV art. 14.3)',
    )
    # Deposit paid online with the rental (frozen at booking): Kwa-Ba keeps it until the return, then refunds it
    # to the traveller minus the withheld amount (damage reported by the owner, paid to them). Otherwise, paid to
    # the owner at the vehicle handover (rentals booked before the online deposit).
    caution_en_ligne = models.BooleanField(default=False, db_default=False)
    caution_retenue = models.PositiveIntegerField(default=0, db_default=0, help_text='Gardée sur la caution et versée au propriétaire')
    caution_motif = models.CharField(max_length=255, blank=True, default='', db_default='', help_text='Motif de la retenue')
    caution_restituee_le = models.DateTimeField(null=True, blank=True, help_text='Remboursement de la caution prévu')
    # Withholdings computed from the return check-in report (F-10): proposed, contestable by the traveller within 7 days,
    # decided by Kwa-Ba (the amount withheld above); the deposit waits for the decision
    retenue_proposee = models.PositiveIntegerField(default=0, db_default=0)
    retenue_detail = models.JSONField(default=dict, blank=True)
    retenue_proposee_le = models.DateTimeField(null=True, blank=True)
    retenue_contestee_le = models.DateTimeField(null=True, blank=True)
    retenue_contestation = models.TextField(blank=True, default='', db_default='')
    retenue_decidee_le = models.DateTimeField(null=True, blank=True)
    # Stay Pack + Driver: service fees given back on the linked stay when this rental was paid. Granted for the rental:
    # kept from its refund if the traveller cancels it.
    reduction_pack_sejour = models.PositiveIntegerField(default=0, db_default=0)
    moyen = models.CharField(max_length=20, choices=MOYENS, default='mobile_money')

    statut = models.CharField(max_length=20, choices=STATUTS, default='en_attente_paiement')
    expire_le = models.DateTimeField(null=True, blank=True)
    # Version of the terms of sale accepted at booking (CGV art. 23.1, ADR-067); empty for the bookings made before
    terms_of_sale_version_id = models.UUIDField(null=True, blank=True)
    # Pending payment emails: 0 none, 1 "to pay before", 2 reminder sent, 3 cancellation notified
    relance_paiement = models.PositiveSmallIntegerField(default=0, editable=False)
    annulee_par = models.CharField(max_length=20, choices=ANNULEE_PAR, blank=True)
    annulee_le = models.DateTimeField(null=True, blank=True)
    # Assigned by the team
    partenaire = models.ForeignKey(PartenaireLocationModel, on_delete=models.PROTECT, null=True, blank=True, related_name='locations')
    chauffeur_partenaire_id = models.BigIntegerField(
        null=True, blank=True, db_index=True, help_text='Chauffeur partenaire de Kwa-Ba (formules avec chauffeur)',
    )
    avis_chauffeur_demande = models.BooleanField(default=False, db_default=False,
                                                 help_text='Avis sur le chauffeur demandé au voyageur')
    vehicule = models.CharField(max_length=120, blank=True, help_text='Marque, modèle et couleur du véhicule remis')
    immatriculation = models.CharField(max_length=20, blank=True)
    chauffeur_nom = models.CharField(max_length=120, blank=True, help_text='Formule avec chauffeur')
    chauffeur_telephone = models.CharField(max_length=20, blank=True)
    # Emails sent by the worker (one flag per email: a failed sending is retried, never doubled)
    confirmation_notifiee = models.BooleanField(default=False)
    admins_notifies = models.BooleanField(default=False)
    alerte_sans_partenaire = models.BooleanField(default=False)
    partenaire_notifie = models.BooleanField(default=False, help_text='Coordonnées du propriétaire et du chauffeur envoyées au voyageur')
    location_envoyee_partenaire = models.BooleanField(default=False)
    mission_envoyee_chauffeur = models.BooleanField(default=False, db_default=False, help_text='Détail de la mission envoyé au chauffeur')
    caution_notifiee = models.BooleanField(default=False, db_default=False, help_text='Restitution de la caution annoncée au voyageur')
    # End of the mission (F-12, decision 16): the traveller gives the code to the driver or the owner at the return →
    # « Terminée », invoice and payouts. Without it, closed automatically after the planned end; payouts wait
    code_fin = models.CharField(max_length=6, blank=True, default='', db_default='')
    termine_le = models.DateTimeField(null=True, blank=True)
    cloture = models.CharField(max_length=10, blank=True, default='', db_default='', choices=[
        ('code', 'Code de fin de mission'), ('auto', 'Clôture automatique sans code'), ('agent', "Code saisi par l'agent")])
    fin_a_confirmer = models.BooleanField(default=False, db_default=False, help_text='Versements bloqués : à confirmer')
    fin_confirmee_le = models.DateTimeField(null=True, blank=True)
    fin_confirmee_par_id = models.UUIDField(null=True, blank=True)
    fin_litige = models.TextField(blank=True, default='', db_default='', help_text='Signalée en litige par un agent')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-debut']
        verbose_name = 'Location de voiture'
        verbose_name_plural = 'Locations de voitures'

    def __str__(self):
        return f"{self.reference} · {self.libelle}, {self.lieu_prise.ville}"

    @cached_property
    def voyageur(self):
        from apps.users.api import compte
        return compte(self.voyageur_id)

    @property
    def reference(self):
        return f"LOC-{str(self.id)[:6].upper()}"

    @property
    def libelle(self) -> str:
        return self.categorie.nom if self.categorie_id else 'Chauffeur pour votre véhicule'

    @property
    def avec_chauffeur(self) -> bool:
        return self.formule in ('avec_chauffeur', 'chauffeur_seul')

    @property
    def caution_gardee(self) -> int:
        """Deposit Kwa-Ba collects with the rental (0 if it is paid to the owner)."""
        return self.caution if self.caution_en_ligne else 0

    @property
    def montant_a_payer(self) -> int:
        """What the traveller pays online: the rental and, where applicable, the deposit."""
        return self.prix + self.caution_gardee

    @property
    def part_proprietaire(self) -> int:
        """What goes to the owner before commission: vehicle and handover fees."""
        return self.prix - self.prix_chauffeur - self.primes

    @property
    def montant_partenaire(self):
        return self.part_proprietaire - self.commission

    @property
    def montant_chauffeur(self) -> int:
        return self.prix_chauffeur + self.primes - self.part_kwaba_chauffeur


class _VersementMixin(models.Model):
    """Payment of a partner after the rental (same rules as the payouts to the transfer drivers)."""
    STATUTS = [('planifie', 'Planifié'), ('en_cours', 'En cours'), ('envoye', 'Envoyé'), ('echoue', 'Échoué'), ('annule', 'Annulé')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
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
        abstract = True
        ordering = ['date_prevue']


class VersementPartenaireModel(_VersementMixin):
    """Owner's payment: vehicle price and handover fees (plus the amount withheld from the deposit), minus the commission."""
    location = models.OneToOneField(LocationModel, on_delete=models.PROTECT, related_name='versement')
    partenaire = models.ForeignKey(PartenaireLocationModel, on_delete=models.PROTECT, related_name='versements')

    class Meta(_VersementMixin.Meta):
        verbose_name = 'Versement à un propriétaire'
        verbose_name_plural = 'Versements aux propriétaires'

    def __str__(self):
        return f"{self.montant} FCFA → {self.partenaire} ({self.get_statut_display()})"


class VersementChauffeurLocationModel(_VersementMixin):
    """Partner driver's payment: 6,000 FCFA per day (6,500 for Excellence or "My driver") and allowances."""
    location = models.OneToOneField(LocationModel, on_delete=models.PROTECT, related_name='versement_chauffeur')
    chauffeur_id = models.BigIntegerField(db_index=True)

    class Meta(_VersementMixin.Meta):
        verbose_name = "Versement à un chauffeur (location)"
        verbose_name_plural = 'Versements aux chauffeurs (locations)'

    def __str__(self):
        return f"{self.montant} FCFA → chauffeur {self.chauffeur_id} ({self.get_statut_display()})"


class IndisponibiliteVehiculeModel(models.Model):
    """Availability calendar of a vehicle (T-H5): days the owner keeps it (own use, repair…). A rental is refused on
    these days, as on the days of another rental of the same vehicle."""
    categorie = models.ForeignKey(CategorieVehiculeModel, on_delete=models.CASCADE, related_name='indisponibilites')
    debut = models.DateField()
    fin = models.DateField(help_text='Dernier jour indisponible (inclus)')
    motif = models.CharField(max_length=120, blank=True, default='')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['debut']
        verbose_name = 'Indisponibilité de véhicule'
        constraints = [models.CheckConstraint(condition=models.Q(fin__gte=models.F('debut')),
                                              name='indisponibilite_fin_apres_debut')]

    def __str__(self):
        return f"{self.categorie_id} indisponible du {self.debut} au {self.fin}"


class EtatDesLieuxModel(models.Model):
    """Check-in / check-out report of a rental (record C1, T-H5): mileage, fuel in eighths, time-stamped photos. The
    reference when the owner reports damage on the deposit."""
    MOMENTS = [('depart', 'Départ'), ('retour', 'Retour')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    location = models.ForeignKey(LocationModel, on_delete=models.PROTECT, related_name='etats_des_lieux')
    moment = models.CharField(max_length=10, choices=MOMENTS)
    kilometrage = models.PositiveIntegerField()
    carburant_huitiemes = models.PositiveSmallIntegerField(validators=[MaxValueValidator(8)],
                                                           help_text='Niveau de carburant, de 0 (vide) à 8 (plein)')
    commentaire = models.TextField(blank=True, default='')
    par_id = models.UUIDField(null=True, blank=True)
    le = models.DateTimeField(auto_now_add=True)
    rendu_le = models.DateTimeField(null=True, blank=True, help_text='Heure réelle du retour (retard)')

    class Meta:
        ordering = ['le']
        verbose_name = 'État des lieux'
        verbose_name_plural = 'États des lieux'
        constraints = [models.UniqueConstraint(fields=['location', 'moment'], name='un_etat_des_lieux_par_moment')]

    def __str__(self):
        return f"{self.location_id} · {self.get_moment_display()}"


class PhotoEtatDesLieuxModel(models.Model):
    # Self-drive (decision 14): the 5 required angles, plus a close-up of each defect
    ANGLES = [('avant', 'Avant'), ('arriere', 'Arrière'), ('gauche', 'Côté gauche'), ('droite', 'Côté droit'),
              ('tableau_de_bord', 'Tableau de bord (compteur et carburant)'), ('defaut', 'Gros plan d\'un défaut')]

    etat = models.ForeignKey(EtatDesLieuxModel, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='locations/etats/')
    angle = models.CharField(max_length=20, choices=ANGLES, blank=True, default='', db_default='')
    prise_le = models.DateTimeField(auto_now_add=True, help_text='Horodatage')

    class Meta:
        ordering = ['prise_le', 'id']
        verbose_name = "Photo d'état des lieux"
