"""Interface of the Evasion module (ADR-057, ADR-062): its collections, hidden while MODULE_EVASION is off."""
import uuid
from collections.abc import Iterable

from apps.evasion.infrastructure.container import evasion_service
from config.site import module_actif

__all__ = ['is_active', 'offers']


def is_active() -> bool:
    return module_actif('evasion')


def offers(listing_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, list[dict]]:
    """Offers travellers see for these listings, by listing: collection and zone."""
    found: dict[uuid.UUID, list[dict]] = {}
    for offer in evasion_service().visible_offers(listing_ids):
        found.setdefault(offer.listing_id, []).append({'collection': offer.collection, 'zone': offer.zone})
    return found
