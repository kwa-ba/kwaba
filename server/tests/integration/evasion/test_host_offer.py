from django.utils import timezone

from apps.evasion.models import EvasionOfferModel

from .conftest import offer_url

OFFER = {
    'coastal_zone': 'aneho', 'view': 'sea', 'board_type': 'all_inclusive',
    'inclusions': ['pool_access', 'beach_shuttle', 'pool_access'],
    'supervised_beach': False, 'swimming_rules': '  Baignade interdite après 18 h.  ',
}


def _host_client(client_for, listing):
    from apps.users.api import compte

    return client_for(compte(listing.host_id))


def test_host_saves_the_offer_of_their_hotel(client_for, hotel):
    response = _host_client(client_for, hotel).put(offer_url(hotel), OFFER, format='json')

    assert response.status_code == 200
    assert response.data['inclusions'] == ['pool_access', 'beach_shuttle']
    assert response.data['swimming_rules'] == 'Baignade interdite après 18 h.'
    assert EvasionOfferModel.objects.get(listing_id=hotel.id).board_type == 'all_inclusive'


def test_a_second_save_replaces_the_whole_block(client_for, hotel):
    client = _host_client(client_for, hotel)
    client.put(offer_url(hotel), OFFER, format='json')

    response = client.put(offer_url(hotel), {'coastal_zone': 'baguida', 'board_type': 'full_board'}, format='json')

    assert response.status_code == 200
    offer = EvasionOfferModel.objects.get(listing_id=hotel.id)
    assert (offer.coastal_zone, offer.view, offer.inclusions, offer.supervised_beach) == ('baguida', '', [], None)


def test_serviced_residence_is_eligible(client_for, make_hebergement, make_user):
    residence = make_hebergement(host=make_user(role='hote'), type='residence', petit_dejeuner='inclus')

    assert _host_client(client_for, residence).put(offer_url(residence), OFFER, format='json').status_code == 200


def test_a_villa_cannot_have_an_offer(client_for, make_hebergement, make_user):
    villa = make_hebergement(host=make_user(role='hote'), type='villa', petit_dejeuner='inclus')

    response = _host_client(client_for, villa).put(offer_url(villa), OFFER, format='json')

    assert response.status_code == 400
    assert not EvasionOfferModel.objects.exists()


def test_a_board_with_breakfast_needs_the_breakfast_included(client_for, make_hebergement, make_user):
    hotel = make_hebergement(host=make_user(role='hote'), type='chambre_hotel', petit_dejeuner='non')
    client = _host_client(client_for, hotel)

    assert client.put(offer_url(hotel), OFFER, format='json').status_code == 400
    room_only = {**OFFER, 'board_type': 'room_only'}
    assert client.put(offer_url(hotel), room_only, format='json').status_code == 200


def test_unknown_values_are_refused(client_for, hotel):
    client = _host_client(client_for, hotel)

    for invalid in ({'inclusions': ['casino']}, {'coastal_zone': 'grand_lome'}, {'coastal_zone': 'dakar'},
                    {'board_type': 'buffet'}, {'view': 'mountain'}):
        response = client.put(offer_url(hotel), {**OFFER, **invalid}, format='json')
        assert response.status_code == 400, invalid
    assert not EvasionOfferModel.objects.exists()


def test_only_the_host_of_the_listing_can_write(client_for, api_client, make_user, hotel):
    other_host = client_for(make_user(role='hote'))

    assert other_host.put(offer_url(hotel), OFFER, format='json').status_code == 404
    assert other_host.delete(offer_url(hotel)).status_code == 404
    assert api_client.put(offer_url(hotel), OFFER, format='json').status_code == 401
    assert not EvasionOfferModel.objects.exists()


def test_host_takes_the_listing_out_of_the_collection(client_for, hotel, make_offer):
    make_offer(hotel)

    assert _host_client(client_for, hotel).delete(offer_url(hotel)).status_code == 204
    assert not EvasionOfferModel.objects.exists()


def test_host_sees_their_offer_before_publication(client_for, api_client, make_user, make_hebergement, make_offer):
    pending = make_hebergement(host=make_user(role='hote'), type='chambre_hotel', statut_verification='en_attente')
    make_offer(pending)

    assert _host_client(client_for, pending).get(offer_url(pending)).status_code == 200
    assert api_client.get(offer_url(pending)).status_code == 404


def test_host_sees_the_removal_by_the_team_and_keeps_editing(client_for, hotel, make_offer):
    make_offer(hotel, removed_at=timezone.now(), removal_reason='Prestations non conformes')
    client = _host_client(client_for, hotel)

    assert client.get(offer_url(hotel)).data['removal']['reason'] == 'Prestations non conformes'
    response = client.put(offer_url(hotel), OFFER, format='json')
    assert response.status_code == 200
    assert response.data['removal'] is not None  # still out until the team puts it back
    assert client.delete(offer_url(hotel)).status_code == 409  # deleting then saving would put it back
    assert EvasionOfferModel.objects.get(listing_id=hotel.id).removal_reason == 'Prestations non conformes'


def test_an_offer_in_the_collection_has_no_removal_for_its_host(client_for, hotel, make_offer):
    make_offer(hotel)

    assert _host_client(client_for, hotel).get(offer_url(hotel)).data['removal'] is None
