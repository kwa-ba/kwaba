"""Collections of the listing search (ADR-049).

A module adds a collection of listings to the search (?collection=<name>), with its own filters, by declaring it at
start-up (AppConfig.ready): the listings module does not know the modules that use it. Without ?collection= the
search is unchanged.
"""
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from django.db.models import QuerySet


@dataclass(frozen=True)
class Collection:
    # False while the module of the collection is hidden: the collection then holds no listing
    is_open: Callable[[], bool]
    # Identifiers of the listings of the collection matching the query parameters (a list or a values_list queryset)
    listing_ids: Callable[[Mapping[str, str]], Iterable]


_collections: dict[str, Collection] = {}


def register(name: str, collection: Collection) -> None:
    _collections[name] = collection


def restrict(listings: QuerySet, query_params: Mapping[str, str]) -> QuerySet:
    """The listings of the requested collection; all of them without ?collection=; none for an unknown or closed one."""
    name = query_params.get('collection')
    if not name:
        return listings
    collection = _collections.get(name)
    if collection is None or not collection.is_open():
        return listings.none()
    return listings.filter(pk__in=collection.listing_ids(query_params))
