"""An offer as the API sends it."""
from apps.evasion.domain.entities import Offer


def offer_data(offer: Offer) -> dict:
    return {
        'listing_id': str(offer.listing_id),
        'coastal_zone': offer.coastal_zone,
        'view': offer.view,
        'board_type': offer.board_type,
        'inclusions': offer.inclusions,
        'supervised_beach': offer.supervised_beach,
        'swimming_rules': offer.swimming_rules,
    }


def host_offer_data(offer: Offer) -> dict:
    """The offer as its host reads it: with the team's removal, if any, and its reason (ADR-050)."""
    removal = {'removed_at': offer.removed_at, 'reason': offer.removal_reason} if offer.is_removed else None
    return {**offer_data(offer), 'removal': removal}
