"""ADR-063: the collections a host is invited to join, while creating a listing and from their space."""
from apps.users.api import compte

INVITATION = '/api/v1/evasion/invitation/'
HOST_INVITATIONS = '/api/v1/evasion/invitations/'


def test_a_villa_in_aneho_is_invited_to_bord_de_mer(client_for, make_user):
    response = client_for(make_user(role='hote')).get(INVITATION, {'type': 'villa', 'city': 'Aného', 'place': 'Zébé'})

    assert response.status_code == 200
    assert response.data['zone'] == 'aneho'
    [seaside] = response.data['collections']
    assert seaside['code'] == 'seaside' and seaside['name'] and seaside['tagline']


def test_a_city_outside_every_zone_is_not_invited(client_for, make_user):
    response = client_for(make_user(role='hote')).get(INVITATION, {'type': 'villa', 'city': 'Nowhere'})

    assert response.data == {'zone': None, 'collections': []}


def test_an_anonymous_visitor_is_refused(api_client):
    assert api_client.get(INVITATION, {'type': 'villa', 'city': 'Aného'}).status_code in (401, 403)


def test_the_host_reads_the_invitations_of_their_listings(client_for, make_hebergement, make_user, make_offer):
    host = make_user(role='hote')
    villa = make_hebergement(host=host, type='villa', city='Aného')
    joined = make_hebergement(host=host, type='chambre_hotel', city='Aného')
    make_hebergement(host=host, type='villa', city='Kara')
    make_hebergement(type='villa', city='Aného')  # another host
    make_offer(joined)

    response = client_for(host).get(HOST_INVITATIONS)

    assert response.status_code == 200
    assert {listing: [c['code'] for c in found] for listing, found in response.data['results'].items()} == {
        str(villa.id): ['seaside']}


def test_hidden_module_invites_nobody(client_for, make_hebergement, evasion_off):
    villa = make_hebergement(type='villa', city='Aného')
    host = client_for(compte(villa.host_id))

    assert host.get(INVITATION, {'type': 'villa', 'city': 'Aného'}).status_code == 404
    assert host.get(HOST_INVITATIONS).status_code == 404
