"""Rules of the Evasion module that need neither Django nor another module."""
from apps.evasion.domain.entities import Offer


def is_visible_to_traveller(offer: Offer, *, zone_open: bool, listing_published: bool) -> bool:
    """Travellers see the offer of a published listing in an open zone, unless the team took it out of the
    collection."""
    return not offer.is_removed and zone_open and listing_published
