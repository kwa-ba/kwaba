"""A listing saved in the hebergements module: its Evasion offers are put to review when its type is no longer
accepted or its city is now in another or a closed zone (ADR-060)."""
import uuid

from apps.evasion.infrastructure.container import evasion_service
from apps.hebergements import api as hebergements


def review_listing(listing_id: uuid.UUID) -> None:
    service = evasion_service()
    if not service.offers.of_listing(listing_id):
        return
    listing = service.listings.listing(listing_id)
    if listing is not None:
        service.review_listing(listing)


def register() -> None:
    hebergements.enregistrer_suivi(review_listing)
