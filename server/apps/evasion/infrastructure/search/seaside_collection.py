"""Bord de mer in the listing search (ADR-049, ADR-059): GET /api/v1/hebergements/?collection=seaside, with the
filters coastal_zone, view and board_type. Only the offers travellers may see. Pool and capacity use the search's own
filters (equipements=piscine, guests)."""
from collections.abc import Mapping

from apps.evasion.domain.entities import VERIFIED
from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel

NAME = 'seaside'

FILTERS = {'coastal_zone': 'zone_id', 'view': 'data__view', 'board_type': 'data__board_type'}


def listing_ids(query_params: Mapping[str, str]):
    offers = EvasionOfferModel.objects.in_collection().filter(
        collection_id=NAME, collection__state='active', status=VERIFIED, needs_review=False,
        zone_id__in=evasion_service().open_zones())
    for name, column in FILTERS.items():
        value = query_params.get(name)
        if value:
            offers = offers.filter(**{column: value})
    return offers.values_list('listing_id', flat=True)
