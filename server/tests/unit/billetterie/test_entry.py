import uuid
from datetime import timedelta

import pytest

from apps.billetterie.domain import entry
from apps.billetterie.domain.entities import CANCELLED, PUBLIC, PUBLISHED
from apps.billetterie.domain.entry import Device, Pass
from apps.billetterie.domain.exceptions import EntryRefused

from .test_rules import NOW, event, moment

EVENT, MOMENT = uuid.uuid4(), uuid.uuid4()
START = NOW + timedelta(days=30)


def a_pass(**fields) -> Pass:
    return Pass(**{'event_id': EVENT, 'moment_id': MOMENT, 'label': 'VIP', 'holder': 'Ama Koffi', 'places': 1, **fields})


@pytest.mark.parametrize('found, result', [
    (None, 'unknown'),
    (a_pass(event_id=uuid.uuid4()), 'unknown'),
    (a_pass(cancelled=True), 'cancelled'),
    (a_pass(cancelled=True, entered=1), 'cancelled'),
    (a_pass(moment_id=uuid.uuid4()), 'other_moment'),
    (a_pass(entered=1), 'used'),
    (a_pass(), 'entered'),
    (a_pass(places=8), 'choose'),
    (a_pass(places=8, entered=7), 'choose'),
    (a_pass(places=8, entered=8), 'used'),
])
def test_what_the_reception_sees(found, result):
    assert entry.read(found, EVENT, MOMENT) == result


def test_the_code_the_link_and_the_number_say_nothing_of_each_other():
    ticket = a_pass()
    assert ticket.code != ticket.token and ticket.number.startswith('KB-') and len(ticket.number) == 11
    assert ticket.number[3:] not in ticket.code


@pytest.mark.parametrize('count', [0, -1, 4])
def test_never_more_people_than_places(count):
    with pytest.raises(EntryRefused) as refusal:
        entry.check_count(a_pass(places=8, entered=5), count)
    assert refusal.value.details == {'left': 3}


@pytest.mark.parametrize('now, is_open', [
    (START - timedelta(hours=25), False), (START - timedelta(hours=24), True),
    (START + timedelta(hours=18), True), (START + timedelta(hours=19), False)])
def test_the_entrance_opens_around_the_event_only(now, is_open):
    concert = event(kind=PUBLIC, status=PUBLISHED)
    if is_open:
        entry.check_open(concert, now)
    else:
        with pytest.raises(EntryRefused, match='closed'):
            entry.check_open(concert, now)


def test_a_cancelled_event_has_no_entrance():
    with pytest.raises(EntryRefused, match='closed'):
        entry.check_open(event(status=CANCELLED), START)


@pytest.mark.parametrize('status', ['waiting', 'revoked'])
def test_a_phone_not_accepted_reads_nothing(status):
    with pytest.raises(EntryRefused, match='not_authorized'):
        entry.check_device(Device(event_id=EVENT, person='Efua', status=status))


def test_an_exception_never_goes_beyond_the_reserve():
    reception = moment(reserve=5)
    entry.check_exception(reception, 3, 2, 'Kokou Agbeko', 'Oublié')
    with pytest.raises(EntryRefused) as refusal:
        entry.check_exception(reception, 3, 3, 'Kokou Agbeko', 'Oublié')
    assert (refusal.value.code, refusal.value.details) == ('no_reserve', {'left': 2})
    with pytest.raises(EntryRefused):
        entry.check_exception(reception, 0, 1, 'K', '')
