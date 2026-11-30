import pytest
from django.utils import timezone

from apps.evasion.models import EvasionOfferModel, EvasionZoneModel

from .conftest import LISTINGS, OFFERS, offer_url


def _names(response):
    assert response.status_code == 200
    return {listing['name'] for listing in response.data['results']}


@pytest.fixture
def coast(make_user, make_hebergement, make_offer):
    host = make_user(role='hote')
    aneho = make_hebergement(host=host, name='Aného resort', type='chambre_hotel', max_guests=6, amenities=['piscine'])
    baguida = make_hebergement(host=host, name='Baguida lodge', type='residence', max_guests=2)
    make_hebergement(host=host, name='Appartement Tokoin', type='appartement')
    make_offer(aneho, coastal_zone='aneho', view='sea', board_type='all_inclusive', inclusions=['pool_access'])
    make_offer(baguida, coastal_zone='baguida', view='lagoon', board_type='half_board')
    return {'aneho': aneho, 'baguida': baguida}


def test_the_collection_holds_the_listings_with_an_offer(api_client, coast):
    assert _names(api_client.get(LISTINGS, {'collection': 'seaside'})) == {'Aného resort', 'Baguida lodge'}


@pytest.mark.parametrize('params, expected', [
    ({'coastal_zone': 'aneho'}, {'Aného resort'}),
    ({'view': 'lagoon'}, {'Baguida lodge'}),
    ({'board_type': 'all_inclusive'}, {'Aného resort'}),
    ({'equipements': 'piscine'}, {'Aného resort'}),
    ({'guests': '4'}, {'Aného resort'}),
    ({'coastal_zone': 'agbodrafo'}, set()),
])
def test_filters_of_the_collection(api_client, coast, params, expected):
    assert _names(api_client.get(LISTINGS, {'collection': 'seaside', **params})) == expected


def test_only_open_zones_are_shown(api_client, coast):
    EvasionZoneModel.objects.exclude(code='baguida').update(is_open=False)

    assert _names(api_client.get(LISTINGS, {'collection': 'seaside'})) == {'Baguida lodge'}
    assert api_client.get(offer_url(coast['aneho'])).status_code == 404
    assert api_client.get(offer_url(coast['baguida'])).status_code == 200


def test_boards_taken_out_by_the_team_leave_the_collection(api_client, coast):
    EvasionOfferModel.objects.filter(listing_id=coast['aneho'].id).update(removed_at=timezone.now())

    assert _names(api_client.get(LISTINGS, {'collection': 'seaside'})) == {'Baguida lodge'}
    assert api_client.get(offer_url(coast['aneho'])).status_code == 404
    assert api_client.get(OFFERS, {'ids': str(coast['aneho'].id)}).data['results'] == []


def test_an_unknown_collection_holds_nothing(api_client, coast):
    assert _names(api_client.get(LISTINGS, {'collection': 'mountain'})) == set()


def test_traveller_reads_the_offer_of_a_listing(api_client, coast):
    response = api_client.get(offer_url(coast['aneho']))

    assert response.status_code == 200
    assert response.data == {
        'listing_id': str(coast['aneho'].id), 'coastal_zone': 'aneho', 'view': 'sea', 'board_type': 'all_inclusive',
        'inclusions': ['pool_access'], 'supervised_beach': None, 'swimming_rules': '',
    }


def test_offer_of_a_listing_without_one(api_client, make_hebergement):
    assert api_client.get(offer_url(make_hebergement())).status_code == 404


def test_offers_of_a_page_of_results(api_client, coast, make_hebergement):
    ids = [coast['aneho'].id, coast['baguida'].id, make_hebergement().id]

    response = api_client.get(OFFERS, {'ids': ','.join(str(i) for i in ids) + ',not-an-id'})

    assert response.status_code == 200
    assert {offer['listing_id'] for offer in response.data['results']} == {str(i) for i in ids[:2]}
