"""Interface of the Evasion module (ADR-049, ADR-050, ADR-057): the seaside collection, hidden while MODULE_EVASION is
off."""
import uuid
from collections.abc import Iterable

from apps.evasion.infrastructure.container import evasion_service
from config.site import module_actif

__all__ = ['is_active', 'is_zone_open', 'offers', 'open_zones', 'switched_open_zones']


def is_active() -> bool:
    return module_actif('evasion')


def switched_open_zones() -> list[str]:
    """Seaside zones switched open in the back-office, from west to east, whether the module is shown or not."""
    return evasion_service().switched_open_zones()


def open_zones() -> list[str]:
    """Seaside zones open to travellers: switched open in the back-office, none while the module is hidden."""
    return evasion_service().open_zones()


def is_zone_open(zone: str) -> bool:
    return zone in open_zones()


def offers(listing_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, list[dict]]:
    """Offers travellers see for these listings, by listing: collection and zone."""
    found: dict[uuid.UUID, list[dict]] = {}
    for offer in evasion_service().visible_offers(listing_ids):
        found.setdefault(offer.listing_id, []).append({'collection': offer.collection, 'zone': offer.zone})
    return found
