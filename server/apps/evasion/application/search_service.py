"""What travellers search among the Evasion offers (ADR-061): collection, zone, country and the filterable fields."""
from collections.abc import Iterable, Mapping

from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.ports import FormRepository, OfferSearch
from apps.evasion.domain.search import answer_filters

COLLECTION, ZONE, COUNTRY = 'evasion_collection', 'evasion_zone', 'country'


class SearchService:
    def __init__(self, *, search: OfferSearch, forms: FormRepository, catalog: CatalogService):
        self.search = search
        self.forms = forms
        self.catalog = catalog

    def listing_ids(self, params: Mapping[str, str]) -> Iterable:
        """Without `evasion_collection`, every active collection (and no field filter: fields belong to one)."""
        active = {c.code for c in self.catalog.active_collections()}
        wanted = (params.get(COLLECTION) or '').strip()
        if wanted and wanted not in active:
            return []
        collections = {wanted} if wanted else active
        zone = (params.get(ZONE) or '').strip()
        pairs = {(c, z) for c, z in self.catalog.openings.open_pairs()
                 if c in collections and (not zone or z == zone)}
        if not pairs:
            return []
        filters = answer_filters(self.forms.current(wanted), params) if wanted else []
        return self.search.listing_ids(open_pairs=pairs, country=(params.get(COUNTRY) or '').strip().upper(),
                                       filters=filters)
