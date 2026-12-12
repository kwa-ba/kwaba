import pytest
from django.utils import timezone

from apps.evasion.models import EvasionOfferModel

from .conftest import LISTINGS, OFFERS, close_for_seaside


def _offers_of(api_client, listing):
    return api_client.get(f'{OFFERS}{listing.id}/').data['results']


SEASIDE = {'collection': 'evasion', 'evasion_collection': 'seaside'}


def _names(response):
    assert response.status_code == 200
    return {listing['name'] for listing in response.data['results']}


@pytest.fixture
def coast(make_user, make_hebergement, make_offer):
    host = make_user(role='hote')
    aneho = make_hebergement(host=host, name='Aného resort', type='chambre_hotel', max_guests=6, amenities=['piscine'])
    baguida = make_hebergement(host=host, name='Baguida lodge', type='residence', max_guests=2)
    make_hebergement(host=host, name='Appartement Tokoin', type='appartement')
    make_offer(aneho, zone='aneho', view='sea', board_type='all_inclusive', inclusions=['pool_access'])
    make_offer(baguida, zone='baguida', view='lagoon', board_type='half_board')
    return {'aneho': aneho, 'baguida': baguida}


def test_the_collection_holds_the_listings_with_an_offer(api_client, coast):
    assert _names(api_client.get(LISTINGS, SEASIDE)) == {'Aného resort', 'Baguida lodge'}


@pytest.mark.parametrize('params, expected', [
    ({'evasion_zone': 'aneho'}, {'Aného resort'}),
    ({'f_view': 'lagoon'}, {'Baguida lodge'}),
    ({'f_board_type': 'all_inclusive'}, {'Aného resort'}),
    ({'equipements': 'piscine'}, {'Aného resort'}),
    ({'guests': '4'}, {'Aného resort'}),
    ({'evasion_zone': 'agbodrafo'}, set()),
])
def test_filters_of_the_collection(api_client, coast, params, expected):
    assert _names(api_client.get(LISTINGS, {**SEASIDE, **params})) == expected


def test_only_open_zones_are_shown(api_client, coast):
    close_for_seaside('lome_beach', 'avepozo', 'agbodrafo', 'aneho')

    assert _names(api_client.get(LISTINGS, SEASIDE)) == {'Baguida lodge'}
    assert _offers_of(api_client, coast['aneho']) == []
    assert len(_offers_of(api_client, coast['baguida'])) == 1


def test_boards_taken_out_by_the_team_leave_the_collection(api_client, coast):
    EvasionOfferModel.objects.filter(listing_id=coast['aneho'].id).update(removed_at=timezone.now())

    assert _names(api_client.get(LISTINGS, SEASIDE)) == {'Baguida lodge'}
    assert _offers_of(api_client, coast['aneho']) == []
    assert api_client.get(OFFERS, {'ids': str(coast['aneho'].id)}).data['results'] == []


def test_an_unknown_collection_holds_nothing(api_client, coast):
    assert _names(api_client.get(LISTINGS, {'collection': 'mountain'})) == set()


def test_offers_not_verified_or_to_review_are_not_shown(api_client, coast):
    EvasionOfferModel.objects.filter(listing_id=coast['aneho'].id).update(status='declared')
    EvasionOfferModel.objects.filter(listing_id=coast['baguida'].id).update(needs_review=True)

    assert _names(api_client.get(LISTINGS, SEASIDE)) == set()


def test_traveller_reads_the_offer_of_a_listing(api_client, coast):
    EvasionOfferModel.objects.filter(listing_id=coast['aneho'].id).update(
        data={'beach_access_on_foot': True, 'view': 'sea', 'board_type': 'all_inclusive',
              'inclusions': ['pool_access'], 'host_notes': 'Pirogue le dimanche.'})

    [offer] = _offers_of(api_client, coast['aneho'])

    assert (offer['collection'], offer['zone'], offer['country']) == ('seaside', 'aneho', 'TG')
    assert offer['host_notes'] == 'Pirogue le dimanche.'
    assert 'host_notes' not in [answer['code'] for answer in offer['answers']]
    assert offer['notice'] is None
    # The former keys of Bord de mer are gone (ADR-062): everything is in the answers
    assert 'coastal_zone' not in offer and 'board_type' not in offer
    assert {answer['code']: answer['value'] for answer in offer['answers']}['board_type'] == 'all_inclusive'


def test_offer_of_a_listing_without_one(api_client, make_hebergement):
    assert _offers_of(api_client, make_hebergement()) == []


def test_offers_of_a_page_of_results(api_client, coast, make_hebergement):
    ids = [coast['aneho'].id, coast['baguida'].id, make_hebergement().id]

    response = api_client.get(OFFERS, {'ids': ','.join(str(i) for i in ids) + ',not-an-id'})

    assert response.status_code == 200
    assert {offer['listing_id'] for offer in response.data['results']} == {str(i) for i in ids[:2]}
