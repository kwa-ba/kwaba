import pytest

from apps.agenda.models import AgendaModel, WeeklySlotModel

CITIES = '/api/v1/agenda/availability/cities/'
LISTING_CITIES = '/api/v1/agenda/cities/'


@pytest.fixture
def agent(make_user):
    return make_user(role='agent')


def test_adding_a_city_saves_it_without_the_week(agent, client_for, make_agenda):
    agenda = make_agenda(agent, cities=('Lomé',), weekdays=[0])
    response = client_for(agent).put(CITIES, {'cities': ['Lomé', ' Avépozo ', 'lome']}, format='json')
    assert response.status_code == 200
    assert response.data['cities'] == ['Lomé', 'Avépozo']
    assert AgendaModel.objects.get(pk=agenda.pk).cities == ['Lomé', 'Avépozo']
    # The weekly slots are untouched
    assert WeeklySlotModel.objects.filter(agenda=agenda).count() == 1


def test_cities_must_be_a_list(agent, client_for):
    assert client_for(agent).put(CITIES, {'cities': 'Lomé'}, format='json').status_code == 400


def test_agents_see_the_cities_typed_by_hosts(agent, client_for, make_hebergement):
    make_hebergement(city='Baguida', statut_verification='en_attente')
    make_hebergement(city='baguida ', statut_verification='en_attente')
    make_hebergement(city='Lomé')
    response = client_for(agent).get(LISTING_CITIES)
    assert response.status_code == 200
    assert response.data['cities'] == [{'name': 'Baguida', 'waiting': 2}, {'name': 'Lomé', 'waiting': 0}]


def test_only_agents(make_user, client_for):
    host = client_for(make_user(role='hote'))
    assert host.get(LISTING_CITIES).status_code == 403
    assert host.put(CITIES, {'cities': []}, format='json').status_code == 403
