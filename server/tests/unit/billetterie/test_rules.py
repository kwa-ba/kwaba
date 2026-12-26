from datetime import datetime, timedelta, timezone

import pytest

from apps.billetterie.domain import rules
from apps.billetterie.domain.entities import CANCELLED, DRAFT, PRIVATE, PUBLISHED, Event, Moment
from apps.billetterie.domain.exceptions import EventRefused, TransitionRefused

NOW = datetime(2027, 5, 1, 12, tzinfo=timezone.utc)


def moment(**fields) -> Moment:
    start = NOW + timedelta(days=30)
    return Moment(**{'name': 'Réception', 'starts_at': start, 'ends_at': start + timedelta(hours=6), 'place': 'Lomé',
                     'capacity': 300, 'reserve': 15, **fields})


def event(**fields) -> Event:
    return Event(**{'kind': PRIVATE, 'title': 'Mariage', 'moments': [moment()], **fields})


def test_the_reserve_is_never_sold_nor_given():
    assert moment().available == 285


def test_a_complete_event_is_accepted_and_a_draft_may_have_no_moment():
    rules.check(event())
    rules.check(event(moments=[]))


@pytest.mark.parametrize('fields, wrong', [
    ({'kind': 'secret'}, 'kind'),
    ({'title': 'ab'}, 'title'),
    ({'description': 'a' * 5001}, 'description'),
    ({'moments': [moment(capacity=0, reserve=0)]}, 'moments'),
    ({'moments': [moment(reserve=300)]}, 'moments'),
    ({'moments': [moment(reserve=-1)]}, 'moments'),
    ({'moments': [moment(ends_at=NOW)]}, 'moments'),
    ({'moments': [moment(name='')]}, 'moments'),
    ({'moments': [moment()] * 11}, 'moments'),
])
def test_wrong_entries_are_refused(fields, wrong):
    with pytest.raises(EventRefused) as refusal:
        rules.check(event(**fields))
    assert set(refusal.value.errors) == {wrong}


def test_only_a_draft_with_moments_to_come_is_published():
    ready = event()
    rules.publish(ready, NOW)
    assert ready.status == PUBLISHED

    with pytest.raises(TransitionRefused):
        rules.publish(ready, NOW)
    with pytest.raises(EventRefused):
        rules.publish(event(moments=[]), NOW)
    with pytest.raises(EventRefused):
        rules.publish(event(), NOW + timedelta(days=30))


def test_an_event_is_cancelled_once_and_not_after_its_end():
    cancelled = event(status=PUBLISHED)
    rules.cancel(cancelled, 'Salle fermée', NOW)
    assert (cancelled.status, cancelled.cancelled_at, cancelled.cancellation_reason) == (CANCELLED, NOW, 'Salle fermée')

    with pytest.raises(TransitionRefused):
        rules.cancel(cancelled, 'Encore', NOW)
    with pytest.raises(TransitionRefused):
        rules.cancel(event(status=DRAFT), 'Trop tard', NOW + timedelta(days=31))
