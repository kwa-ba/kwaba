import pytest

from apps.evasion.models import EvasionOfferModel, EvasionZoneOpeningModel

OFFERS = '/api/v1/evasion/listings/'
SEASIDE_ANSWERS = {'beach_access_on_foot': True, 'board_type': 'all_inclusive'}
LISTINGS = '/api/v1/hebergements/'


def offer_url(listing, collection='seaside') -> str:
    return f'{OFFERS}{listing.id}/offers/{collection}/'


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
    """A verified offer, by default of Bord de mer (columns as keyword arguments, other keyword arguments as
    answers)."""
    columns = {'status', 'recheck_mode', 'needs_review', 'review_reason', 'removed_at', 'removed_by_id',
               'removal_reason'}

    def _make(listing, collection='seaside', zone='aneho', **fields):
        data = {'beach_access_on_foot': True, 'board_type': 'all_inclusive'} if collection == 'seaside' else {}
        data.update({key: value for key, value in fields.items() if key not in columns})
        return EvasionOfferModel.objects.create(
            listing_id=listing.id, collection_id=collection, zone_id=zone, country='TG', form_version=1, data=data,
            **{'status': 'verified', **{key: value for key, value in fields.items() if key in columns}})

    return _make


def close_for_seaside(*zones):
    """Closes these zones for Bord de mer, as a super administrator would in the back-office."""
    EvasionZoneOpeningModel.objects.filter(collection_id='seaside', zone_id__in=zones).update(is_open=False)
