"""In-memory adapters of the Evasion ports, for the use cases without a database."""
from datetime import datetime, timezone

from apps.evasion.application.ports import Clock, ListingLookup, OfferRepository, ZoneRepository
from apps.evasion.application.service import EvasionService
from apps.evasion.domain.entities import Zone

NOW = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
ZONE_ORDER = ('lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho')


class FixedClock(Clock):
    def now(self):
        return NOW


class MemoryOffers(OfferRepository):
    def __init__(self):
        self.by_listing = {}

    def for_listing(self, listing_id):
        return self.by_listing.get(listing_id)

    def in_collection(self, listing_ids, zones):
        ids, zones = set(listing_ids), set(zones)
        return [o for o in self.by_listing.values() if o.listing_id in ids and o.coastal_zone in zones
                and not o.is_removed]

    def save(self, offer):
        self.by_listing[offer.listing_id] = offer
        return offer

    def delete_for_listing(self, listing_id):
        self.by_listing.pop(listing_id, None)


class MemoryZones(ZoneRepository):
    def __init__(self, open_codes=ZONE_ORDER):
        self.zones = {code: Zone(code=code, is_open=code in open_codes) for code in ZONE_ORDER}

    def get(self, code):
        return self.zones.get(code)

    def open_codes(self):
        return [code for code, zone in self.zones.items() if zone.is_open]

    def save(self, zone):
        self.zones[zone.code] = zone


class MemoryListings(ListingLookup):
    def __init__(self, *listings, published=True):
        self.listings = {listing['id']: listing for listing in listings}
        self.published = published

    def listing(self, listing_id):
        return self.listings.get(listing_id)

    def is_published(self, listing_id):
        return self.published and listing_id in self.listings


def make_service(*listings, open_codes=ZONE_ORDER, module_active=True, published=True) -> EvasionService:
    return EvasionService(offers=MemoryOffers(), zones=MemoryZones(open_codes),
                          listings=MemoryListings(*listings, published=published), clock=FixedClock(),
                          zone_order=ZONE_ORDER, is_module_active=lambda: module_active)
