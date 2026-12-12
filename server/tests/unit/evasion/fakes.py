"""In-memory adapters of the Evasion ports, for the use cases without a database."""
import copy
import uuid
from datetime import datetime, timezone

from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.ports import (
    Clock, CollectionRepository, DraftRepository, FileStore, FormRepository, ListingLookup, OfferRepository,
    OpeningRepository, StoredFile, ZoneRepository,
)
from apps.evasion.application.service import EvasionService
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.fields import FieldDefinition, FormVersion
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
        self.by_key = {}

    def get(self, listing_id, collection):
        return copy.deepcopy(self.by_key.get((listing_id, collection)))

    def of_listing(self, listing_id):
        return [copy.deepcopy(o) for (lid, _), o in self.by_key.items() if lid == listing_id]

    def of_listings(self, listing_ids):
        ids = set(listing_ids)
        return [copy.deepcopy(o) for (lid, _), o in self.by_key.items() if lid in ids]

    def on_older_versions(self, collection, current):
        return [copy.deepcopy(o) for o in self.by_key.values() if o.collection == collection
                and o.form_version < current]

    def of_collection(self, collection):
        return [copy.deepcopy(o) for o in self.by_key.values() if o.collection == collection]

    def to_check(self):
        return [copy.deepcopy(o) for o in self.by_key.values() if o.is_to_check]

    def save(self, offer):
        self.by_key[(offer.listing_id, offer.collection)] = copy.deepcopy(offer)
        return copy.deepcopy(offer)

    def delete(self, listing_id, collection):
        self.by_key.pop((listing_id, collection), None)


class MemoryDrafts(DraftRepository):
    def __init__(self):
        self.by_key = {}

    def get(self, listing_id, collection):
        return self.by_key.get((listing_id, collection))

    def of_listing(self, listing_id):
        return [d for (lid, _), d in self.by_key.items() if lid == listing_id]

    def save(self, draft):
        self.by_key[(draft.listing_id, draft.collection)] = draft
        return draft

    def delete(self, listing_id, collection):
        self.by_key.pop((listing_id, collection), None)


class MemoryForms(FormRepository):
    def __init__(self, *versions):
        self.versions = list(versions)

    def current(self, collection):
        found = [v for v in self.versions if v.collection == collection]
        return max(found, key=lambda v: v.number) if found else None

    def get(self, collection, number):
        return next((v for v in self.versions if v.collection == collection and v.number == number), None)

    def numbers(self, collection):
        return [v.number for v in self.versions if v.collection == collection]

    def publish(self, version):
        self.versions.append(version)
        return version


class MemoryFiles(FileStore):
    def __init__(self):
        self.files = {}

    def add(self, listing_id, collection, field, kind, upload):
        stored = StoredFile(id=uuid.uuid4(), listing_id=listing_id, collection=collection, field=field, kind=kind,
                            name='file', url='/media/file.jpg' if kind == 'photo' else '')
        self.files[str(stored.id)] = stored
        return stored

    def of_listing(self, listing_id, ids):
        return {i: self.files[i] for i in ids if i in self.files and self.files[i].listing_id == listing_id}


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
        self.listings_by_id = {listing['id']: listing for listing in listings}
        self.is_listed_published = published

    def listing(self, listing_id):
        return self.listings_by_id.get(listing_id)

    def is_published(self, listing_id):
        return self.is_listed_published and listing_id in self.listings_by_id

    def listings(self, listing_ids):
        return {i: self.listings_by_id[i] for i in listing_ids if i in self.listings_by_id}

    def published(self, listing_ids):
        return {i for i in listing_ids if self.is_published(i)}

    def listing_types(self):
        return LISTING_TYPES

    def listings_of_host(self, host_id):
        return [listing for listing in self.listings_by_id.values() if listing['host_id'] == host_id]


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


SEASIDE_FORM = FormVersion(collection='seaside', number=1, fields=[
    FieldDefinition(code='beach_access_on_foot', label={'fr': 'Plage à pied'}, type='yes_no', required=True,
                    disqualifying=True, agent_check='visit', position=0),
    FieldDefinition(code='board_type', label={'fr': 'Formule'}, type='choice', required=True, agent_check='visit',
                    traveller_visible=True, filterable=True, position=1,
                    options={'choices': [{'code': c, 'label': {'fr': c}} for c in
                                         ('room_only', 'breakfast', 'half_board', 'full_board', 'all_inclusive')]}),
    FieldDefinition(code='host_notes', label={'fr': 'Précisions'}, type='text', display_role='host_notes', position=2),
])
NATURE_FORM = FormVersion(collection='nature_forest', number=1, fields=[
    FieldDefinition(code='first_aid_kit', label={'fr': 'Trousse'}, type='yes_no', required=True, disqualifying=True,
                    agent_check='visit', position=0),
    FieldDefinition(code='guide_included', label={'fr': 'Guide'}, type='yes_no', agent_check='visit', position=1),
    FieldDefinition(code='guide_name', label={'fr': 'Nom'}, type='text', required=True, depends_on='guide_included',
                    agent_check='remote', position=2),
    FieldDefinition(code='guide_phone', label={'fr': 'Téléphone'}, type='phone', required=True,
                    depends_on='guide_included', agent_check='remote', position=3),
    FieldDefinition(code='trail_photos', label={'fr': 'Photos'}, type='photo', required=True, agent_check='remote',
                    traveller_visible=True, position=4),
])


def make_service(*listings, open_codes=SEASIDE_ZONES, module_active=True, published=True, collections=None,
                 zones=None, forms=(SEASIDE_FORM,), openings=()) -> EvasionService:
    lookup = MemoryListings(*listings, published=published)
    catalog = make_catalog(open_codes=open_codes, module_active=module_active, listings=lookup,
                           collections=collections, zones=zones)
    for collection, zone in openings:
        catalog.openings.save(Opening(collection=collection, zone=zone, is_open=True))
    return EvasionService(offers=MemoryOffers(), drafts=MemoryDrafts(), forms=MemoryForms(*forms),
                          files=MemoryFiles(), catalog=catalog, listings=lookup, clock=FixedClock(),
                          is_module_active=lambda: module_active)
