"""Use cases of the Evasion module (ADR-049, ADR-050)."""
import uuid
from collections.abc import Callable, Iterable

from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.ports import Clock, ListingLookup, OfferRepository
from apps.evasion.domain import rules
from apps.evasion.domain.collections import seaside
from apps.evasion.domain.entities import Offer
from apps.evasion.domain.exceptions import RemovedByTeam
from apps.evasion.domain.places import Opening

# The only collection of the offers until they move to one offer per collection
SEASIDE = 'seaside'


class EvasionService:
    def __init__(self, *, offers: OfferRepository, catalog: CatalogService, listings: ListingLookup, clock: Clock,
                 is_module_active: Callable[[], bool]):
        self.offers = offers
        self.catalog = catalog
        self.listings = listings
        self.clock = clock
        self.is_module_active = is_module_active

    # Zones

    def switched_open_zones(self) -> list[str]:
        """Zones switched open for Bord de mer, by position, whether the module is shown or not."""
        return self.catalog.open_zone_codes(SEASIDE)

    def open_zones(self) -> list[str]:
        """Zones open to travellers: none while the module is hidden."""
        return self.switched_open_zones() if self.is_module_active() else []

    def switch_zone(self, code: str, is_open: bool, by_id: uuid.UUID) -> Opening | None:
        """Opens or closes a zone for Bord de mer (back-office screen of ADR-050)."""
        return self.catalog.switch_opening(SEASIDE, code, is_open, by_id)

    # Offers

    def offers_for_travellers(self, listing_ids: Iterable[uuid.UUID]) -> list[Offer]:
        return self.offers.in_collection(listing_ids, self.open_zones())

    def offer_of(self, listing_id: uuid.UUID) -> Offer | None:
        return self.offers.for_listing(listing_id)

    def can_see(self, offer: Offer, listing: dict, user_id) -> bool:
        """Its host always sees the offer; travellers only when it is visible."""
        if user_id is not None and user_id == listing['host_id']:
            return True
        return rules.is_visible_to_traveller(offer, zone_open=offer.coastal_zone in self.open_zones(),
                                             listing_published=self.listings.is_published(listing['id']))

    def save_offer(self, listing: dict, data: dict) -> Offer:
        """Creates or replaces the offer of the listing (the whole block is sent at once). A removal by the team stays:
        the host may correct the offer, it stays out until the team puts it back."""
        seaside.check_listing(listing['type'], listing['petit_dejeuner'], data['board_type'])
        current = self.offers.for_listing(listing['id'])
        offer = Offer(listing_id=listing['id'], **data)
        if current is not None:
            offer.removed_at, offer.removed_by_id = current.removed_at, current.removed_by_id
            offer.removal_reason = current.removal_reason
        return self.offers.save(offer)

    def delete_by_host(self, listing_id: uuid.UUID) -> None:
        """The host takes the listing out of the collection. Not an offer taken out by the team: deleting it then saving
        a new one would put it back without the team."""
        offer = self.offers.for_listing(listing_id)
        if offer is not None and offer.is_removed:
            raise RemovedByTeam()
        self.offers.delete_for_listing(listing_id)

    def remove_offer(self, listing_id: uuid.UUID, reason: str, by_id: uuid.UUID) -> Offer | None:
        offer = self.offers.for_listing(listing_id)
        if offer is None:
            return None
        offer.remove(reason, by_id, self.clock.now())
        return self.offers.save(offer)

    def restore_offer(self, listing_id: uuid.UUID) -> Offer | None:
        offer = self.offers.for_listing(listing_id)
        if offer is None:
            return None
        offer.restore()
        return self.offers.save(offer)
