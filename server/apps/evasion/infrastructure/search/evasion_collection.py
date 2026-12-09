"""Evasion in the listing search (ADR-061): GET /api/v1/hebergements/?collection=evasion&evasion_collection=<code>
&evasion_zone=&country=&f_<field>=."""
from collections.abc import Mapping

from apps.evasion.infrastructure.container import search_service

NAME = 'evasion'


def listing_ids(query_params: Mapping[str, str]):
    return search_service().listing_ids(query_params)
