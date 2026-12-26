"""ADR-075: guests of a private event."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from apps.billetterie.domain import guests
from apps.billetterie.domain.entities import PRIVATE, PUBLISHED, Event, Moment
from apps.billetterie.domain.exceptions import EventRefused, TransitionRefused
from apps.billetterie.domain.guests import HOST, ONLINE, TEAM, Household

START = datetime(2027, 6, 12, 10, tzinfo=UTC)
NOW = datetime(2027, 4, 1, tzinfo=UTC)
TOWN_HALL, RECEPTION = uuid.uuid4(), uuid.uuid4()


def make_event(**values) -> Event:
    return Event(id=uuid.uuid4(), kind=PRIVATE, title='Mariage', status=PUBLISHED, created_at=NOW - timedelta(days=30), moments=[
        Moment('Mairie', START, START + timedelta(hours=1), 'Lomé', 50, entry_control=False, id=TOWN_HALL),
        Moment('Réception', START + timedelta(hours=6), START + timedelta(hours=14), 'Lomé', 10, reserve=2, id=RECEPTION),
    ], **values)


def household(places=4, moments=(TOWN_HALL, RECEPTION), **values) -> Household:
    return Household(event_id=uuid.uuid4(), id=uuid.uuid4(), name='Famille Mensah', places=places, moment_ids=list(moments),
                     **values)


@pytest.mark.parametrize(('given', 'read'), [
    ('90 12 34 56', '+22890123456'), ('228 90123456', '+22890123456'), ('0033 6 12 34 56 78', '+33612345678'),
    ('+33 (6) 12.34.56.78', '+33612345678'), ('0612345678', ''), ('1234', ''), ('', '')])
def test_phone_numbers_as_families_write_them(given, read):
    assert guests.phone(given) == read


def test_places_are_kept_until_the_answer_then_counted_for_those_who_come():
    event, mensah = make_event(), household()
    assert (mensah.held(TOWN_HALL), mensah.held(RECEPTION)) == (4, 4)
    guests.answer(mensah, event, [RECEPTION], 3, 2, ONLINE, NOW)
    assert (mensah.held(TOWN_HALL), mensah.held(RECEPTION)) == (0, 3)
    total = guests.count(event.moments[1], [mensah, household(2)])
    assert vars(total) == {'given': 5, 'confirmed': 3, 'children': 2, 'waiting': 2, 'waiting_households': 1, 'freed': 1}


def test_never_more_people_than_places():
    for people, children in ((5, 0), (0, 0), (2, 3)):
        with pytest.raises(EventRefused):
            guests.answer(household(), make_event(), [RECEPTION], people, children, ONLINE, NOW)
    only_town_hall = household(moments=[TOWN_HALL])
    with pytest.raises(EventRefused):
        guests.answer(only_town_hall, make_event(), [RECEPTION], 1, 0, ONLINE, NOW)


def test_the_capacity_leaves_the_reserve_out():
    guests.check_capacity(make_event(), [household(4), household(4)])
    with pytest.raises(EventRefused) as refusal:
        guests.check_capacity(make_event(), [household(4), household(5)])
    assert refusal.value.errors == {'places': ['Réception : 9 places données pour 8 disponibles.']}


def test_after_the_deadline_only_the_team_or_the_host_answers():
    event = make_event()
    assert guests.answers_until(event) == START - timedelta(days=21)
    late = START - timedelta(days=5)
    with pytest.raises(TransitionRefused):
        guests.answer(household(), event, [], 0, 0, ONLINE, late)
    for how in (TEAM, HOST):
        guests.answer(household(), event, [], 0, 0, how, late)
    # Created two weeks before: the guests still have time
    assert guests.answers_until(make_event_late()) == START - timedelta(days=1)


def make_event_late() -> Event:
    event = make_event()
    event.created_at = START - timedelta(days=14)
    return event


def test_one_pass_by_checked_moment_for_the_confirmed_places():
    event, mensah = make_event(), household()
    guests.answer(mensah, event, [TOWN_HALL, RECEPTION], 3, 0, ONLINE, NOW)
    [found] = guests.update_passes(mensah, event, [])
    assert (found.moment_id, found.places, found.holder, found.cancelled) == (RECEPTION, 3, 'Famille Mensah', False)
    code = found.code
    guests.answer(mensah, event, [], 0, 0, ONLINE, NOW)
    [found] = guests.update_passes(mensah, event, [found])
    assert found.cancelled
    guests.answer(mensah, event, [RECEPTION], 4, 0, ONLINE, NOW)
    [found] = guests.update_passes(mensah, event, [found])
    assert (found.code, found.places, found.cancelled) == (code, 4, False)
    found.entered = 3
    guests.answer(mensah, event, [RECEPTION], 2, 0, TEAM, NOW)
    with pytest.raises(TransitionRefused):
        guests.update_passes(mensah, event, [found])


def test_a_household_cannot_get_fewer_places_than_it_confirmed():
    event, mensah = make_event(), household()
    guests.answer(mensah, event, [RECEPTION], 4, 0, ONLINE, NOW)
    mensah.places = 3
    with pytest.raises(EventRefused) as refusal:
        guests.check(mensah, event)
    assert 'places' in refusal.value.errors


def test_taking_the_only_accepted_moment_away_leaves_nobody():
    event, mensah = make_event(), household()
    guests.answer(mensah, event, [RECEPTION], 4, 1, ONLINE, NOW)
    mensah.moment_ids = [TOWN_HALL]
    guests.check(mensah, event)
    assert (mensah.coming, mensah.people, mensah.children) == ([], 0, 0)
