"""The collections a host is invited to join while creating a listing and right after (ADR-063). Read only: the offer
itself is still entered on the listing's Evasion page (EvasionService)."""
import uuid
from dataclasses import dataclass

from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.ports import FormRepository, ListingLookup, OfferRepository
from apps.evasion.domain import rules
from apps.evasion.domain.catalog import Collection


@dataclass
class Invitation:
    """The zone deduced from the place, and the collections a listing there could join. No zone, no collection: a
    collection the host might not be able to join is never announced."""
    zone: str | None
    collections: list[Collection]


class InvitationService:
    def __init__(self, *, catalog: CatalogService, forms: FormRepository, offers: OfferRepository,
                 listings: ListingLookup):
        self.catalog = catalog
        self.forms = forms
        self.offers = offers
        self.listings = listings

    def for_place(self, listing_type: str, city: str, place: str) -> Invitation:
        """For a listing not created yet: its type and where it is."""
        zone = self.catalog.zone_of(city, place)
        if zone is None:
            return Invitation(zone=None, collections=[])
        open_pairs = self.catalog.openings.open_pairs()
        joinable = [c for c in self.catalog.active_collections()
                    if rules.is_proposable(c, listing_type, zone, open_pairs) and self.forms.current(c.code)]
        return Invitation(zone=zone, collections=joinable)

    def for_host(self, host_id: uuid.UUID) -> dict[uuid.UUID, list[Collection]]:
        """For each listing of the host, the collections it could join and has not joined yet; none once it has its
        maximum of collections. Listings without any are left out."""
        listings = self.listings.listings_of_host(host_id)
        joined: dict[uuid.UUID, set[str]] = {}
        for offer in self.offers.of_listings(listing['id'] for listing in listings):
            joined.setdefault(offer.listing_id, set()).add(offer.collection)
        invited = {}
        for listing in listings:
            already = joined.get(listing['id'], set())
            if len(already) >= rules.MAX_COLLECTIONS_PER_LISTING:
                continue
            place = self.for_place(listing['type'], listing.get('city', ''), listing.get('location', ''))
            remaining = [c for c in place.collections if c.code not in already]
            if remaining:
                invited[listing['id']] = remaining
        return invited
