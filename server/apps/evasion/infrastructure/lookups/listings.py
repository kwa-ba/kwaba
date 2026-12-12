"""The listings of the hebergements module, read through its interface (ADR-019)."""
import uuid
from collections.abc import Iterable

from apps.evasion.application.ports import ListingLookup
from apps.hebergements import api as hebergements


class HebergementsListingLookup(ListingLookup):
    def listing(self, listing_id: uuid.UUID) -> dict | None:
        return hebergements.fiche(listing_id)

    def is_published(self, listing_id: uuid.UUID) -> bool:
        return hebergements.est_publiee(listing_id)

    def listings(self, listing_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict]:
        return hebergements.resumes(listing_ids)

    def published(self, listing_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
        return {listing_id for listing_id, summary in hebergements.resumes(listing_ids).items() if summary['publiee']}

    def listing_types(self) -> list[str]:
        return list(hebergements.TYPES)

    def listings_of_host(self, host_id: uuid.UUID) -> list[dict]:
        return list(hebergements.resumes(hebergements.ids_annonces_de(host_id)).values())
