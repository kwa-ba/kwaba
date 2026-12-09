"""The search of the Evasion offers in PostgreSQL (ADR-061), on the GIN index of the answers."""
from django.db.models import Q

from apps.evasion.application.ports import OfferSearch
from apps.evasion.domain.entities import VERIFIED
from apps.evasion.domain.search import ANY_OF, AT_LEAST, AT_MOST, CONTAINS, EQUALS, AnswerFilter
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel

LOOKUPS = {EQUALS: '', ANY_OF: '__in', CONTAINS: '__contains', AT_LEAST: '__gte', AT_MOST: '__lte'}


def _condition(answer_filter: AnswerFilter) -> Q:
    return Q(**{f'data__{answer_filter.code}{LOOKUPS[answer_filter.kind]}': answer_filter.value})


class DjangoOfferSearch(OfferSearch):
    def listing_ids(self, *, open_pairs, country, filters):
        in_open_zone = Q(pk__in=[])
        for collection, zone in open_pairs:
            in_open_zone |= Q(collection_id=collection, zone_id=zone)
        offers = EvasionOfferModel.objects.in_collection().filter(in_open_zone, status=VERIFIED, needs_review=False)
        if country:
            offers = offers.filter(country=country)
        for answer_filter in filters:
            offers = offers.filter(_condition(answer_filter))
        return offers.values_list('listing_id', flat=True)
