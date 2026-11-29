"""Vehicle ranges of the transfers, transfer price computation and timing rules.

The ranges are those of the mobility referential offered in transfer (T-H1: one word for a range, transfer and rental
alike); base prices per airport and per range are in TarifTransfertModel. This module applies the shared rules.
"""
from dataclasses import dataclass
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from apps.mobilite import api as mobilite
from shared.language.api import t


def categories() -> list[str]:
    """Codes of the ranges offered in transfer, in their order."""
    return mobilite.codes(transfert=True)


def vehicle(code: str) -> dict:
    """A range as shown to the traveller: its name and description in the language of the request, its capacity."""
    g = mobilite.gamme(code) or {'nom': code, 'description': '', 'places': 0, 'bagages': 0}
    return {'nom': g['nom'], 'description': g['description'], 'passagers': g['places'], 'bagages': g['bagages']}


def nom(code: str) -> str:
    return mobilite.nom(code)


def gammes_assez_grandes(code: str) -> list[str]:
    """Ranges of a vehicle able to do a transfer booked in `code` (as many seats and cases, or more): a driver
    with a larger vehicle can take a smaller booking."""
    voulu = vehicle(code)
    return [g['code'] for g in mobilite.gammes(actives=False)
            if g['places'] >= voulu['passagers'] and g['bagages'] >= voulu['bagages']]

# Share of the price kept by Kwa-Ba, the rest goes to the partner driver (grid of 18 October 2026)
COMMISSION_CHAUFFEUR = Decimal('0.15')  # default: the rate in force is set by the team (commission_chauffeur())


def commission_chauffeur() -> Decimal:
    from apps.paiements import api as paiements  # local import: paiements registers the transfers

    return paiements.commission_transfert()

# Assigning a driver takes time: booking at the latest 6 h before arrival
DELAI_MIN_RESERVATION = timedelta(hours=6)
# Free cancellation until 24 h before arrival; afterwards the driver is paid
DELAI_ANNULATION_GRATUITE = timedelta(hours=24)
# The driver is paid 24 h after the pick-up (time to report a problem)
DELAI_VERSEMENT = timedelta(hours=24)
# Free waiting time of the driver after landing
ATTENTE_INCLUSE_MINUTES = 60


@dataclass(frozen=True)
class Prix:
    prix: int
    commission: int

    @property
    def montant_chauffeur(self) -> int:
        return self.prix - self.commission


def calculer(prix_base: int) -> Prix:
    """Same price by day and by night (the night surcharge was removed on 23 October 2026)."""
    prix = int(prix_base)
    commission = int((Decimal(prix) * commission_chauffeur()).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    return Prix(prix=prix, commission=commission)


# --- Split of the price by role (T-H14) and owner's price within a band (T-H25) ------------------------------------
# Defaults, only if a steered parameter cannot be read (finance referential, GL-20)
PART_CHAUFFEUR_GRAND_LOME = 3000  # transfert_part_chauffeur (decision 6 of 26 November 2026)
PART_JOUR, PART_JOUR_EXCELLENCE, PRIME_HORS_PAYS = 6000, 6500, 2000  # chauffeur_part_jour / _excellence / prime_hors_pays
MARGE_PROPRIO = Decimal('20')  # transfert_marge_proprio, in % (decision 5 of 26 November 2026)


def _parametre(cle: str, defaut):
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return type(defaut)(finance.parametre(cle))
    except ValueError:
        return defaut


def _arrondi(montant) -> int:
    return int(Decimal(montant).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def marge_proprio() -> Decimal:
    return _parametre('transfert_marge_proprio', MARGE_PROPRIO)


def fourchette(bareme: int) -> tuple[int, int]:
    """The owner's price band around the Kwa-Ba fare (T-H25): fare × (1 ± margin), read at each call (changing the
    margin needs no deployment)."""
    marge = marge_proprio() / 100
    return _arrondi(Decimal(bareme) * (1 - marge)), _arrondi(Decimal(bareme) * (1 + marge))


@dataclass(frozen=True)
class Repartition:
    commission: int        # kept by Kwa-Ba
    part_chauffeur: int
    part_proprietaire: int


class RepartitionImpossible(ValueError):
    """The price paid does not cover the parts of the driver and the owner (in French)."""


def part_chauffeur(*, transfrontalier: bool, excellence: bool, jours: int = 1, nuitees: int = 0) -> int:
    """The partner driver's part of a transfer: fixed in Grand Lomé (3,000 F, decision 6); abroad, the day rate
    (6,000 F, 6,500 F at Excellence) and the out-of-country allowance (2,000 F) per day, plus board and lodging per
    night (decision 7)."""
    if not transfrontalier:
        return _parametre('transfert_part_chauffeur', PART_CHAUFFEUR_GRAND_LOME)
    jour = (_parametre('chauffeur_part_excellence', PART_JOUR_EXCELLENCE) if excellence
            else _parametre('chauffeur_part_jour', PART_JOUR))
    prime = _parametre('chauffeur_prime_hors_pays', PRIME_HORS_PAYS)
    nuitee = _parametre('transfert_nuitee_chauffeur', 0)
    return (jour + prime) * max(1, jours) + nuitee * max(0, nuitees)


def repartir(prix_paye: int, *, prix_vehicule: int | None = None, vehicule_lie: bool, transfrontalier: bool = False,
             excellence: bool = False, jours: int = 1, nuitees: int = 0) -> Repartition:
    """Kwa-Ba keeps its rate of the price; the partners share the rest (T-H14). With a vehicle record, the driver gets
    their part and the owner the rest of 85 % of their own price (T-H25: the fare by default) — when the owner drove,
    the two lines are theirs and make 85 %. Without a vehicle record (drivers registered before), the driver gets the
    whole 85 %. Refused when the partners' parts exceed the price paid."""
    base = calculer(prix_paye)
    if not vehicule_lie:
        return Repartition(commission=base.commission, part_chauffeur=base.montant_chauffeur, part_proprietaire=0)
    partenaires = calculer(prix_vehicule or prix_paye).montant_chauffeur
    chauffeur = part_chauffeur(transfrontalier=transfrontalier, excellence=excellence, jours=jours, nuitees=nuitees)
    proprietaire = partenaires - chauffeur
    if proprietaire < 0:
        raise RepartitionImpossible(f"Le prix ne couvre pas la part du chauffeur ({chauffeur} FCFA) : ajustez le barème "
                                    "ou le prix du véhicule.")
    if chauffeur + proprietaire > prix_paye:
        raise RepartitionImpossible("Le prix de ce véhicule dépasse le prix payé par le voyageur : choisissez-en un autre.")
    return Repartition(commission=prix_paye - chauffeur - proprietaire, part_chauffeur=chauffeur,
                       part_proprietaire=proprietaire)


def capacite_suffisante(categorie: str, passagers: int, bagages: int) -> str | None:
    """Explains why the vehicle does not fit, or None."""
    c = vehicle(categorie)
    if passagers > c['passagers']:
        return t('transferts.max_passengers', count=c['passagers'])
    if bagages > c['bagages']:
        return t('transferts.max_bags', count=c['bagages'])
    return None
