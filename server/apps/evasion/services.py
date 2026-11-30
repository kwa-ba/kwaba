"""Rules of an Evasion offer that depend on its listing (ADR-049)."""
from apps.hebergements import api as hebergements

from .api import offer_data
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


def is_host(listing: dict, user) -> bool:
    return user.is_authenticated and user.pk == listing['host_id']


def is_visible_to(offer: EvasionOfferModel, listing: dict, user, zone_open: bool) -> bool:
    """Travellers see the offer of a published listing in an open zone, unless the team took it out of the collection;
    its host always sees it."""
    if is_host(listing, user):
        return True
    return not offer.is_removed and zone_open and hebergements.est_publiee(listing['id'])


def host_offer_data(offer: EvasionOfferModel) -> dict:
    """The offer as its host reads it: with the team's removal, if any, and its reason (ADR-050)."""
    removal = {'removed_at': offer.removed_at, 'reason': offer.removal_reason} if offer.is_removed else None
    return {**offer_data(offer), 'removal': removal}
