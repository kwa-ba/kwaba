"""ADR-059: the host enters an offer per collection, through the form of the collection."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.evasion.models import EvasionOfferDraftModel, EvasionOfferModel

from .conftest import OFFERS, offer_url

ANSWERS = {
    'beach_access_on_foot': True, 'view': 'sea', 'board_type': 'all_inclusive',
    'inclusions': ['pool_access', 'beach_shuttle', 'pool_access'],
    'supervised_beach': False, 'swimming_rules': '  Baignade interdite après 18 h.  ',
}
OFFER = {'zone': 'aneho', 'data': ANSWERS}


def _host_client(client_for, listing):
    from apps.users.api import compte

    return client_for(compte(listing.host_id))


def test_the_host_reads_what_the_listing_may_join(client_for, hotel):
    response = _host_client(client_for, hotel).get(f'{OFFERS}{hotel.id}/proposals/', {'zone': 'aneho'})

    assert response.status_code == 200
    assert (response.data['zone'], response.data['max_collections']) == ('aneho', 2)
    [seaside] = response.data['collections']
    assert seaside['code'] == 'seaside' and seaside['form']['number'] == 1
    assert [f['code'] for f in seaside['form']['fields']][:2] == ['beach_access_on_foot', 'board_type']


def test_host_saves_the_offer_of_their_hotel(client_for, hotel):
    response = _host_client(client_for, hotel).put(offer_url(hotel), OFFER, format='json')

    assert response.status_code == 200
    assert (response.data['status'], response.data['zone'], response.data['form_version']) == ('declared', 'aneho', 1)
    assert response.data['data']['inclusions'] == ['pool_access', 'beach_shuttle']
    assert response.data['data']['swimming_rules'] == 'Baignade interdite après 18 h.'
    assert EvasionOfferModel.objects.get(listing_id=hotel.id).data['board_type'] == 'all_inclusive'


def test_a_second_save_replaces_the_answers(client_for, hotel):
    client = _host_client(client_for, hotel)
    client.put(offer_url(hotel), OFFER, format='json')

    response = client.put(offer_url(hotel), {'data': {'beach_access_on_foot': True, 'board_type': 'full_board'}},
                          format='json')

    assert response.status_code == 200
    assert EvasionOfferModel.objects.get(listing_id=hotel.id).data == {'beach_access_on_foot': True,
                                                                        'board_type': 'full_board'}


def test_each_wrong_answer_is_explained(client_for, hotel):
    response = _host_client(client_for, hotel).put(
        offer_url(hotel), {'zone': 'aneho', 'data': {'beach_access_on_foot': False, 'view': 'mountain'}},
        format='json')

    assert response.status_code == 400
    assert {code: error['code'] for code, error in response.data['fields'].items()} == {
        'beach_access_on_foot': 'field_disqualifying'}  # the rest of the form is hidden
    assert not EvasionOfferModel.objects.exists()


def test_serviced_residence_is_eligible(client_for, make_hebergement, make_user):
    residence = make_hebergement(host=make_user(role='hote'), type='residence', petit_dejeuner='inclus')

    assert _host_client(client_for, residence).put(offer_url(residence), OFFER, format='json').status_code == 200


def test_a_private_room_cannot_join_bord_de_mer(client_for, make_hebergement, make_user):
    room = make_hebergement(host=make_user(role='hote'), type='chambre_privee', petit_dejeuner='inclus')

    response = _host_client(client_for, room).put(offer_url(room), OFFER, format='json')

    assert response.status_code == 400
    assert not EvasionOfferModel.objects.exists()


def test_a_board_with_breakfast_needs_the_breakfast_included(client_for, make_hebergement, make_user):
    hotel = make_hebergement(host=make_user(role='hote'), type='chambre_hotel', petit_dejeuner='non')
    client = _host_client(client_for, hotel)

    response = client.put(offer_url(hotel), OFFER, format='json')
    assert response.data['fields']['board_type']['code'] == 'breakfast_must_be_included'
    room_only = {**OFFER, 'data': {**ANSWERS, 'board_type': 'room_only'}}
    assert client.put(offer_url(hotel), room_only, format='json').status_code == 200


def test_a_closed_or_unknown_zone_is_refused(client_for, hotel):
    client = _host_client(client_for, hotel)

    for zone in ('grand_lome', 'dakar', 'plateaux'):
        assert client.put(offer_url(hotel), {**OFFER, 'zone': zone}, format='json').status_code == 400, zone
    assert not EvasionOfferModel.objects.exists()


def test_a_draft_says_what_is_missing(client_for, hotel):
    client = _host_client(client_for, hotel)

    response = client.put(f'{OFFERS}{hotel.id}/drafts/seaside/', {'data': {'board_type': 'breakfast'}},
                          format='json')

    assert response.status_code == 200
    assert response.data['missing'] == ['beach_access_on_foot']
    client.put(offer_url(hotel), OFFER, format='json')
    assert not EvasionOfferDraftModel.objects.exists()


def test_a_document_stays_private(client_for, api_client, make_user, make_hebergement):
    from apps.evasion.models import EvasionCollectionModel, EvasionZoneOpeningModel

    EvasionCollectionModel.objects.filter(code='culture_traditions').update(state='active')
    EvasionZoneOpeningModel.objects.create(collection_id='culture_traditions', zone_id='aneho', is_open=True)
    inn = make_hebergement(host=make_user(role='hote'), type='auberge')
    client = _host_client(client_for, inn)
    letter = SimpleUploadedFile('lettre.pdf', b'%PDF-1.4 lettre', content_type='application/pdf')

    response = client.post(f'{OFFERS}{inn.id}/files/', {'collection': 'culture_traditions',
                                                       'field': 'village_letter', 'file': letter})

    assert response.status_code == 201 and response.data['kind'] == 'document'
    url = f'{OFFERS}{inn.id}/files/{response.data["id"]}/'
    document = client.get(url)
    assert document.status_code == 200
    assert document['Cache-Control'] == 'no-store'
    assert api_client.get(url).status_code == 401
    assert client_for(make_user(role='hote')).get(url).status_code == 404


def test_only_the_host_of_the_listing_can_write(client_for, api_client, make_user, hotel):
    other_host = client_for(make_user(role='hote'))

    assert other_host.put(offer_url(hotel), OFFER, format='json').status_code == 404
    assert other_host.delete(offer_url(hotel)).status_code == 404
    assert other_host.get(f'{OFFERS}{hotel.id}/proposals/').status_code == 404
    assert api_client.put(offer_url(hotel), OFFER, format='json').status_code == 401
    assert not EvasionOfferModel.objects.exists()


def test_host_takes_the_listing_out_of_the_collection(client_for, hotel, make_offer):
    make_offer(hotel)

    assert _host_client(client_for, hotel).delete(offer_url(hotel)).status_code == 204
    assert not EvasionOfferModel.objects.exists()


def test_host_sees_their_offer_before_publication(client_for, api_client, make_user, make_hebergement, make_offer):
    pending = make_hebergement(host=make_user(role='hote'), type='chambre_hotel', statut_verification='en_attente')
    make_offer(pending, status='verified')

    proposals = _host_client(client_for, pending).get(f'{OFFERS}{pending.id}/proposals/')
    assert [o['collection'] for o in proposals.data['offers']] == ['seaside']
    assert api_client.get(f'{OFFERS}{pending.id}/').data['results'] == []


def test_host_sees_the_removal_by_the_team_and_keeps_editing(client_for, hotel, make_offer):
    make_offer(hotel, removed_at=timezone.now(), removal_reason='Prestations non conformes')
    client = _host_client(client_for, hotel)

    [offer] = client.get(f'{OFFERS}{hotel.id}/proposals/').data['offers']
    assert offer['removal']['reason'] == 'Prestations non conformes'
    response = client.put(offer_url(hotel), OFFER, format='json')
    assert response.status_code == 200
    assert response.data['removal'] is not None  # still out until the team puts it back
    assert client.delete(offer_url(hotel)).status_code == 409  # deleting then saving would put it back
    assert EvasionOfferModel.objects.get(listing_id=hotel.id).removal_reason == 'Prestations non conformes'


def test_an_offer_in_the_collection_has_no_removal_for_its_host(client_for, hotel, make_offer):
    make_offer(hotel)

    [offer] = _host_client(client_for, hotel).get(f'{OFFERS}{hotel.id}/proposals/').data['offers']
    assert offer['removal'] is None
