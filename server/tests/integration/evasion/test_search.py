"""ADR-061: one search collection « evasion », filtered by collection, zone, country and filterable fields."""
import pytest

from apps.evasion.models import EvasionCollectionModel, EvasionZoneOpeningModel

from .conftest import LISTINGS, close_for_seaside


def _names(api_client, **params):
    response = api_client.get(LISTINGS, {'collection': 'evasion', **params})
    assert response.status_code == 200
    return {listing['name'] for listing in response.data['results']}


@pytest.fixture
def offers(make_user, make_hebergement, make_offer):
    EvasionCollectionModel.objects.filter(code='nature_forest').update(state='active')
    EvasionZoneOpeningModel.objects.create(collection_id='nature_forest', zone_id='plateaux', is_open=True)
    host = make_user(role='hote')
    resort = make_hebergement(host=host, name='Aného resort', type='chambre_hotel')
    lodge = make_hebergement(host=host, name='Baguida lodge', type='residence')
    inn = make_hebergement(host=host, name='Auberge de Kpalimé', type='auberge')
    make_offer(resort, zone='aneho', board_type='all_inclusive', view='sea')
    make_offer(lodge, zone='baguida', board_type='half_board', view='lagoon')
    make_offer(inn, collection='nature_forest', zone='plateaux', first_aid_kit=True, hike_level='easy')
    make_hebergement(host=host, name='Studio Tokoin', type='studio')


def test_every_active_collection_without_a_collection_code(api_client, offers):
    assert _names(api_client) == {'Aného resort', 'Baguida lodge', 'Auberge de Kpalimé'}
    assert _names(api_client, evasion_collection='nature_forest') == {'Auberge de Kpalimé'}
    assert _names(api_client, evasion_collection='culture_traditions') == set()  # still a draft


def test_zone_and_country(api_client, offers):
    assert _names(api_client, evasion_zone='baguida') == {'Baguida lodge'}
    assert _names(api_client, country='tg') == {'Aného resort', 'Baguida lodge', 'Auberge de Kpalimé'}
    assert _names(api_client, country='BJ') == set()
    close_for_seaside('baguida')
    assert _names(api_client, evasion_collection='seaside') == {'Aného resort'}


@pytest.mark.parametrize('params, expected', [
    ({'f_board_type': 'all_inclusive'}, {'Aného resort'}),
    ({'f_board_type': 'all_inclusive,half_board'}, {'Aného resort', 'Baguida lodge'}),
    ({'f_view': 'lagoon'}, {'Baguida lodge'}),
    ({'f_view': 'lagoon', 'f_board_type': 'all_inclusive'}, set()),
    ({'f_board_type': 'casino'}, {'Aného resort', 'Baguida lodge'}),  # an unknown value is left out
])
def test_filterable_fields(api_client, offers, params, expected):
    assert _names(api_client, evasion_collection='seaside', **params) == expected


def test_the_collections_give_their_filters(api_client, offers):
    response = api_client.get('/api/v1/evasion/collections/', HTTP_ACCEPT_LANGUAGE='en')

    seaside = next(c for c in response.data['results'] if c['code'] == 'seaside')
    board = next(f for f in seaside['filters'] if f['code'] == 'board_type')
    assert board['label'] == 'Board' and board['type'] == 'choice'
    assert {'code': 'all_inclusive', 'label': 'All inclusive'} in board['options']['choices']
