"""Collections, zones, openings and notices of Evasion (ADR-058): managed by the team, read by travellers."""
import uuid
from collections.abc import Callable

from apps.evasion.application import catalog_input as check
from apps.evasion.application.ports import (
    Clock,
    CollectionRepository,
    ListingLookup,
    OpeningRepository,
    ZoneRepository,
)
from apps.evasion.domain.catalog import ACTIVE, DRAFT, STATES, Collection, missing_to_activate
from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.domain.places import NOTICE_KINDS, Notice, Opening, Zone, normalize_locality, zone_of

MISSING_LABELS = {'name': 'le nom', 'tagline': "l'accroche", 'presentation': 'la présentation',
                  'accepted_listing_types': "au moins un type d'annonce"}


def _refuse_if(errors: dict) -> None:
    if errors:
        raise CatalogRefused(errors)


class CatalogService:
    def __init__(self, *, collections: CollectionRepository, zones: ZoneRepository, openings: OpeningRepository,
                 listings: ListingLookup, clock: Clock, is_module_active: Callable[[], bool]):
        self.collections = collections
        self.zones = zones
        self.openings = openings
        self.listings = listings
        self.clock = clock
        self.is_module_active = is_module_active

    # Read by travellers

    def active_collections(self) -> list[Collection]:
        """Active collections, none while the module is hidden."""
        if not self.is_module_active():
            return []
        return [c for c in self.collections.all() if c.is_active]

    def open_zone_codes(self, collection: str) -> list[str]:
        """Zones switched open for the collection, by position, whether the module is shown or not."""
        open_zones = {o.zone for o in self.openings.for_collection(collection) if o.is_open}
        return [zone.code for zone in self.zones.all() if zone.code in open_zones]

    def zones_for_travellers(self, collection: str, country: str = '') -> list[Zone] | None:
        """Open zones of an active collection, with their notice; None when travellers cannot see the collection."""
        found = self.collections.get(collection)
        if found is None or not found.is_active or not self.is_module_active():
            return None
        open_codes = set(self.open_zone_codes(collection))
        return [z for z in self.zones.all() if z.code in open_codes and (not country or z.country == country.upper())]

    def zone_of(self, city: str, place: str) -> str | None:
        return zone_of(city, place, self.zones.localities())

    # Collections, by the team

    def create_collection(self, data: dict) -> Collection:
        errors: dict = {}
        code = check.code(data.get('code'), errors)
        if code and self.collections.get(code) is not None:
            errors['code'] = ['Une collection porte déjà ce code.']
        _refuse_if(errors)
        collection = Collection(code=code, name={}, tagline={}, presentation={}, accepted_listing_types=[])
        return self._apply(collection, {'state': DRAFT, **data})

    def update_collection(self, code: str, data: dict) -> Collection | None:
        collection = self.collections.get(code)
        return None if collection is None else self._apply(collection, data)

    def _apply(self, collection: Collection, data: dict) -> Collection:
        errors: dict = {}
        for field in ('name', 'tagline', 'presentation'):
            if field in data:
                setattr(collection, field, check.text_in_languages(data[field], field, errors))
        if 'accepted_listing_types' in data:
            collection.accepted_listing_types = check.listing_types(
                data['accepted_listing_types'], self.listings.listing_types(), errors)
        if 'icon' in data:
            collection.icon = check.short_text(data['icon'], 'icon', errors, max_length=40)
        if 'position' in data:
            collection.position = check.position(data['position'], errors)
        if 'state' in data:
            if data['state'] not in STATES:
                errors['state'] = ['État attendu : draft ou active.']
            else:
                collection.state = data['state']
        _refuse_if(errors)
        missing = missing_to_activate(collection)
        if collection.state == ACTIVE and missing:
            raise CatalogRefused({'state': ['Pour activer la collection, renseignez en français '
                                            + ', '.join(MISSING_LABELS[m] for m in missing) + '.']})
        self.collections.save(collection)
        return collection

    def set_internal_note(self, code: str, text, by_id: uuid.UUID) -> Collection | None:
        collection = self.collections.get(code)
        if collection is None:
            return None
        errors: dict = {}
        collection.internal_note = check.short_text(text, 'internal_note', errors, max_length=check.MAX_NOTE)
        _refuse_if(errors)
        collection.internal_note_updated_at, collection.internal_note_updated_by_id = self.clock.now(), by_id
        self.collections.save(collection)
        return collection

    # Zones, by the team

    def create_zone(self, data: dict) -> Zone:
        errors: dict = {}
        code = check.code(data.get('code'), errors)
        if code and self.zones.get(code) is not None:
            errors['code'] = ['Une zone porte déjà ce code.']
        _refuse_if(errors)
        return self._apply_zone(Zone(code=code, country='', name={}), {'country': None, 'name': None, **data})

    def update_zone(self, code: str, data: dict) -> Zone | None:
        zone = self.zones.get(code)
        return None if zone is None else self._apply_zone(zone, data)

    def _apply_zone(self, zone: Zone, data: dict) -> Zone:
        errors: dict = {}
        if 'country' in data:
            zone.country = check.country(data['country'], errors)
        if 'name' in data:
            zone.name = check.text_in_languages(data['name'], 'name', errors)
            if 'name' not in errors and not zone.name.get('fr'):
                errors['name'] = ['Le nom en français est obligatoire.']
        if 'position' in data:
            zone.position = check.position(data['position'], errors)
        _refuse_if(errors)
        self.zones.save(zone)
        return zone

    def set_localities(self, code: str, labels) -> Zone | None:
        if self.zones.get(code) is None:
            return None
        if not isinstance(labels, list) or not all(isinstance(label, str) for label in labels):
            raise CatalogRefused({'localities': ['Liste de villes ou de quartiers attendue.']})
        normalized = list(dict.fromkeys(n for n in (normalize_locality(label) for label in labels) if n))
        if any(len(label) > check.MAX_LOCALITY for label in normalized):
            raise CatalogRefused({'localities': [f'{check.MAX_LOCALITY} caractères au plus par localité.']})
        self.zones.set_localities(code, normalized)
        return self.zones.get(code)

    def set_notice(self, code: str, kind, text, by_id: uuid.UUID) -> Zone | None:
        if self.zones.get(code) is None:
            return None
        errors: dict = {}
        if kind not in NOTICE_KINDS:
            errors['kind'] = ['Nature attendue : info ou vigilance.']
        value = check.text_in_languages(text, 'text', errors)
        if 'text' not in errors and not value.get('fr'):
            errors['text'] = ["Le texte de l'avis en français est obligatoire."]
        _refuse_if(errors)
        self.zones.set_notice(code, Notice(kind=kind, text=value, updated_at=self.clock.now(), updated_by_id=by_id))
        return self.zones.get(code)

    def remove_notice(self, code: str) -> Zone | None:
        if self.zones.get(code) is None:
            return None
        self.zones.set_notice(code, None)
        return self.zones.get(code)

    # Openings, by a super administrator

    def switch_opening(self, collection: str, zone: str, is_open: bool, by_id: uuid.UUID) -> Opening | None:
        if self.collections.get(collection) is None or self.zones.get(zone) is None:
            return None
        opening = self.openings.get(collection, zone) or Opening(collection=collection, zone=zone, is_open=False)
        opening.switch(is_open, by_id, self.clock.now())
        self.openings.save(opening)
        return opening
