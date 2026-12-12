"""ADR-058: what travellers read of the collections and of their open zones."""
from apps.evasion.models import EvasionCollectionModel, EvasionZoneNoticeModel, EvasionZoneOpeningModel

COLLECTIONS = '/api/v1/evasion/collections/'


def _open(collection, zone):
    EvasionZoneOpeningModel.objects.update_or_create(collection_id=collection, zone_id=zone,
                                                     defaults={'is_open': True})


def test_only_active_collections_in_the_language_of_the_request(api_client):
    response = api_client.get(COLLECTIONS, HTTP_ACCEPT_LANGUAGE='en')

    assert response.status_code == 200
    assert [c['code'] for c in response.data['results']] == ['seaside']
    assert response.data['results'][0]['name'] == 'Seaside'


def test_a_missing_translation_falls_back_to_french(api_client):
    EvasionCollectionModel.objects.filter(code='seaside').update(tagline={'fr': 'Les pieds dans le sable'})

    response = api_client.get(COLLECTIONS, HTTP_ACCEPT_LANGUAGE='en')

    assert response.data['results'][0]['tagline'] == 'Les pieds dans le sable'


def test_open_zones_of_a_collection_with_their_notice(api_client):
    EvasionCollectionModel.objects.filter(code='nature_forest').update(state='active')
    _open('nature_forest', 'plateaux')
    EvasionZoneNoticeModel.objects.create(zone_id='plateaux', kind='vigilance',
                                          text={'fr': 'Pistes glissantes.', 'en': 'Slippery tracks.'})

    response = api_client.get(f'{COLLECTIONS}nature_forest/zones/', {'country': 'TG'}, HTTP_ACCEPT_LANGUAGE='en')

    assert response.status_code == 200
    assert response.data['results'] == [{'code': 'plateaux', 'country': 'TG', 'name': 'Plateaux',
                                          'notice': {'kind': 'vigilance', 'text': 'Slippery tracks.',
                                                     'updated_at': None}}]
    assert api_client.get(f'{COLLECTIONS}nature_forest/zones/', {'country': 'BJ'}).data['results'] == []


def test_a_draft_collection_has_no_zones_for_travellers(api_client):
    _open('culture_traditions', 'plateaux')

    assert api_client.get(f'{COLLECTIONS}culture_traditions/zones/').status_code == 404


def test_hidden_module_answers_404(api_client, evasion_off):
    assert api_client.get(COLLECTIONS).status_code == 404
    assert api_client.get(f'{COLLECTIONS}seaside/zones/').status_code == 404
