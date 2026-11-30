"""Interface of the Evasion module (ADR-049, ADR-050): the seaside collection, hidden while MODULE_EVASION is off."""
import uuid
from collections.abc import Iterable

from config.site import module_actif
from shared.coastal_zones.api import SEASIDE_ZONES

from .models import EvasionOfferModel, EvasionZoneModel


def is_active() -> bool:
    return module_actif('evasion')


def switched_open_zones() -> list[str]:
    """Seaside zones switched open in the back-office, from west to east, whether the module is shown or not."""
    open_codes = set(EvasionZoneModel.objects.filter(is_open=True).values_list('code', flat=True))
    return [zone for zone in SEASIDE_ZONES if zone in open_codes]


def open_zones() -> list[str]:
    """Seaside zones open to travellers: switched open in the back-office, none while the module is hidden."""
    return switched_open_zones() if is_active() else []


def is_zone_open(zone: str) -> bool:
    return zone in open_zones()


def offer_data(offer: EvasionOfferModel) -> dict:
    return {
        'listing_id': str(offer.listing_id),
        'coastal_zone': offer.coastal_zone,
        'view': offer.view,
        'board_type': offer.board_type,
        'inclusions': offer.inclusions,
        'supervised_beach': offer.supervised_beach,
        'swimming_rules': offer.swimming_rules,
    }


def offers(listing_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict]:
    """Offers of these listings in the collection and in the open zones (one query)."""
    found = EvasionOfferModel.objects.in_collection().filter(
        listing_id__in=list(listing_ids), coastal_zone__in=open_zones())
    return {offer.listing_id: offer_data(offer) for offer in found}
