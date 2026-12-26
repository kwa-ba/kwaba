import pytest

from apps.billetterie.domain import rules
from apps.billetterie.domain.entities import PUBLIC, PUBLISHED, Category
from apps.billetterie.domain.exceptions import EventRefused

from .test_rules import NOW, event, moment


def category(**fields) -> Category:
    return Category(**{'name': 'Standard', 'price': 5000, 'quantity': 100, **fields})


def concert(*categories):
    # 300 places, 15 of them in reserve
    return event(kind=PUBLIC, title='Concert', moments=[moment(categories=list(categories))])


def test_the_categories_may_fill_the_places_but_never_the_reserve():
    rules.check(concert(category(quantity=205), category(name='Salon', price=150_000, quantity=10, places=8)))
    with pytest.raises(EventRefused, match='286 places en vente pour 285'):
        rules.check(concert(category(quantity=206), category(name='Salon', price=150_000, quantity=10, places=8)))


@pytest.mark.parametrize('fields', [
    {'name': ''}, {'name': 'a' * 25}, {'price': 199}, {'price': -1}, {'quantity': 0}, {'places': 0}, {'places': 51},
    {'max_per_order': 0}, {'perks': ['ok'] * 7}, {'perks': ['a' * 41]},
])
def test_wrong_categories_are_refused(fields):
    with pytest.raises(EventRefused):
        rules.check(concert(category(**fields)))


def test_a_ticket_may_be_free_and_two_categories_never_share_a_name():
    rules.check(concert(category(price=0)))
    with pytest.raises(EventRefused, match='même nom'):
        rules.check(concert(category(name='VIP', quantity=10), category(name='vip', quantity=10)))


def test_a_private_event_sells_nothing():
    with pytest.raises(EventRefused, match='privé'):
        rules.check(event(moments=[moment(categories=[category()])]))


def test_a_public_event_needs_a_category_to_be_published():
    with pytest.raises(EventRefused):
        rules.publish(concert(), NOW)
    ready = concert(category())
    rules.publish(ready, NOW)
    assert ready.status == PUBLISHED
