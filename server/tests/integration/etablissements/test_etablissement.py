"""The holder creates their establishment space; nobody else sees it (ADR-051)."""
from .conftest import BASE, url


def test_hidden_module_answers_404(settings, client_for, titulaire, hotel):
    settings.MODULES = {**settings.MODULES, 'etablissements': False}

    assert client_for(titulaire).get(BASE).status_code == 404
    assert client_for(titulaire).post(BASE, {'nom': 'Hôtel'}, format='json').status_code == 404


def test_a_hotel_host_creates_their_space(client_for, titulaire, hotel):
    client = client_for(titulaire)
    assert client.get(BASE).data == {'results': [], 'peut_creer': True}

    cree = client.post(BASE, {'nom': '  Hôtel du Lac  '}, format='json')

    assert cree.status_code == 201
    assert cree.data['nom'] == 'Hôtel du Lac'
    assert cree.data['role'] == 'titulaire'
    assert 'equipe_gerer' in cree.data['capacites']
    assert [a['nom'] for a in cree.data['annonces']] == ['Hôtel du Lac']
    assert cree.data['annonces'][0]['types'][0]['quantite'] == 5
    assert client.get(BASE).data == {'results': [{'id': cree.data['id'], 'nom': 'Hôtel du Lac', 'role': 'titulaire'}],
                                     'peut_creer': False}
    assert client.post(BASE, {'nom': 'Autre'}, format='json').status_code == 409


def test_only_hotels_residences_and_hostels(client_for, make_user, make_hebergement):
    hote = make_user(role='hote')
    make_hebergement(host=hote, type='maison_entiere')
    voyageur = make_user()

    assert client_for(hote).get(BASE).data['peut_creer'] is False
    refus = client_for(hote).post(BASE, {'nom': 'Ma villa'}, format='json')
    assert refus.status_code == 403
    assert refus.data['code'] == 'not_eligible'
    assert client_for(voyageur).post(BASE, {'nom': 'X'}, format='json').status_code == 403


def test_a_name_is_required(client_for, titulaire, hotel):
    assert client_for(titulaire).post(BASE, {'nom': ' '}, format='json').status_code == 400
    assert client_for(titulaire).post(BASE, {'nom': 'x' * 121}, format='json').status_code == 400


def test_a_stranger_does_not_see_it(client_for, make_user, etablissement):
    inconnu = client_for(make_user(role='hote'))

    assert inconnu.get(url(etablissement['id'])).status_code == 404
    assert inconnu.get(url(etablissement['id'], 'tableau/')).status_code == 404
    assert inconnu.get(BASE).data['results'] == []


def test_only_the_holder_renames_it(client_for, titulaire, etablissement, membre):
    gerant = membre('gerant')

    assert client_for(gerant).patch(url(etablissement['id']), {'nom': 'Lac Resort'}, format='json').status_code == 403
    renomme = client_for(titulaire).patch(url(etablissement['id']), {'nom': 'Lac Resort'}, format='json')
    assert renomme.status_code == 200
    assert renomme.data['nom'] == 'Lac Resort'


def test_other_hosts_listings_are_not_part_of_it(client_for, make_user, make_hebergement, etablissement, titulaire):
    make_hebergement(host=make_user(role='hote'), name='Hôtel voisin', type='chambre_hotel')
    make_hebergement(host=titulaire, name='Villa du titulaire', type='maison_entiere')

    annonces = client_for(titulaire).get(url(etablissement['id'])).data['annonces']

    assert [a['nom'] for a in annonces] == ['Hôtel du Lac']
