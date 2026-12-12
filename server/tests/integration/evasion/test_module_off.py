"""EVA-10: with the module hidden, as in production, the offer 1 is strictly unchanged."""
import pytest

from .conftest import LISTINGS, OFFERS, SEASIDE_ANSWERS, offer_url


@pytest.fixture
def seaside_hotel(hotel, make_offer, make_hebergement):
    make_offer(hotel)
    make_hebergement(name='Villa Agoè', type='villa')
    return hotel


def test_hidden_module_answers_as_if_it_did_not_exist(api_client, client_for, evasion_off, seaside_hotel):
    from apps.users.api import compte

    host = client_for(compte(seaside_hotel.host_id))
    assert api_client.get(OFFERS, {'ids': str(seaside_hotel.id)}).status_code == 404
    assert api_client.get(f'{OFFERS}{seaside_hotel.id}/').status_code == 404
    assert host.get(f'{OFFERS}{seaside_hotel.id}/proposals/').status_code == 404
    assert host.put(offer_url(seaside_hotel), {'zone': 'aneho', 'data': SEASIDE_ANSWERS},
                    format='json').status_code == 404
    assert host.put(f'{OFFERS}{seaside_hotel.id}/drafts/seaside/', {'data': {}}, format='json').status_code == 404
    assert host.delete(offer_url(seaside_hotel)).status_code == 404


def test_hidden_collection_holds_nothing(api_client, evasion_off, seaside_hotel):
    assert api_client.get(LISTINGS, {'collection': 'seaside'}).data['results'] == []


@pytest.mark.parametrize('module_on', [False, True])
def test_listing_search_and_page_do_not_change(api_client, settings, seaside_hotel, module_on):
    """The search without ?collection= and the listing page answer the same, whatever the module and the offers."""
    settings.MODULES = {**settings.MODULES, 'evasion': False}
    search_before = api_client.get(LISTINGS).json()
    page_before = api_client.get(f'{LISTINGS}{seaside_hotel.id}/').json()

    settings.MODULES = {**settings.MODULES, 'evasion': module_on}

    assert api_client.get(LISTINGS).json() == search_before
    assert api_client.get(f'{LISTINGS}{seaside_hotel.id}/').json() == page_before
    assert len(search_before['results']) == 2
