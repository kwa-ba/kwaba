"""Rules of the Evasion module that need neither Django nor another module."""
from collections.abc import Iterable

from apps.evasion.domain.entities import Offer


def in_order(ordered_codes: Iterable[str], selected: Iterable[str]) -> list[str]:
    """The selected codes, in the order of the reference list (zones from west to east)."""
    chosen = set(selected)
    return [code for code in ordered_codes if code in chosen]


def is_visible_to_traveller(offer: Offer, *, zone_open: bool, listing_published: bool) -> bool:
    """Travellers see the offer of a published listing in an open zone, unless the team took it out of the
    collection."""
    return not offer.is_removed and zone_open and listing_published
