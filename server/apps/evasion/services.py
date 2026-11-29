"""Rules of an Evasion offer that depend on its listing (ADR-049)."""
from apps.hebergements import api as hebergements

from .catalog import BOARD_TYPES_WITH_BREAKFAST, ELIGIBLE_LISTING_TYPES
from .models import EvasionOfferModel


class OfferRefused(Exception):
    """The listing cannot have this offer; `key` is the message to show (shared.language)."""

    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def check_listing(listing: dict, board_type: str) -> None:
    if listing['type'] not in ELIGIBLE_LISTING_TYPES:
        raise OfferRefused('evasion.listing_type_not_eligible')
    if board_type in BOARD_TYPES_WITH_BREAKFAST and listing['petit_dejeuner'] != 'inclus':
        raise OfferRefused('evasion.breakfast_must_be_included')


def save_offer(listing: dict, data: dict) -> EvasionOfferModel:
    """Creates or replaces the offer of the listing (the whole block is sent at once)."""
    check_listing(listing, data['board_type'])
    fields = {'view': '', 'inclusions': [], 'supervised_beach': None, 'swimming_rules': '', **data}
    offer, _ = EvasionOfferModel.objects.update_or_create(listing_id=listing['id'], defaults=fields)
    return offer


def is_visible_to(offer: EvasionOfferModel, listing: dict, user, zone_open: bool) -> bool:
    """Travellers see the offer of a published listing in an open zone; its host always sees it."""
    if user.is_authenticated and user.pk == listing['host_id']:
        return True
    return zone_open and hebergements.est_publiee(listing['id'])
