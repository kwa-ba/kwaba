from datetime import timedelta

import pytest

from apps.agenda.infrastructure.container import agenda_service
from apps.agenda.models import AvailabilityExceptionModel

from .conftest import in_days

WEEK = '/api/v1/agenda/availability/week/{}/'


@pytest.fixture
def agent(make_user):
    return make_user(role='agent')


def next_monday():
    day = in_days(7)
    return day - timedelta(days=day.weekday())


def test_a_dated_week_shows_the_weekly_slots(agent, client_for, make_agenda):
    make_agenda(agent, weekdays=range(5))
    response = client_for(agent).get(WEEK.format(next_monday()))
    assert response.status_code == 200
    days = response.data['days']
    assert [d['day'] for d in days] == [str(next_monday() + timedelta(days=i)) for i in range(7)]
    assert days[0]['slots'] == [{'start': '08:00', 'end': '18:00'}]
    assert days[5]['slots'] == [] and days[5]['custom'] is False


def test_the_agent_sets_the_slots_of_some_days(agent, client_for, make_agenda):
    agenda = make_agenda(agent, weekdays=range(5))
    monday = next_monday()
    saturday, tuesday = monday + timedelta(days=5), monday + timedelta(days=1)
    response = client_for(agent).put(WEEK.format(monday), {'days': {
        str(saturday): [{'start': '09:00', 'end': '12:00'}],
        str(tuesday): [],
    }}, format='json')
    assert response.status_code == 200
    days = {d['day']: d for d in response.data['days']}
    assert days[str(saturday)]['slots'] == [{'start': '09:00', 'end': '12:00'}]
    assert days[str(saturday)]['custom'] is True
    assert days[str(tuesday)]['slots'] == []
    # Hosts see these slots, nothing else changed in how they are computed
    starts = agenda_service().free_slots('Lomé', 1, agent_id=agent.pk)
    assert any(s.date() == saturday for s in starts)
    assert not any(s.date() == tuesday for s in starts)
    assert AvailabilityExceptionModel.objects.filter(agenda=agenda).count() == 3


def test_back_to_the_weekly_slots_removes_the_exceptions(agent, client_for, make_agenda):
    agenda = make_agenda(agent, weekdays=range(5))
    monday = next_monday()
    url = WEEK.format(monday)
    client_for(agent).put(url, {'days': {str(monday): [{'start': '10:00', 'end': '11:00'}]}}, format='json')
    client_for(agent).put(url, {'days': {str(monday): [{'start': '08:00', 'end': '18:00'}]}}, format='json')
    assert not AvailabilityExceptionModel.objects.filter(agenda=agenda).exists()


def test_invalid_weeks_are_refused(agent, client_for, make_agenda):
    make_agenda(agent)
    client = client_for(agent)
    monday = next_monday()
    assert client.get(WEEK.format(monday + timedelta(days=1))).status_code == 400
    assert client.get(WEEK.format('soon')).status_code == 400
    outside = {'days': {str(monday + timedelta(days=7)): []}}
    assert client.put(WEEK.format(monday), outside, format='json').status_code == 400
    reversed_slot = {'days': {str(monday): [{'start': '12:00', 'end': '09:00'}]}}
    assert client.put(WEEK.format(monday), reversed_slot, format='json').status_code == 400
    last_week = monday - timedelta(days=14)
    assert client.put(WEEK.format(last_week), {'days': {str(last_week): []}}, format='json').status_code == 400


def test_only_agents(make_user, client_for):
    assert client_for(make_user(role='hote')).get(WEEK.format(next_monday())).status_code == 403
