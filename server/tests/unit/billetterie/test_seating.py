import uuid
from datetime import UTC, datetime, timedelta

import pytest

from apps.billetterie.domain import seating
from apps.billetterie.domain.entities import Event, Moment
from apps.billetterie.domain.exceptions import EventRefused
from apps.billetterie.domain.guests import Household
from apps.billetterie.domain.seating import Table

START = datetime(2027, 7, 10, 18, tzinfo=UTC)


def moment(name='Réception', hours=0, entry_control=True):
    start = START + timedelta(hours=hours)
    return Moment(name=name, starts_at=start, ends_at=start + timedelta(hours=4), place='Lomé', capacity=100, reserve=5,
                  entry_control=entry_control, id=uuid.uuid4())


def table(number, seats=10):
    return Table(number=number, seats=seats, x=10, y=10, id=uuid.uuid4())


def home(name, people, where, **values):
    return Household(event_id=uuid.uuid4(), name=name, places=people, moment_ids=[where.id], coming=[where.id], people=people,
                     id=uuid.uuid4(), **values)


def test_the_tables_are_those_of_the_reception_not_of_the_town_hall():
    town_hall, reception = moment('Mairie', -6, entry_control=False), moment()
    assert seating.seated_moment(Event(kind='private', title='M', moments=[reception, town_hall])) is reception


def test_a_household_is_never_split_and_a_table_never_filled_beyond_its_seats():
    m = moment()
    tables = [table(1), table(2, 4)]
    big, four, six, lone = home('Big', 11, m), home('Four', 4, m), home('Six', 6, m), home('Lone', 1, m)
    chosen = seating.propose(tables, [lone, four, big, six], m)
    assert big.id not in chosen
    # Six and four fill the first table exactly
    assert chosen == {six.id: tables[0].id, four.id: tables[0].id, lone.id: tables[1].id}


def test_those_already_placed_count_and_only_the_confirmed_are_proposed():
    m = moment()
    only = table(1)
    seated = home('Seated', 7, m, table_id=only.id)
    silent = Household(event_id=uuid.uuid4(), name='Silent', places=2, moment_ids=[m.id], id=uuid.uuid4())
    honour = home('Chief', 2, m, honour=True)
    four, three = home('Four', 4, m), home('Three', 3, m)
    assert seating.propose([only], [seated, silent, honour, four, three], m) == {three.id: only.id}


@pytest.mark.parametrize('tables,zones', [
    ([table(1), table(1)], []), ([table(0)], []), ([table(1, 0)], []), ([table(1, 31)], []),
    ([], [{'name': ' ', 'x': 1, 'y': 1}]), ([], [{'name': 'Z', 'x': 1, 'y': 1}] * 9)])
def test_a_plan_that_cannot_be_kept(tables, zones):
    with pytest.raises(EventRefused):
        seating.check_plan(tables, zones)
