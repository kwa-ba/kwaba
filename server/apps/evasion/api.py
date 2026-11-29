"""Interface of the Evasion module (ADR-049): the seaside collection, hidden while MODULE_EVASION is off."""
import uuid
from collections.abc import Iterable

from django.conf import settings

from config.site import module_actif
from shared.coastal_zones.api import SEASIDE_ZONES

from .models import EvasionOfferModel


def is_active() -> bool:
    return module_actif('evasion')


def open_zones() -> list[str]:
    """Seaside zones open to travellers: those of EVASION_ZONES, all of them when it is empty, none while the module
    is hidden. An unknown code opens nothing (a typo never opens the whole coast)."""
    if not is_active():
        return []
    if not settings.EVASION_ZONES:
        return list(SEASIDE_ZONES)
    return [zone for zone in SEASIDE_ZONES if zone in settings.EVASION_ZONES]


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
    """Offers of these listings in the open zones (one query)."""
    found = EvasionOfferModel.objects.filter(listing_id__in=list(listing_ids), coastal_zone__in=open_zones())
    return {offer.listing_id: offer_data(offer) for offer in found}
