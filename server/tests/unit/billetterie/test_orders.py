import uuid
from datetime import timedelta

import pytest

from apps.billetterie.domain import orders
from apps.billetterie.domain.entities import CANCELLED, PRIVATE, PUBLIC, PUBLISHED, Category
from apps.billetterie.domain.exceptions import OrderRefused

from .test_rules import NOW, event, moment

VIP = uuid.uuid4()
MINUTE = timedelta(minutes=1)


def concert(**fields):
    category = Category('VIP', 15000, 10, max_per_order=4, id=VIP)
    return event(**{'kind': PUBLIC, 'status': PUBLISHED, 'moments': [moment(categories=[category])], 'id': uuid.uuid4(),
                    **fields})


def an_order(quantity=2, taken=0):
    return orders.open_order(concert(), VIP, quantity, taken, NOW)


def test_the_places_are_held_for_15_minutes_at_the_price_of_the_day():
    order = an_order()
    assert (order.total, order.unit_price) == (30000, 15000)
    assert order.holds(NOW + 15 * MINUTE - timedelta(seconds=1))
    assert not order.holds(NOW + 15 * MINUTE)
    assert order.token != an_order().token and len(order.token) > 40


@pytest.mark.parametrize('quantity, taken, code, available', [
    (5, 0, 'too_many', 4), (0, 0, 'too_many', 4), (-1, 0, 'too_many', 4), (2, 9, 'sold_out', 1), (1, 10, 'sold_out', 0),
    (1, 12, 'sold_out', 0)])
def test_never_more_than_what_is_left(quantity, taken, code, available):
    with pytest.raises(OrderRefused) as refusal:
        an_order(quantity, taken)
    assert (refusal.value.code, refusal.value.details) == (code, {'available': available})


@pytest.mark.parametrize('fields', [{'kind': PRIVATE}, {'status': 'draft'}, {'status': CANCELLED}])
def test_nothing_is_sold_for_an_event_not_open(fields):
    with pytest.raises(OrderRefused, match='closed'):
        orders.open_order(concert(**fields), VIP, 1, 0, NOW)


def test_nothing_is_sold_once_over_nor_for_an_unknown_category():
    with pytest.raises(OrderRefused, match='closed'):
        orders.open_order(concert(), VIP, 1, 0, NOW + timedelta(days=31))
    with pytest.raises(OrderRefused, match='closed'):
        orders.open_order(concert(), uuid.uuid4(), 1, 0, NOW)


def test_the_details_are_cleaned_and_never_extend_the_hold():
    order = an_order()
    orders.set_details(order, '  Ama   Koffi ', '+228 90 12 34 56', ' Ama@Exemple.com ', NOW + MINUTE)
    assert (order.name, order.phone, order.email) == ('Ama Koffi', '+22890123456', 'ama@exemple.com')
    assert order.expires_at == NOW + 15 * MINUTE and order.has_details


def test_wrong_details_are_named():
    order = an_order()
    with pytest.raises(OrderRefused) as refusal:
        orders.set_details(order, 'A', '90123456', 'ama@exemple', NOW)
    assert refusal.value.details == {'fields': ['name', 'phone', 'email']}
    assert not order.name
    with pytest.raises(OrderRefused, match='expired'):
        orders.set_details(order, 'Ama', '+22890123456', 'a@b.co', NOW + 15 * MINUTE)


@pytest.mark.parametrize('after, taken, status', [
    (MINUTE, 8, 'paid'), (20 * MINUTE, 8, 'paid'), (20 * MINUTE, 9, 'refund_due'), (timedelta(days=31), 0, 'refund_due')])
def test_a_late_payment_is_accepted_only_if_the_places_are_still_there(after, taken, status):
    order = an_order()
    orders.confirm(order, concert(), taken, 'ref-1', NOW + after)
    assert (order.status, order.payment_reference) == (status, 'ref-1')
    orders.confirm(order, concert(), 0, 'ref-2', NOW + after)
    assert (order.status, order.payment_reference) == (status, 'ref-1')


def test_the_cancelled_event_refunds_the_paid_and_releases_the_others():
    paid, pending = an_order(), an_order()
    orders.confirm(paid, concert(), 0, 'ref', NOW)
    for order in (paid, pending):
        orders.cancel_with_event(order)
    assert (paid.status, pending.status) == ('refund_due', 'released')


def test_paid_places_are_not_released():
    order = an_order()
    orders.confirm(order, concert(), 0, 'ref', NOW)
    orders.release(order)
    assert order.status == 'paid'
    with pytest.raises(OrderRefused, match='already_paid'):
        orders.set_details(order, 'Ama', '+22890123456', 'a@b.co', NOW)
