"""ADR-071: orders without an account, their places held for 15 minutes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.infrastructure.container import event_service, order_service
from apps.billetterie.models import EventModel, EventMomentModel, OrderModel, TicketCategoryModel

EVENTS, ORDERS = '/api/v1/billetterie/events/', '/api/v1/billetterie/orders/'
DETAILS = {'name': 'Ama Koffi', 'phone': '+22890123456', 'email': 'ama@exemple.com'}


def make_category(quantity=3):
    start = timezone.now() + timedelta(days=10)
    event = EventModel.objects.create(kind='public', title='Soirée', status='published')
    moment = EventMomentModel.objects.create(event=event, name='Soirée', starts_at=start, place='Lomé', capacity=300,
                                             ends_at=start + timedelta(hours=6))
    return TicketCategoryModel.objects.create(moment=moment, name='VIP', price=15000, quantity=quantity, max_per_order=2)


@pytest.fixture
def category(db):
    return make_category()


def order(category, quantity=1):
    return APIClient().post(ORDERS, {'category_id': str(category.pk), 'quantity': quantity}, format='json')


def shown(category) -> int:
    event = APIClient().get(f'{EVENTS}{category.moment.event_id}/').data
    return event['moments'][0]['categories'][0]['max_per_order']


def test_the_places_leave_the_sale_then_come_back(category):
    assert shown(category) == 2
    first = order(category, 2)
    assert first.status_code == 201
    assert (first.data['total'], first.data['status']) == (30000, 'pending')
    assert 890 <= first.data['seconds_left'] <= 900
    assert shown(category) == 1

    refused = order(category, 2)
    assert (refused.status_code, refused.data) == (409, {'code': 'sold_out', 'available': 1})

    OrderModel.objects.update(expires_at=timezone.now())
    assert shown(category) == 2
    assert order(category, 2).status_code == 201
    late = APIClient().get(f"{ORDERS}{first.data['token']}/").data
    assert (late['status'], late['seconds_left']) == ('expired', 0)


def test_the_buyer_gives_the_details_or_the_places_back(category):
    url = f"{ORDERS}{order(category).data['token']}/"
    wrong = APIClient().patch(url, {**DETAILS, 'phone': '12'}, format='json')
    assert (wrong.status_code, wrong.data) == (409, {'code': 'wrong_details', 'fields': ['phone']})

    saved = APIClient().patch(url, DETAILS, format='json')
    assert saved.data['has_details'] is True
    # Whoever has the link does not read the contact details
    assert 'ama@exemple.com' not in str(saved.data) and '90123456' not in str(saved.data)

    assert APIClient().delete(url).data['status'] == 'released'
    assert shown(category) == 2


@pytest.mark.django_db(transaction=True)
def test_ten_buyers_at_once_for_the_last_ticket():
    category = make_category(quantity=1)

    def buy(_):
        try:
            return order(category).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(10) as pool:
        answers = list(pool.map(buy, range(10)))

    assert sorted(answers) == [201] + [409] * 9
    assert OrderModel.objects.count() == 1


def test_a_payment_after_the_hold(category):
    first, second = (order(category, 2).data['token'], order(category, 1).data['token'])
    OrderModel.objects.filter(token=first).update(expires_at=timezone.now())
    order(category, 2)

    assert order_service().confirm(first, 'ref-1').status == 'refund_due'
    assert order_service().confirm(second, 'ref-2').status == 'paid'
    assert order_service().confirm('unknown', 'ref-3') is None


def test_the_cancellation_of_the_event_closes_its_orders(category):
    paid, pending = order(category).data['token'], order(category).data['token']
    order_service().confirm(paid, 'ref')
    event_service().cancel(category.moment.event_id, 'Salle fermée', None)

    assert set(OrderModel.objects.values_list('token', 'status')) == {(paid, 'refund_due'), (pending, 'released')}
    assert order(category).data['code'] == 'closed'


def test_the_old_unpaid_orders_are_erased(category):
    paid, old, recent = (order(category).data['token'] for _ in range(3))
    order_service().confirm(paid, 'ref')
    OrderModel.objects.filter(token__in=[paid, old]).update(expires_at=timezone.now() - timedelta(days=3))

    assert api.passe() == {'commandes_billetterie_remboursees': 0, 'commandes_billetterie_effacees': 1, 'foyers_billetterie_effaces': 0,
                           'billets_envoyes': 0, 'acheteurs_billetterie_prevenus': 0}
    assert set(OrderModel.objects.values_list('token', flat=True)) == {paid, recent}


def test_closed_until_the_sales_open(category, settings):
    token = order(category).data['token']
    settings.MODULES = {**settings.MODULES, 'billetterie_vente': False}
    assert order(category).status_code == 404
    assert APIClient().get(f'{ORDERS}{token}/').status_code == 404
    assert APIClient().get(f'{EVENTS}{category.moment.event_id}/').status_code == 200


def test_wrong_orders(category):
    assert APIClient().post(ORDERS, {'category_id': 'x', 'quantity': 1}, format='json').status_code == 400
    assert order(category, 3).data == {'code': 'too_many', 'available': 2}
    category.pk = '00000000-0000-0000-0000-000000000000'
    assert order(category).status_code == 404


def test_the_team_sees_the_tickets_taken(category, client_for, make_user):
    order(category, 2)
    admin = client_for(make_user(role='admin', admin_sections=['billetterie']))
    listed = admin.get('/api/v1/admin/billetterie/events/').data['results'][0]
    detail = admin.get(f'/api/v1/admin/billetterie/events/{category.moment.event_id}/').data
    for event in (listed, detail):
        assert event['moments'][0]['categories'][0]['taken'] == 2
