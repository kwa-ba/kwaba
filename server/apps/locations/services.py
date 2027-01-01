"""Life cycle of a car rental (or of a driver for the customer's vehicle).

    request (vehicle, option, places, dates, details) at least `delai_min_jours` before the pick-up
        → "en_attente_paiement" (same payment period as stays)
        → payment received → "confirmee": administrators are notified to assign
        → owner and/or driver assigned (admin) → "partenaire_assigne": the traveller receives their
          contact details, they receive the details, and their payouts are scheduled
        → the worker pays the owner and the driver, then sets the rental to "terminee"
    cancellation by the traveller (terms of sale, appendix 1): full refund until `annulation_gratuite_heures` (48 h)
    before the pick-up, 50 % until 24 h before, nothing afterwards; 48 h cooling-off period at least 7 days before
    (terms of sale, art. 10.3)
    cancellation by Kwa-Ba (no owner or driver available…): full refund

Prices (terms of sale, art. 6.5): vehicle price set by the owner (no service fees for the customer); driver
7,000 FCFA per day, of which 6,000 for them (6,500 with the Excellence status or if asked for again: "My driver");
travel allowances (1,500 FCFA per day outside Lomé, 2,000 outside the country) fully paid to the driver. Owner's
commission: 15 %, 10 % during the Founders Programme, 12 % after 20 rentals without incident.

Deposit (car only): paid online with the rental and kept by Kwa-Ba, the traveller pays nothing to the
owner; halved after 3 rentals without incident. After the return, the owner has `restitution_caution_heures`
to report damage to Kwa-Ba, which records a withheld amount (back-office); the deposit minus the withheld
amount is then refunded to the traveller, the withheld amount paid to the owner. A cancelled rental always
gives the deposit back.
"""
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.legal import api as legal
from apps.paiements import api as paiements
from apps.reservations import api as reservations
from apps.transferts import api as transferts
from config.site import module_actif

from . import cautions, owner_payout_account
from .models import (
    CategorieVehiculeModel, LieuRemiseModel, LocationModel, ParametresLocationModel, PartenaireLocationModel,
    VersementChauffeurLocationModel, VersementPartenaireModel,
)
from shared.language.api import t

logger = logging.getLogger('apps.locations')

DELAI_VERSEMENT = timedelta(hours=24)
FINISHED_RENTAL = Q(location__statut__in=('terminee', 'annulee'), location__fin_a_confirmer=False)

# Driver (mobility offer, terms of sale art. 6.5, driver contract art. 3) and owner's commission: read from the
# steered parameters of the finance module (GL-20, « no business value in the code »); these values only if a parameter
# cannot be read
CHAUFFEUR_JOUR = 7000
PART_KWABA_JOUR = 1000
PART_KWABA_JOUR_REDUITE = 500  # Excellence driver or "My driver": the driver gets 6,500
PRIME_HORS_LOME = 1500
PRIME_HORS_PAYS = 2000
HEURE_SUPPLEMENTAIRE = 1000
# Owner's commission (the rate of the referential only: T-H10, no mobility value entered twice)
COMMISSION_VEHICULE = Decimal('15')
COMMISSION_FONDATEUR = Decimal('10')
COMMISSION_FIDELE = Decimal('12')
LOCATIONS_FIDELE = 20
# Deposit halved for a customer who has made 3 rentals without incident
LOCATIONS_CLIENT_FIDELE = 3
# Cancellation (terms of sale, appendix 1) and cooling-off period (art. 10.3)
DEMI_REMBOURSEMENT = timedelta(hours=24)
REFLEXION, REFLEXION_AVANT = timedelta(hours=48), timedelta(days=7)


def _parametre(cle: str, defaut):
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return type(defaut)(finance.parametre(cle))
    except ValueError:
        return defaut


def commission_vehicule() -> Decimal:
    """Owner's commission in %, before the Founders and Loyal rates (Finance → Paramètres, `commission_vehicule`)."""
    return _parametre('commission_vehicule', COMMISSION_VEHICULE)


def commission_fondateur() -> Decimal:
    return _parametre('commission_vehicule_fondateur', COMMISSION_FONDATEUR)


def commission_fidele() -> Decimal:
    return _parametre('commission_vehicule_fidele', COMMISSION_FIDELE)


def chauffeur_jour() -> int:
    """Price of the driver per day, paid by the customer."""
    return _parametre('chauffeur_prix_jour', CHAUFFEUR_JOUR)


def part_kwaba_jour(reduite: bool = False) -> int:
    """Kwa-Ba's share of the driver's day: the price less the driver's part (Excellence or « My driver »: larger
    part)."""
    if reduite:
        return chauffeur_jour() - _parametre('chauffeur_part_excellence', CHAUFFEUR_JOUR - PART_KWABA_JOUR_REDUITE)
    return chauffeur_jour() - _parametre('chauffeur_part_jour', CHAUFFEUR_JOUR - PART_KWABA_JOUR)


def prime_hors_lome() -> int:
    return _parametre('chauffeur_prime_pays', PRIME_HORS_LOME)


def prime_hors_pays() -> int:
    return _parametre('chauffeur_prime_hors_pays', PRIME_HORS_PAYS)


def heure_supplementaire() -> int:
    return _parametre('chauffeur_heure_sup', HEURE_SUPPLEMENTAIRE)


# Self-drive (R11, F-10): Finance → Paramètres
def locations_client_fidele() -> int:
    return _parametre('caution_fidele_nb_locations', LOCATIONS_CLIENT_FIDELE)


def reduction_client_fidele() -> int:
    return _parametre('caution_fidele_reduction', 50)


def conducteur_age_min() -> int:
    return _parametre('conducteur_age_min', 23)


def conducteur_anciennete_permis() -> int:
    return _parametre('conducteur_anciennete_permis', 2)


def contestation_heures() -> int:
    return _parametre('contestation_retenue_heures', 168)


def photos_etat_des_lieux_min() -> int:
    return _parametre('etat_des_lieux_photos_min', 5)


class LocationErreur(Exception):
    """Error whose message can be shown as is to the traveller."""


def _arrondi(montant) -> int:
    return int(Decimal(montant).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def categories_proposees():
    """Active vehicles of an active owner, with a price, whose insurance and roadworthiness test have not expired.
    A vehicle without owner (the former Kwa-Ba catalogue) is never offered (T-H13), nor a vehicle or an owner not
    published by the mobility workflow (record checked, contract B4 signed: T-H7)."""
    from apps.mobilite import api as mobilite  # local import: mobilite reads the vehicles of this module

    aujourd_hui = timezone.localdate()
    return (CategorieVehiculeModel.objects.filter(actif=True, prix_jour__isnull=False, proprietaire__actif=True)
            .filter(Q(sans_chauffeur=True, franchise__isnull=False, assurance_autre_conducteur=True)
                    | Q(avec_chauffeur=True))
            .exclude(assurance_fin__lt=aujourd_hui)
            # Decision 15: an expired roadworthiness test with an appointment is tolerated 7 days (setting)
            .exclude(Q(visite_technique_fin__lt=aujourd_hui)
                     & (Q(visite_technique_rdv__isnull=True)
                        | Q(visite_technique_fin__lt=aujourd_hui - timedelta(days=mobilite.visite_technique_tolerance_jours()))))
            .exclude(pk__in=mobilite.hors_ligne('vehicule'))
            .exclude(proprietaire_id__in=mobilite.hors_ligne('proprietaire'))
            .prefetch_related('photos'))


def active() -> bool:
    """Rental is offered only if the administration has fully set it up."""
    return (ParametresLocationModel.courants() is not None and categories_proposees().exists()
            and LieuRemiseModel.objects.filter(actif=True).exists())


def heure_locale(lieu: LieuRemiseModel, naive: datetime) -> datetime:
    """Time typed by the traveller (local time of the handover place) → timezone-aware datetime."""
    return naive.replace(tzinfo=ZoneInfo(lieu.fuseau))


def _mobilite():
    from apps.mobilite import api as mobilite  # local import: mobilite reads the vehicles of this module

    return mobilite


def nombre_de_jours(debut: datetime, fin: datetime) -> int:
    """Per started 24 h period (pick-up at 10 am, return the next day at 12 pm: 2 days)."""
    return max(1, math.ceil((fin - debut) / timedelta(hours=24)))


# --- Taux -------------------------------------------------------------------------------------------

def taux_commission(partenaire: PartenaireLocationModel | None, jour=None) -> Decimal:
    """Owner's commission in %: 15, 10 during the Founders Programme, 12 with the Loyal status (all three read from
    the referential of the finance module)."""
    taux = commission_vehicule()
    if partenaire is None:
        return taux
    jour = jour or timezone.localdate()
    if partenaire.fondateur_debut and partenaire.fondateur_fin and partenaire.fondateur_debut <= jour <= partenaire.fondateur_fin:
        taux = min(taux, commission_fondateur())
    if partenaire.locations.filter(statut='terminee', caution_retenue=0).count() >= LOCATIONS_FIDELE:
        taux = min(taux, commission_fidele())
    return taux


def client_sans_incident(voyageur) -> bool:
    """At least 3 finished rentals without any amount withheld from the deposit: deposit halved."""
    if not voyageur or not getattr(voyageur, 'is_authenticated', False):
        return False
    return (LocationModel.objects.filter(voyageur_id=voyageur.pk, statut='terminee', caution_retenue=0).count()
            >= locations_client_fidele())


def mes_chauffeurs(voyageur) -> list[dict]:
    """Active drivers who have already driven this traveller (finished rental or transfer): "My driver"."""
    ids = set(LocationModel.objects.filter(voyageur_id=voyageur.pk, statut='terminee', chauffeur_partenaire_id__isnull=False)
              .values_list('chauffeur_partenaire_id', flat=True))
    ids |= transferts.chauffeurs_des_transferts_termines(voyageur.pk)
    fiches = transferts.fiches_chauffeurs(ids)
    return sorted((c for c in fiches.values() if c['actif']), key=lambda c: (c['prenom'], c['id']))


# --- Prix -------------------------------------------------------------------------------------------

@dataclass
class Devis:
    jours: int
    prix_jour: int
    frais_lieux: int
    prix_chauffeur: int
    primes: int
    prix: int
    commission: int
    part_kwaba_chauffeur: int
    caution: int
    # Deposit halved for a loyal customer (3 rentals without incident, terms of sale art. 14.3; T-H16)
    caution_reduite: bool = False


def chiffrer(params: ParametresLocationModel, categorie: CategorieVehiculeModel | None, formule: str,
             lieu_prise: LieuRemiseModel, lieu_retour: LieuRemiseModel, debut: datetime, fin: datetime,
             voyageur=None, jours_hors_lome: int = 0, jours_hors_pays: int = 0) -> Devis:
    jours = nombre_de_jours(debut, fin)
    if formule not in dict(LocationModel.FORMULES):
        raise LocationErreur(t('locations.option_unknown'))
    if formule == 'sans_chauffeur' and not module_actif('location_sans_chauffeur'):
        # Hors de l'offre de lancement (interrupteur MODULE_LOCATION_SANS_CHAUFFEUR)
        raise LocationErreur(t('locations.self_drive_not_offered'))
    avec_chauffeur = formule in ('avec_chauffeur', 'chauffeur_seul')
    caution_reduite = False
    if formule == 'chauffeur_seul':
        prix_jour, frais, caution, commission = 0, 0, 0, 0
    else:
        if categorie is None or not categorie.propose(formule):
            raise LocationErreur(t('locations.option_not_for_vehicle'))
        prix_jour = categorie.prix_jour
        frais = lieu_prise.frais + lieu_retour.frais
        taux = taux_commission(categorie.proprietaire)
        commission = _arrondi(Decimal(prix_jour * jours) * taux / 100)
        caution = categorie.caution if formule == 'sans_chauffeur' else 0
        if caution and client_sans_incident(voyageur):
            caution, caution_reduite = _arrondi(Decimal(caution) * (100 - reduction_client_fidele()) / 100), True
    if not avec_chauffeur:
        jours_hors_lome = jours_hors_pays = 0
    if jours_hors_lome < 0 or jours_hors_pays < 0 or jours_hors_lome + jours_hors_pays > jours:
        raise LocationErreur(t('locations.days_outside_lome', days=jours))
    prix_chauffeur = chauffeur_jour() * jours if avec_chauffeur else 0
    primes = prime_hors_lome() * jours_hors_lome + prime_hors_pays() * jours_hors_pays
    return Devis(
        jours=jours, prix_jour=prix_jour, frais_lieux=frais, prix_chauffeur=prix_chauffeur, primes=primes,
        prix=prix_jour * jours + frais + prix_chauffeur + primes, commission=commission,
        part_kwaba_chauffeur=part_kwaba_jour() * jours if avec_chauffeur else 0, caution=caution,
        caution_reduite=caution_reduite,
    )


def _annees(depuis, jour) -> int:
    return jour.year - depuis.year - ((jour.month, jour.day) < (depuis.month, depuis.day))


def verifier_conducteur(nom: str, naissance, permis_obtenu_le, debut: datetime) -> None:
    """Self-drive (CGV art. 14, F-10): the driver declares their birth date and the date of their licence; blocked
    under the minimum age or seniority of the licence on the day of the pick-up (settings: 23 years, 2 years)."""
    if not (nom or '').strip() or naissance is None or permis_obtenu_le is None:
        raise LocationErreur(t('locations.driver_and_licence_required'))
    jour = timezone.localtime(debut).date()
    if _annees(naissance, jour) < conducteur_age_min():
        raise LocationErreur(t('locations.driver_too_young', age=conducteur_age_min()))
    if permis_obtenu_le > jour or _annees(permis_obtenu_le, jour) < conducteur_anciennete_permis():
        raise LocationErreur(t('locations.licence_too_recent', years=conducteur_anciennete_permis()))


def verifier_dates(params: ParametresLocationModel, debut: datetime, fin: datetime) -> None:
    if fin <= debut:
        raise LocationErreur(t('locations.return_after_pickup'))
    if debut - timezone.now() < timedelta(days=params.delai_min_jours):
        raise LocationErreur(
            t('locations.book_days_before', days=params.delai_min_jours)
        )
    if nombre_de_jours(debut, fin) > params.duree_max_jours:
        raise LocationErreur(t('locations.max_days', days=params.duree_max_jours))


def creer(*, voyageur, categorie: CategorieVehiculeModel | None, formule: str, lieu_prise: LieuRemiseModel,
          lieu_retour: LieuRemiseModel, debut: datetime, fin: datetime, passagers: int, jours_hors_lome: int = 0,
          jours_hors_pays: int = 0, chauffeur_demande_id=None, **champs) -> LocationModel:
    params = ParametresLocationModel.courants()
    if not params or not active():
        raise LocationErreur(t('locations.not_available_yet'))
    if formule == 'chauffeur_seul':
        categorie = None
    else:
        if categorie is None or not categories_proposees().filter(pk=categorie.pk).exists():
            raise LocationErreur(t('locations.vehicle_no_longer_offered'))
        if passagers > categorie.places:
            raise LocationErreur(t('locations.max_seats', count=categorie.places))
    if not (lieu_prise.actif and lieu_retour.actif):
        raise LocationErreur(t('locations.place_no_longer_offered'))
    for lieu, cle in ((lieu_prise, 'adresse_prise'), (lieu_retour, 'adresse_retour')):
        if lieu.adresse_requise and len(champs.get(cle, '').strip()) < 5:
            raise LocationErreur(t('locations.address_for_place', place=lieu.nom))
    if formule == 'sans_chauffeur':
        verifier_conducteur(champs.get('conducteur', ''), champs.get('conducteur_naissance'),
                            champs.get('permis_obtenu_le'), debut)
    if chauffeur_demande_id and (formule == 'sans_chauffeur'
                                 or chauffeur_demande_id not in {c['id'] for c in mes_chauffeurs(voyageur)}):
        raise LocationErreur(t('locations.only_known_driver'))
    verifier_dates(params, debut, fin)

    if not paiements.reservation_possible():
        raise LocationErreur(paiements.INDISPONIBLE)
    devis = chiffrer(params, categorie, formule, lieu_prise, lieu_retour, debut, fin, voyageur=voyageur,
                     jours_hors_lome=jours_hors_lome, jours_hors_pays=jours_hors_pays)
    en_ligne = paiements.paiement_actif()
    with transaction.atomic():
        if categorie is not None:
            # One real vehicle (T-H3): its calendar is read under a lock, two travellers cannot book the same days
            CategorieVehiculeModel.objects.select_for_update().filter(pk=categorie.pk).first()
            if not disponible(categorie, debut, fin):
                raise LocationErreur(t('locations.vehicle_unavailable'))
        return LocationModel.objects.create(
            voyageur_id=voyageur.pk, categorie=categorie, formule=formule, lieu_prise=lieu_prise, lieu_retour=lieu_retour,
            debut=debut, fin=fin, passagers=passagers, jours=devis.jours, prix_jour=devis.prix_jour,
            frais_lieux=devis.frais_lieux, prix_chauffeur=devis.prix_chauffeur, primes=devis.primes, prix=devis.prix,
            commission=devis.commission, part_kwaba_chauffeur=devis.part_kwaba_chauffeur, caution=devis.caution,
            caution_reduite=devis.caution_reduite, caution_en_ligne=online_deposit(params) and devis.caution > 0,
            franchise=categorie.franchise if formule == 'sans_chauffeur' else None,
            jours_hors_lome=jours_hors_lome if devis.prix_chauffeur else 0,
            jours_hors_pays=jours_hors_pays if devis.prix_chauffeur else 0, chauffeur_demande_id=chauffeur_demande_id,
            statut='en_attente_paiement' if en_ligne else 'confirmee', code_fin=_mobilite().code_fin(),
            expire_le=timezone.now() + paiements.delai_paiement() if en_ligne else None,
            # Terms of sale the traveller accepts now (CGV art. 23.1)
            terms_of_sale_version_id=legal.version_in_force_id(legal.TERMS_OF_SALE),
            **champs,
        )


def online_deposit(params: ParametresLocationModel) -> bool:
    """The deposit is paid online and held by Kwa-Ba: never once the terms of sale in force have it handed to the owner
    (ADR-096), whatever the setting."""
    return params.caution_en_ligne and not paiements.direct_deposit_open()


# Rentals that hold their vehicle: waiting for a payment not expired yet, paid, assigned
def disponible(categorie: CategorieVehiculeModel, debut: datetime, fin: datetime, *, sauf=None) -> bool:
    """The vehicle is free from `debut` to `fin` (T-H5): no day kept by the owner, no other rental holding it."""
    from .models import IndisponibiliteVehiculeModel

    if IndisponibiliteVehiculeModel.objects.filter(categorie=categorie, debut__lte=timezone.localtime(fin).date(),
                                                   fin__gte=timezone.localtime(debut).date()).exists():
        return False
    autres = (LocationModel.objects.filter(categorie=categorie, debut__lt=fin, fin__gt=debut)
              .filter(Q(statut__in=('confirmee', 'partenaire_assigne'))
                      | Q(statut='en_attente_paiement', expire_le__gt=timezone.now())))
    if sauf is not None:
        autres = autres.exclude(pk=sauf)
    return not autres.exists()


def demarrer_paiement(location: LocationModel, moyen: str, *, to_app: bool = False) -> str:
    """`to_app`: started from the mobile app, which the provider sends back to (ADR-041)."""
    if location.statut != 'en_attente_paiement':
        raise paiements.PaiementErreur(t('locations.not_awaiting_payment'))
    if location.expire_le and location.expire_le <= timezone.now():
        raise paiements.PaiementErreur(t('locations.payment_time_over'))
    if location.moyen != moyen:
        location.moyen = moyen
        location.save(update_fields=['moyen'])
    return paiements.creer_paiement(
        type_objet='location', objet_id=location.id, montant=location.montant_a_payer, moyen=moyen, voyageur=location.voyageur,
        pay_before=location.expire_le,
        description=f"Kwa-Ba {location.reference}, {location.libelle}, {location.lieu_prise.ville}",
        url_retour=paiements.return_address(f"/location/{location.id}", to_app=to_app),
    )


def appliquer_pack_sejour(location: LocationModel) -> int:
    """Stay Pack + Driver (terms of sale, art. 6.4): an upcoming Kwa-Ba stay booked with an option with a driver gets
    service fees lowered to 3 %; the difference is refunded to the traveller. Returns the refunded amount."""
    if not location.reservation_id or not location.avec_chauffeur:
        return 0
    ecart, reference = reservations.reduire_frais_pack_sejour(location.reservation_id, location.voyageur_id)
    if not ecart:
        return 0
    paiements.rembourser_en_partie('reservation', location.reservation_id, ecart,
                                   "Pack Séjour + Chauffeur : frais de service ramenés à 3 %")
    logger.info("Pack Séjour : %s FCFA rendus sur %s (location %s)", ecart, reference, location.reference)
    return ecart


def paiement_recu(paiement):
    """Called by apps.paiements, in its transaction, when a rental payment succeeds."""
    location = LocationModel.objects.select_for_update().get(pk=paiement.location_id)
    if paiements.autre_paiement_reussi('location', location.pk, paiement):
        paiements.rembourser(paiement, paiement.montant, "Paiement reçu en double")
        return
    if location.statut == 'annulee' and location.annulee_par != 'expiration':
        paiements.rembourser(paiement, paiement.montant, "Location annulée avant la confirmation du paiement")
        return
    location.statut, location.expire_le = 'confirmee', None
    location.annulee_par, location.annulee_le = '', None
    location.save(update_fields=['statut', 'expire_le', 'annulee_par', 'annulee_le'])
    reduction = appliquer_pack_sejour(location)
    if reduction:
        location.reduction_pack_sejour = reduction
        location.save(update_fields=['reduction_pack_sejour'])
    # The deposit paid with it is the traveller's money: in the register of the deposits (GL-13)
    cautions.enregistrer(location)
    logger.info("Location %s payée : à attribuer", location.reference)


# --- Attribution ------------------------------------------------------------------------------------

def partenaires_disponibles(location: LocationModel):
    """Owner of the vehicle; for old categories without an owner, the rental companies offering it at this
    handover place. None for a driver alone."""
    if location.categorie_id is None:
        return PartenaireLocationModel.objects.none()
    if location.categorie.proprietaire_id:
        return PartenaireLocationModel.objects.filter(pk=location.categorie.proprietaire_id, actif=True)
    return PartenaireLocationModel.objects.filter(
        actif=True, categories=location.categorie, lieux=location.lieu_prise,
    ).distinct()


def chauffeurs_disponibles(location: LocationModel) -> list[dict]:
    """Active partner drivers with a validated photo (no ride without it), the driver asked for again ("My driver")
    and the Excellence ones first."""
    return sorted([c for c in transferts.chauffeurs_actifs() if c['photo_validee']],
                  key=lambda c: (c['id'] != location.chauffeur_demande_id, not c['excellence'], c['prenom']))


def _date_versement(location: LocationModel):
    """Owner: 24 h after the start of the rental; with an online deposit, after the return and the end of the
    damage reporting period, to pay any withheld amount with the rental."""
    if location.caution_gardee:
        params = ParametresLocationModel.courants()
        return location.fin + max(DELAI_VERSEMENT, timedelta(hours=params.restitution_caution_heures if params else 24))
    return location.debut + DELAI_VERSEMENT


def _montants_versement(location: LocationModel, part: Decimal = Decimal(1)) -> dict:
    """Owner: vehicle and handover fees (and amount withheld from the deposit), minus the commission. `part`: fraction
    kept after a late cancellation."""
    brut = _arrondi(location.part_proprietaire * part) + location.caution_retenue
    commission = _arrondi(location.commission * part)
    return {'montant_brut': brut, 'commission': commission, 'montant': brut - commission}


def _montants_chauffeur(location: LocationModel, part: Decimal = Decimal(1)) -> dict:
    brut = _arrondi((location.prix_chauffeur + location.primes) * part)
    commission = _arrondi(location.part_kwaba_chauffeur * part)
    return {'montant_brut': brut, 'commission': commission, 'montant': brut - commission}


def attribuer(location: LocationModel, *, partenaire: PartenaireLocationModel | None = None, chauffeur: dict | None = None,
              vehicule: str = '', immatriculation: str = ''):
    """Assigns (or changes) the owner and/or the partner driver, records the handed-over vehicle, schedules the
    payouts. The driver gets 6,500 FCFA per day with the Excellence status or if they were asked for again.

    `chauffeur`: the driver given by transferts.api (fiche_chauffeur)."""
    with transaction.atomic():
        location = LocationModel.objects.select_for_update(of=('self',)).select_related('categorie').get(pk=location.pk)
        if location.statut not in ('confirmee', 'partenaire_assigne'):
            raise LocationErreur("Une location ne peut être attribuée que payée et non annulée.")
        if location.formule != 'chauffeur_seul' and not partenaire:
            raise LocationErreur("Choisissez le propriétaire du véhicule.")
        if location.formule == 'chauffeur_seul':
            partenaire = None
        if location.avec_chauffeur and not chauffeur:
            raise LocationErreur("Formule avec chauffeur : choisissez le chauffeur partenaire.")
        if not location.avec_chauffeur:
            chauffeur = None
        if partenaire and not partenaires_disponibles(location).filter(pk=partenaire.pk).exists():
            raise LocationErreur("Ce propriétaire ne fournit pas ce véhicule à ce lieu de remise.")

        changement = ((location.partenaire_id and location.partenaire_id != getattr(partenaire, 'pk', None))
                      or (location.chauffeur_partenaire_id and location.chauffeur_partenaire_id != (chauffeur or {}).get('id')))
        location.partenaire, location.statut = partenaire, 'partenaire_assigne'
        location.chauffeur_partenaire_id = chauffeur['id'] if chauffeur else None
        categorie = location.categorie
        location.vehicule = vehicule or (f"{categorie.exemple_modele or categorie.nom}" if categorie else '')
        location.immatriculation = immatriculation or (categorie.immatriculation if categorie else '')
        if chauffeur:
            location.chauffeur_nom, location.chauffeur_telephone = f"{chauffeur['prenom']} {chauffeur['nom']}", chauffeur['telephone']
            reduite = chauffeur['excellence'] or chauffeur['id'] == location.chauffeur_demande_id
            location.part_kwaba_chauffeur = part_kwaba_jour(reduite) * location.jours
        else:
            location.chauffeur_nom = location.chauffeur_telephone = ''
        if changement:
            # The traveller receives the new contact details, and the new partners the details
            location.partenaire_notifie = location.location_envoyee_partenaire = location.mission_envoyee_chauffeur = False
        location.save()

        if partenaire:
            VersementPartenaireModel.objects.update_or_create(location=location, defaults={
                'partenaire': partenaire, **_montants_versement(location), 'date_prevue': _date_versement(location),
                'statut': 'planifie',
            })
        else:
            VersementPartenaireModel.objects.filter(location=location, statut__in=('planifie', 'echoue')).update(statut='annule')
        if chauffeur:
            VersementChauffeurLocationModel.objects.update_or_create(location=location, defaults={
                'chauffeur_id': chauffeur['id'], **_montants_chauffeur(location), 'date_prevue': location.fin + DELAI_VERSEMENT,
                'statut': 'planifie',
            })
        else:
            VersementChauffeurLocationModel.objects.filter(location=location, statut__in=('planifie', 'echoue')).update(statut='annule')
    logger.info("Location %s attribuée (propriétaire %s, chauffeur %s)", location.reference,
                getattr(partenaire, 'pk', None), (chauffeur or {}).get('id'))
    return location


# --- Annulation ----------------------------------------------------------------------------------

def retenue_si_annulation(location: LocationModel, maintenant=None) -> int:
    """Share of the price kept if the traveller cancels now (terms of sale, appendix 1 and art. 10.3)."""
    maintenant = maintenant or timezone.now()
    delai = location.debut - maintenant
    if maintenant - location.cree_le <= REFLEXION and delai >= REFLEXION_AVANT:
        return 0
    params = ParametresLocationModel.courants()
    if delai >= timedelta(hours=params.annulation_gratuite_heures if params else 48):
        return 0
    if delai >= DEMI_REMBOURSEMENT:
        return _arrondi(Decimal(location.prix) / 2)
    return location.prix


def annulation_gratuite(location: LocationModel) -> bool:
    return retenue_si_annulation(location) == 0


def annuler(location: LocationModel, par: str) -> int:
    """Cancels the rental; returns the amount refunded to the traveller. For a late cancellation, the kept share is
    paid to the owner and the driver, pro rata."""
    with transaction.atomic():
        location = LocationModel.objects.select_for_update().get(pk=location.pk)
        if location.statut in ('annulee', 'terminee'):
            raise LocationErreur(t('locations.cannot_cancel'))
        if par == 'voyageur' and location.debut <= timezone.now():
            raise LocationErreur(t('locations.cannot_cancel_started'))

        rembourse = 0
        if paiements.paiement_reussi('location', location.pk):
            retenu = retenue_si_annulation(location) if par == 'voyageur' else 0
            rembourse = location.prix - retenu
            if par == 'voyageur':
                # The Stay Pack reduction was granted for this rental: the traveller who cancels it does not keep it
                rembourse -= min(location.reduction_pack_sejour, rembourse)
            part = Decimal(retenu) / location.prix if location.prix else Decimal(0)
            for modele, montants in ((VersementPartenaireModel, _montants_versement), (VersementChauffeurLocationModel, _montants_chauffeur)):
                for v in modele.objects.select_for_update().filter(location=location, statut__in=('planifie', 'echoue')):
                    if part:
                        for champ, valeur in montants(location, part).items():
                            setattr(v, champ, valeur)
                        v.statut = 'planifie'
                    else:
                        v.statut = 'annule'
                    v.save()
            # The deposit is always given back: the vehicle was not handed over
            caution_rendue = bool(location.caution_gardee and not location.caution_restituee_le)
            if caution_rendue:
                rembourse += location.caution_gardee
                location.caution_retenue, location.caution_restituee_le = 0, timezone.now()
            motif = "Annulation par le voyageur" if par == 'voyageur' else "Annulation par Kwa-Ba"
            paiements.rembourser_en_partie('location', location.pk, rembourse, motif)
            if caution_rendue:
                cautions.solder(location, mode='Remboursement en ligne (location annulée)')

        location.statut, location.annulee_par, location.annulee_le = 'annulee', par, timezone.now()
        location.save(update_fields=['statut', 'annulee_par', 'annulee_le', 'caution_retenue', 'caution_restituee_le'])
        return rembourse


def retenir_caution(location: LocationModel, montant: int, motif: str, cgv_article: str = '', justificatifs=(),
                    par=None) -> LocationModel:
    """Amount withheld from the deposit (damage, missing fuel… reported by the owner), before it is returned. It is
    paid to the owner with the rental; 0 cancels the withheld amount. A withholding is a motivated decision: its
    reason, the article of the terms of sale and at least one piece of evidence (GL-14)."""
    with transaction.atomic():
        location = LocationModel.objects.select_for_update().get(pk=location.pk)
        if not location.caution_gardee:
            raise LocationErreur("Cette location n'a pas de caution gardée par Kwa-Ba.")
        if location.statut not in ('partenaire_assigne', 'terminee') or location.caution_restituee_le:
            raise LocationErreur("La caution a déjà été restituée, ou la location n'est plus en cours.")
        if location.debut > timezone.now():
            raise LocationErreur("Le véhicule n'a pas encore été remis : rien à retenir sur la caution.")
        if not 0 <= montant <= location.caution:
            raise LocationErreur(f"La retenue doit être comprise entre 0 et la caution ({location.caution} FCFA).")
        if montant and not motif.strip():
            raise LocationErreur("Indiquez le motif de la retenue : il est communiqué au voyageur.")
        try:
            cautions.retenir(location, montant=montant, motif=motif, cgv_article=cgv_article,
                             justificatifs=justificatifs, par=par)
        except cautions.CautionErreur as exc:
            raise LocationErreur(str(exc)) from exc
        location.caution_retenue, location.caution_motif = montant, motif.strip() if montant else ''
        location.retenue_decidee_le = timezone.now()
        location.save(update_fields=['caution_retenue', 'caution_motif', 'retenue_decidee_le'])
        VersementPartenaireModel.objects.filter(location=location, statut__in=('planifie', 'echoue')).update(
            **_montants_versement(location),
        )
    logger.info("Retenue de %s FCFA sur la caution de %s", montant, location.reference)
    return location


# --- Withholdings computed from the return check-in report (R11, F-10) ------------------------------------------

def calculer_retenues(location: LocationModel, *, rendu_le: datetime, carburant_depart: int, carburant_retour: int,
                      prix_huitieme: int = 0, dommages: int = 0, dommages_detail: str = '') -> dict:
    """Lateness: 30 minutes allowed, then 10 % of the daily price per started hour, a whole day beyond 3 hours. Fuel:
    missing eighths × the pump price entered, plus 2,000 F. Damage: the C5 scale or a quote. All from the settings."""
    minutes = max(0, int((rendu_le - location.fin).total_seconds() // 60))
    if minutes <= _parametre('retard_tolerance_minutes', 30):
        retard = 0
    elif minutes > _parametre('retard_seuil_journee_heures', 3) * 60:
        retard = location.prix_jour
    else:
        retard = _arrondi(Decimal(location.prix_jour) * _parametre('retard_pct_heure', 10) * math.ceil(minutes / 60) / 100)
    manque = max(0, carburant_depart - carburant_retour)
    forfait = _parametre('carburant_forfait_service', 2000) if manque else 0
    carburant = manque * prix_huitieme + forfait
    total = retard + carburant + dommages
    return {'retard': {'minutes': minutes, 'montant': retard},
            'carburant': {'huitiemes': manque, 'prix_huitieme': prix_huitieme, 'forfait': forfait, 'montant': carburant},
            'dommages': {'montant': dommages, 'detail': dommages_detail.strip()},
            'total': total, 'a_retenir': min(total, location.caution_gardee)}


def proposer_retenues(location: LocationModel, detail: dict) -> None:
    """The owner's proposal (computed from the return report): the traveller sees it and may contest it."""
    location.retenue_proposee, location.retenue_detail = detail['a_retenir'], detail
    location.retenue_proposee_le = timezone.now()
    location.save(update_fields=['retenue_proposee', 'retenue_detail', 'retenue_proposee_le'])


def contestable_jusqu_au(location: LocationModel):
    if not (location.retenue_proposee and location.retenue_proposee_le):
        return None
    return location.retenue_proposee_le + timedelta(hours=contestation_heures())


def contester_retenue(location: LocationModel, motif: str) -> LocationModel:
    """The traveller contests the proposed withholding within the period of the settings (7 days); Kwa-Ba arbitrates, the deposit waits."""
    limite = contestable_jusqu_au(location)
    if limite is None:
        raise LocationErreur(t('locations.nothing_to_contest'))
    if location.retenue_contestee_le:
        raise LocationErreur(t('locations.already_contested'))
    if timezone.now() > limite:
        raise LocationErreur(t('locations.contest_too_late'))
    motif = ' '.join((motif or '').split())
    if len(motif) < 10:
        raise LocationErreur(t('locations.contest_reason'))
    location.retenue_contestee_le, location.retenue_contestation = timezone.now(), motif[:2000]
    location.save(update_fields=['retenue_contestee_le', 'retenue_contestation'])
    return location


# --- Worker ------------------------------------------------------------------------------

def expirer() -> int:
    expirees = 0
    maintenant = timezone.now()
    for location in LocationModel.objects.filter(statut='en_attente_paiement', expire_le__lte=maintenant):
        paiements.synchroniser_paiements_en_attente('location', location.pk)
        expirees += LocationModel.objects.filter(pk=location.pk, statut='en_attente_paiement').update(
            statut='annulee', annulee_par='expiration', annulee_le=maintenant,
        )
    return expirees


def restituer_cautions() -> int:
    """End of the damage reporting period: refunds the traveller the deposit minus the withheld amount."""
    params = ParametresLocationModel.courants()
    limite = timezone.now() - timedelta(hours=params.restitution_caution_heures if params else 24)
    restituees = 0
    # F-10: a proposed withholding waits for Kwa-Ba's decision; a contested one for the arbitration; a withholding
    # decided waits for the end of the contestation period
    a_restituer = (LocationModel.objects.filter(
        statut__in=('partenaire_assigne', 'terminee'), caution_en_ligne=True, caution__gt=0,
        caution_restituee_le__isnull=True, fin__lte=limite,
    ).exclude(retenue_proposee__gt=0, retenue_decidee_le__isnull=True)
        .exclude(retenue_contestee_le__isnull=False, retenue_decidee_le__isnull=True)
        .exclude(retenue_contestee_le__gt=F('retenue_decidee_le'))
        .exclude(caution_retenue__gt=0, retenue_contestee_le__isnull=True,
                 retenue_proposee_le__gt=timezone.now() - timedelta(hours=contestation_heures()))
        .values_list('pk', flat=True)[:50])
    for pk in a_restituer:
        with transaction.atomic():
            loc = LocationModel.objects.select_for_update().get(pk=pk)
            if loc.caution_restituee_le:
                continue
            paiements.rembourser_en_partie('location', loc.pk, loc.caution - loc.caution_retenue, "Restitution de la caution")
            loc.caution_restituee_le = timezone.now()
            loc.save(update_fields=['caution_restituee_le'])
            # Its document (REC receipt or RET notice) and the register, in the same transaction
            cautions.solder(loc, mode='Remboursement en ligne' if loc.caution > loc.caution_retenue
                            else 'Aucun remboursement : caution retenue en totalité')
            restituees += 1
    return restituees


def payable_owner_payouts():
    """F-12: a finished rental (code, or confirmed by an agent); a late cancellation: the kept share, pro rata. Online
    deposit: the owner is paid once the deposit is settled (any withheld amount is added)."""
    return VersementPartenaireModel.objects.filter(FINISHED_RENTAL).exclude(
        location__caution_en_ligne=True, location__caution__gt=0, location__caution_restituee_le__isnull=True)


def payable_driver_payouts():
    return VersementChauffeurLocationModel.objects.filter(FINISHED_RENTAL)


def envoyer_versements_partenaires() -> int:
    if not paiements.fedapay_actif():
        return 0
    envoyes = 0
    maintenant = timezone.now()
    dus = payable_owner_payouts().filter(statut='planifie', date_prevue__lte=maintenant).select_related('partenaire')[:50]
    for v in dus:
        p = v.partenaire
        if owner_payout_account.holds_payout(v):
            continue
        envoyes += paiements.envoyer_payout(
            v, mode=p.operateur_versement, numero=p.numero_versement, pays=p.pays_versement,
            email=p.email or settings.DEFAULT_FROM_EMAIL, titulaire=p.contact,
        )
    chauffeurs = payable_driver_payouts().filter(statut='planifie', date_prevue__lte=maintenant)[:50]
    fiches = transferts.fiches_chauffeurs(v.chauffeur_id for v in chauffeurs)
    for v in chauffeurs:
        c = fiches.get(v.chauffeur_id)
        if not c:
            logger.error("Versement chauffeur %s : chauffeur %s introuvable", v.pk, v.chauffeur_id)
            continue
        if transferts.holds_driver_payout(v, v.chauffeur_id):
            continue
        envoyes += paiements.envoyer_payout(
            v, mode=c['operateur_versement'], numero=c['numero_versement'], pays=c['pays_versement'],
            email=c['email'] or settings.DEFAULT_FROM_EMAIL, titulaire=f"{c['prenom']} {c['nom']}",
        )
    for modele in (VersementPartenaireModel, VersementChauffeurLocationModel):
        for v in modele.objects.filter(statut='en_cours').exclude(payout_id='')[:50]:
            paiements.synchroniser_payout(v)
    return envoyes


# --- End of the rental (F-12, decision 16) ---------------------------------------------------------------------

def _liberer_versements(location: LocationModel) -> None:
    maintenant = timezone.now()
    for modele in (VersementPartenaireModel, VersementChauffeurLocationModel):
        modele.objects.filter(location=location, statut='planifie', date_prevue__gt=maintenant).update(date_prevue=maintenant)


def _check_partner_code(location: LocationModel, code) -> None:
    """The owner or the driver has a limited number of tries (ADR-087)."""
    mobilite = _mobilite()
    try:
        right = mobilite.end_code_is_right(location.pk, location.reference, location.code_fin, code)
    except mobilite.EndCodeBlocked as exc:
        raise LocationErreur(str(exc)) from exc
    if not right:
        raise LocationErreur(t('locations.end_code_wrong'))


def terminer(location: LocationModel, code, *, par_agent: bool = False) -> LocationModel:
    """The mission end code, given by the traveller at the return: « Terminée », the invoice and the payouts follow
    (the owner's payout still waits for the deposit to be settled)."""
    if not par_agent and location.statut == 'partenaire_assigne' and location.debut <= timezone.now():
        _check_partner_code(location, code)
    with transaction.atomic():
        location = LocationModel.objects.select_for_update().get(pk=location.pk)
        if location.statut != 'partenaire_assigne' or location.debut > timezone.now():
            raise LocationErreur(t('locations.not_in_progress'))
        if not _mobilite().code_fin_valide(location.code_fin, code):
            raise LocationErreur(t('locations.end_code_wrong'))
        location.statut, location.termine_le = 'terminee', timezone.now()
        location.cloture = 'agent' if par_agent else 'code'
        location.save(update_fields=['statut', 'termine_le', 'cloture'])
        _liberer_versements(location)
    return location


def cloturer_sans_code() -> int:
    """A rental still running `cloture_auto_heures` (24) after its planned return is closed « Terminée » with an alert
    to the team; its payouts wait in « Versements à confirmer » (decision 16)."""
    from . import notifications

    limite = timezone.now() - timedelta(hours=_mobilite().cloture_auto_heures())
    closes = 0
    for location in LocationModel.objects.filter(statut='partenaire_assigne', fin__lte=limite):
        if LocationModel.objects.filter(pk=location.pk, statut='partenaire_assigne').update(
                statut='terminee', termine_le=timezone.now(), cloture='auto', fin_a_confirmer=True):
            closes += 1
            try:
                notifications.fin_a_confirmer(location)
            except Exception:
                logger.exception("Alerte de clôture automatique de la location %s en échec", location.reference)
    return closes


def confirmer_fin(location: LocationModel, *, par_id=None, litige: str = '') -> LocationModel:
    with transaction.atomic():
        location = LocationModel.objects.select_for_update().get(pk=location.pk)
        if not location.fin_a_confirmer:
            raise LocationErreur("Cette location n'a pas de versement à confirmer.")
        if litige.strip():
            location.fin_litige = litige.strip()[:2000]
            location.save(update_fields=['fin_litige'])
            return location
        location.fin_a_confirmer, location.fin_litige = False, ''
        location.fin_confirmee_le, location.fin_confirmee_par_id = timezone.now(), par_id
        location.save(update_fields=['fin_a_confirmer', 'fin_litige', 'fin_confirmee_le', 'fin_confirmee_par_id'])
        _liberer_versements(location)
    return location


def passe() -> dict:
    from . import notifications  # local import: notifications imports the models

    return {
        'locations_expirees': expirer(),
        'locations_cloturees_sans_code': cloturer_sans_code(),
        'cautions_restituees': restituer_cautions(),
        'versements_loueurs': envoyer_versements_partenaires(),
        'emails_locations': notifications.envoyer_notifications(),
    }
