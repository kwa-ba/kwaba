"""Rules of the Evasion module that need neither Django nor another module (ADR-058, ADR-059)."""
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.entities import VERIFIED, Offer

# Collections an offer may join at most per listing, so that a host does not tick everything
MAX_COLLECTIONS_PER_LISTING = 2

TYPE_NOT_ACCEPTED = 'type_not_accepted'
ZONE_CLOSED = 'zone_closed'
# The listing's city is now in another zone (ADR-060)
ZONE_CHANGED = 'zone_changed'


def is_proposable(collection: Collection, listing_type: str, zone: str | None, open_pairs: set[tuple[str, str]]) -> bool:
    """Proposed to the host: active collection, type of listing accepted, zone open for the collection. Wide on
    purpose: the zone is the real filter, set by the team."""
    return (collection.is_active and collection.accepts(listing_type) and zone is not None
            and (collection.code, zone) in open_pairs)


def review_reason(collection: Collection, listing_type: str, zone: str, open_pairs: set[tuple[str, str]],
                  offer_zone: str = '') -> str:
    """Why an existing offer is no longer possible ('' when it still is): the collection no longer accepts the type,
    the listing is now in another zone, or in a zone closed for it."""
    if not collection.accepts(listing_type):
        return TYPE_NOT_ACCEPTED
    if offer_zone and zone != offer_zone:
        return ZONE_CHANGED
    if (collection.code, zone) not in open_pairs:
        return ZONE_CLOSED
    return ''


def is_visible_to_traveller(offer: Offer, *, collection_active: bool, zone_open: bool, listing_published: bool) -> bool:
    """Only verified offers, of an active collection, in a zone open for it, of a published listing, neither to
    review nor taken out by the team."""
    return (offer.status == VERIFIED and not offer.needs_review and not offer.is_removed and collection_active
            and zone_open and listing_published)
