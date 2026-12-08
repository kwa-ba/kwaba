"""Seaside collection of the listing search (ADR-049): GET /api/v1/hebergements/?collection=seaside, with the
filters coastal_zone, view and board_type. Pool and capacity use the search's own filters (equipements=piscine,
guests)."""
from collections.abc import Mapping

from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel

NAME = 'seaside'

FILTERS = ('coastal_zone', 'view', 'board_type')


def listing_ids(query_params: Mapping[str, str]):
    offers = EvasionOfferModel.objects.in_collection().filter(coastal_zone__in=evasion_service().open_zones())
    for name in FILTERS:
        value = query_params.get(name)
        if value:
            offers = offers.filter(**{name: value})
    return offers.values_list('listing_id', flat=True)
