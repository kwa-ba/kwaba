"""The listings of the hebergements module, read through its interface (ADR-019)."""
import uuid

from apps.evasion.application.ports import ListingLookup
from apps.hebergements import api as hebergements


class HebergementsListingLookup(ListingLookup):
    def listing(self, listing_id: uuid.UUID) -> dict | None:
        return hebergements.fiche(listing_id)

    def is_published(self, listing_id: uuid.UUID) -> bool:
        return hebergements.est_publiee(listing_id)

    def listing_types(self) -> list[str]:
        return list(hebergements.TYPES)
