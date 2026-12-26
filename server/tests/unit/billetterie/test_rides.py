"""Who gets what for a ride of 4 000 F, whose driver's share is 3 400 F (Kwa-Ba keeps 15 %)."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from apps.billetterie.domain import rides
from apps.billetterie.domain.entities import CANCELLED, PRIVATE, PUBLISHED, Event, Moment
from apps.billetterie.domain.exceptions import TransitionRefused
from apps.billetterie.domain.rides import OUTWARD, RENTAL, RETURN, TRANSFER, Ride, Settlement, settle

START = datetime(2027, 6, 12, 20, tzinfo=timezone.utc)
H = timedelta(hours=1)
JOURNEY = uuid.uuid4()


@pytest.mark.parametrize('cause, provider, hours, expected', [
    (rides.DONE, TRANSFER, -1, Settlement(0, 3400)),
    (rides.CLIENT_ABSENT, TRANSFER, -1, Settlement(0, 3400)),
    (rides.CLIENT_CANCELS, TRANSFER, 24, Settlement(4000, 0)),
    (rides.CLIENT_CANCELS, TRANSFER, 23, Settlement(0, 3400)),
    (rides.CLIENT_CANCELS, RENTAL, 48, Settlement(4000, 0)),
    (rides.CLIENT_CANCELS, RENTAL, 47, Settlement(2000, 1700)),
    (rides.CLIENT_CANCELS, RENTAL, 24, Settlement(2000, 1700)),
    (rides.CLIENT_CANCELS, RENTAL, 23, Settlement(0, 3400)),
    (rides.EVENT_CANCELLED, TRANSFER, 24, Settlement(4000, 0)),
    (rides.EVENT_CANCELLED, TRANSFER, 23, Settlement(4000, 3400, kwaba_cost=3400)),
    (rides.FORCE_MAJEURE, TRANSFER, 5, Settlement(4000, 0)),
    (rides.DRIVER_FAILS, TRANSFER, 5, Settlement(4000, 0)),
])
def test_each_case(cause, provider, hours, expected):
    assert settle(cause, provider, 4000, 3400, hours * H) == expected


@pytest.mark.parametrize('cause', rides.CAUSES)
@pytest.mark.parametrize('provider', rides.PROVIDERS)
@pytest.mark.parametrize('hours', [72, 30, 5, -1])
@pytest.mark.parametrize('price, share', [(4000, 3400), (3333, 2833), (0, 0)])
def test_the_money_always_balances(cause, provider, hours, price, share):
    result = settle(cause, provider, price, share, hours * H)
    assert price + result.kwaba_cost >= result.client_refund + result.driver_due
    assert 0 <= result.client_refund <= price


def test_impossible_entries_are_refused():
    for wrong in (('unknown', TRANSFER, 4000, 3400), (rides.DONE, 'taxi', 4000, 3400), (rides.DONE, TRANSFER, 1, 2)):
        with pytest.raises(ValueError):
            settle(*wrong, H)


def an_event(**fields) -> Event:
    return Event(**{'kind': PRIVATE, 'title': 'Soirée', 'status': PUBLISHED, 'id': uuid.uuid4(),
                    'moments': [Moment('Soirée', START, START + 6 * H, 'Lomé', 300)], **fields})


def ride(direction, starts_at, journey=JOURNEY) -> Ride:
    return Ride(event_id=uuid.uuid4(), journey_id=journey, direction=direction, provider=TRANSFER,
                booking_id=uuid.uuid4(), starts_at=starts_at, price=4000, driver_share=3400, id=uuid.uuid4())


@pytest.fixture
def both():
    return [ride(OUTWARD, START - H), ride(RETURN, START + 6 * H)]


def cancelled(both, now, **fields) -> Event:
    event = an_event(status=CANCELLED, **fields)
    rides.apply_cancellation(event, both, now, None)
    return event


def test_event_cancelled_before_the_outward_ride_settles_both(both):
    cancelled(both, START - 3 * H)

    assert [r.cause for r in both] == [rides.EVENT_CANCELLED] * 2
    assert [r.settlement.kwaba_cost for r in both] == [3400, 3400]
    assert not both[1].kept


def test_event_cancelled_in_force_majeure_costs_nothing_to_kwaba(both):
    cancelled(both, START - 3 * H, force_majeure=True)
    assert [r.settlement for r in both] == [Settlement(4000, 0)] * 2


def test_the_return_of_someone_on_site_is_kept(both):
    rides.report(an_event(), both[0], both, rides.DONE, START, None)
    event = cancelled(both, START + H)

    assert both[0].settlement == Settlement(0, 3400)
    assert both[1].kept and not both[1].is_settled
    # Brought home earlier than planned: an ordinary ride
    rides.report(event, both[1], both, rides.DONE, START + 2 * H, None)
    assert both[1].settlement == Settlement(0, 3400)


def test_a_kept_return_is_refunded_when_the_client_declines(both):
    rides.report(an_event(), both[0], both, rides.DONE, START, None)
    event = cancelled(both, START + H)
    with pytest.raises(TransitionRefused):
        rides.report(event, both[1], both, rides.CLIENT_CANCELS, START + H, None)
    rides.report(event, both[1], both, rides.DECLINED, START + H, None)

    assert both[1].settlement == Settlement(4000, 3400, kwaba_cost=3400)


def test_a_client_on_the_way_keeps_the_return_until_the_outward_ride_is_reported(both):
    now = START - H / 2
    event = cancelled(both, now)
    assert not both[0].is_settled and both[1].kept

    rides.report(event, both[0], both, rides.CLIENT_ABSENT, now, None)
    assert both[1].cause == rides.EVENT_CANCELLED and not both[1].kept


def test_someone_who_came_alone_keeps_the_return_once_the_event_started():
    alone = [ride(RETURN, START + 6 * H)]
    cancelled(alone, START + H)
    assert alone[0].kept


def test_the_rides_of_other_clients_do_not_mix(both):
    other = [ride(OUTWARD, START + 2 * H, uuid.uuid4())]
    rides.report(an_event(), both[0], both, rides.DONE, START - H / 2, None)
    cancelled([*both, *other], START - H / 2)
    assert both[1].kept and other[0].is_settled


def test_reports_out_of_order_are_refused(both):
    event, outward = an_event(), both[0]
    for what, now in ((rides.DONE, START - 2 * H), (rides.CLIENT_ABSENT, START - 2 * H),
                      (rides.CLIENT_CANCELS, START), (rides.DECLINED, START)):
        with pytest.raises(TransitionRefused):
            rides.report(event, outward, both, what, now, None)
    rides.report(event, outward, both, rides.DONE, START, None)
    with pytest.raises(TransitionRefused):
        rides.report(event, outward, both, rides.DRIVER_FAILS, START, None)
