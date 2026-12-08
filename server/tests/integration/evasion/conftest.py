import pytest

from apps.evasion.models import EvasionOfferModel, EvasionZoneOpeningModel

OFFERS = '/api/v1/evasion/listings/'
LISTINGS = '/api/v1/hebergements/'


def offer_url(listing) -> str:
    return f'{OFFERS}{listing.id}/'


@pytest.fixture
def evasion_off(settings):
    """Module hidden, as in production (the tests show every module by default)."""
    settings.MODULES = {**settings.MODULES, 'evasion': False}


@pytest.fixture
def hotel(make_user, make_hebergement):
    """A published hotel room whose breakfast is included."""
    return make_hebergement(host=make_user(role='hote'), name='Hôtel de la plage', type='chambre_hotel',
                            petit_dejeuner='inclus', max_guests=4)


@pytest.fixture
def make_offer():
    def _make(listing, **fields):
        fields.setdefault('coastal_zone', 'aneho')
        fields.setdefault('board_type', 'all_inclusive')
        return EvasionOfferModel.objects.create(listing_id=listing.id, **fields)

    return _make


def close_for_seaside(*zones):
    """Closes these zones for Bord de mer, as a super administrator would in the back-office."""
    EvasionZoneOpeningModel.objects.filter(collection_id='seaside', zone_id__in=zones).update(is_open=False)
