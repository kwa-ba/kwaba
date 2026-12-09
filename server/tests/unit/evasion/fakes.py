"""In-memory adapters of the Evasion ports, for the use cases without a database."""
import copy
from datetime import datetime, timezone

from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.ports import (
    Clock, CollectionRepository, ListingLookup, OfferRepository, OpeningRepository, ZoneRepository,
)
from apps.evasion.application.service import EvasionService
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.places import Opening, Zone

NOW = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
SEASIDE_ZONES = ('lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho')
LISTING_TYPES = ['chambre_privee', 'studio', 'appartement', 'maison_entiere', 'villa', 'chambre_hotel', 'residence',
                 'auberge']


class FixedClock(Clock):
    def now(self):
        return NOW


class MemoryOffers(OfferRepository):
    def __init__(self):
        self.by_listing = {}

    def for_listing(self, listing_id):
        return copy.deepcopy(self.by_listing.get(listing_id))

    def in_collection(self, listing_ids, zones):
        ids, zones = set(listing_ids), set(zones)
        return [o for o in self.by_listing.values() if o.listing_id in ids and o.coastal_zone in zones
                and not o.is_removed]

    def save(self, offer):
        self.by_listing[offer.listing_id] = copy.deepcopy(offer)
        return offer

    def delete_for_listing(self, listing_id):
        self.by_listing.pop(listing_id, None)


class MemoryCollections(CollectionRepository):
    def __init__(self, *collections):
        self.by_code = {c.code: c for c in collections}

    def all(self):
        return sorted((copy.deepcopy(c) for c in self.by_code.values()), key=lambda c: (c.position, c.code))

    def get(self, code):
        return copy.deepcopy(self.by_code.get(code))

    def save(self, collection):
        self.by_code[collection.code] = copy.deepcopy(collection)


class MemoryZones(ZoneRepository):
    def __init__(self, *zones):
        self.by_code = {z.code: z for z in zones}

    def all(self):
        return sorted((copy.deepcopy(z) for z in self.by_code.values()), key=lambda z: (z.position, z.code))

    def get(self, code):
        return copy.deepcopy(self.by_code.get(code))

    def save(self, zone):
        current = self.by_code.get(zone.code)
        stored = copy.deepcopy(zone)
        if current is not None:
            stored.localities, stored.notice = current.localities, current.notice
        self.by_code[zone.code] = stored

    def set_localities(self, code, labels):
        self.by_code[code].localities = list(labels)

    def set_notice(self, code, notice):
        self.by_code[code].notice = notice

    def localities(self):
        return {code: zone.localities for code, zone in self.by_code.items() if zone.localities}


class MemoryOpenings(OpeningRepository):
    def __init__(self, *openings):
        self.by_pair = {(o.collection, o.zone): o for o in openings}

    def get(self, collection, zone):
        return copy.deepcopy(self.by_pair.get((collection, zone)))

    def for_collection(self, collection):
        return [copy.deepcopy(o) for (c, _), o in self.by_pair.items() if c == collection]

    def open_pairs(self):
        return {pair for pair, opening in self.by_pair.items() if opening.is_open}

    def save(self, opening):
        self.by_pair[(opening.collection, opening.zone)] = copy.deepcopy(opening)


class MemoryListings(ListingLookup):
    def __init__(self, *listings, published=True):
        self.listings = {listing['id']: listing for listing in listings}
        self.published = published

    def listing(self, listing_id):
        return self.listings.get(listing_id)

    def is_published(self, listing_id):
        return self.published and listing_id in self.listings

    def listing_types(self):
        return LISTING_TYPES


def seaside_collection(**fields) -> Collection:
    values = {'code': 'seaside', 'name': {'fr': 'Bord de mer'}, 'tagline': {'fr': 'Les pieds dans le sable'},
              'presentation': {'fr': 'Des établissements du littoral.'},
              'accepted_listing_types': ['chambre_hotel', 'residence'], 'state': 'active', 'position': 1}
    return Collection(**{**values, **fields})


def coastal_zones() -> list[Zone]:
    return [Zone(code=code, country='TG', name={'fr': code}, position=position)
            for position, code in enumerate(SEASIDE_ZONES, start=1)]


def make_catalog(*, collections=None, zones=None, open_codes=SEASIDE_ZONES, module_active=True,
                 listings=None) -> CatalogService:
    collections = [seaside_collection()] if collections is None else collections
    openings = [Opening(collection='seaside', zone=code, is_open=True) for code in open_codes]
    return CatalogService(collections=MemoryCollections(*collections),
                          zones=MemoryZones(*(coastal_zones() if zones is None else zones)),
                          openings=MemoryOpenings(*openings), listings=listings or MemoryListings(),
                          clock=FixedClock(), is_module_active=lambda: module_active)


def make_service(*listings, open_codes=SEASIDE_ZONES, module_active=True, published=True) -> EvasionService:
    lookup = MemoryListings(*listings, published=published)
    catalog = make_catalog(open_codes=open_codes, module_active=module_active, listings=lookup)
    return EvasionService(offers=MemoryOffers(), catalog=catalog, listings=lookup, clock=FixedClock(),
                          is_module_active=lambda: module_active)
