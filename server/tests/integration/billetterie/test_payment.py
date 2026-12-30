"""ADR-092: orders of tickets paid with Semoa through the real flow; only the HTTP calls to Semoa are simulated."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from types import SimpleNamespace

import pytest
import requests
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.infrastructure.container import event_service, order_service
from apps.billetterie.infrastructure.payment import refund_due
from apps.billetterie.models import OrderModel, PassModel
from apps.paiements.application import worker
from apps.paiements.infrastructure.providers.semoa.http_client import Semoa
from apps.paiements.models import PaiementModel, RemboursementModel
from tests.fake_semoa import SETTINGS, FakeSemoa, signed

from .test_orders import DETAILS, ORDERS, make_category, order

WEBHOOK = '/api/v1/paiements/webhooks/semoa/'


@pytest.fixture(autouse=True)
def semoa(settings, monkeypatch):
    settings.SEMOA = SETTINGS
    settings.FEDAPAY = {'SECRET_KEY': '', 'ENV': 'sandbox', 'WEBHOOK_SECRET': '', 'EXPIRATION_MINUTES': 30}
    settings.PAIEMENT_HORS_LIGNE, settings.PAIEMENTS_PAUSE_EMAIL = False, 0
    fake = FakeSemoa()
    monkeypatch.setattr(requests, 'request', fake.request)
    monkeypatch.setattr(Semoa, '_token', None)
    return fake


def buying(category, quantity=2):
    url = f"{ORDERS}{order(category, quantity).data['token']}/"
    assert APIClient().patch(url, DETAILS, format='json').status_code == 200
    return SimpleNamespace(
        url=url, token=url.split('/')[-2], read=lambda: APIClient().get(url).data,
        pay=lambda: APIClient().post(f'{url}payment/', {'method': 'mobile_money'}, format='json'),
        check=lambda: APIClient().post(f'{url}payment/check/').data)


@pytest.fixture
def category(db):
    return make_category()


@pytest.fixture
def purchase(category):
    return buying(category)


def notify(payment):
    answer = APIClient().generic('POST', WEBHOOK, signed(payment.transaction_id), content_type='application/jwt')
    assert answer.status_code == 200


def refunds():
    return list(RemboursementModel.objects.values_list('montant', 'statut'))


def test_the_payment_gives_the_tickets_once(purchase, semoa):
    assert purchase.read()['payment'] is None
    answer = purchase.pay()
    payment = PaiementModel.objects.get()
    assert (answer.status_code, answer.data) == (200, {'url': 'https://lk.semoa.tg/ORDER-1'})
    asked = semoa.orders[payment.transaction_id]
    assert (payment.type_objet, asked['amount']) == ('billet', 30000)
    # The payment page closes with the hold of the places
    bought = OrderModel.objects.get()
    assert asked['date_expiration'] == f'{bought.expires_at:%Y-%m-%d %H:%M:%S}'
    waiting = purchase.check()
    assert (waiting['status'], waiting['payment'], waiting['tickets']) == ('pending', 'waiting', [])

    semoa.state = 'Paid'
    notify(payment)
    notify(payment)
    paid = purchase.check()
    assert (paid['status'], paid['payment'], len(paid['tickets'])) == ('paid', 'paid', 2)
    assert paid['reference'] == payment.reference == f'BIL-{str(bought.pk)[:6].upper()}'
    assert PassModel.objects.count() == 2 and refunds() == []
    assert purchase.pay().data == {'code': 'already_paid'}


def test_the_return_page_does_not_wait_for_the_notification(purchase, semoa):
    purchase.pay()
    semoa.state = 'Paid'
    assert purchase.check()['status'] == 'paid'


def test_the_worker_confirms_when_the_buyer_never_comes_back(purchase, semoa):
    purchase.pay()
    semoa.state = 'Paid'
    worker.passe()
    assert purchase.read()['status'] == 'paid'


def test_no_payment_without_details_nor_after_the_hold(category, purchase, semoa):
    bare = f"{ORDERS}{order(category, 1).data['token']}/payment/"
    refused = APIClient().post(bare, {'method': 'mobile_money'}, format='json')
    assert (refused.status_code, refused.data) == (409, {'code': 'wrong_details', 'fields': ['name', 'phone', 'email']})
    assert APIClient().post(f'{purchase.url}payment/', {'method': 'coins'}, format='json').status_code == 400
    assert APIClient().post(f'{ORDERS}unknown/payment/', {'method': 'carte'}, format='json').status_code == 404
    OrderModel.objects.update(expires_at=timezone.now())
    assert purchase.pay().data == {'code': 'expired'}
    assert semoa.orders == {}


def test_paid_too_late_without_places_left_is_refunded(category, purchase, semoa):
    purchase.pay()
    OrderModel.objects.update(expires_at=timezone.now())
    buying(category)  # someone else took the places meanwhile
    semoa.state = 'Paid'
    late = purchase.check()
    assert (late['status'], late['refund'], late['tickets']) == ('refund_due', 'waiting', [])
    # Semoa refunds on request only: the team handles it
    assert refunds() == [(30000, 'a_traiter')]
    assert refund_due() == 0 and len(refunds()) == 1


def test_a_second_payment_goes_back(purchase, semoa):
    purchase.pay()
    purchase.pay()
    semoa.state = 'Paid'
    for payment in PaiementModel.objects.all():
        notify(payment)
    assert PassModel.objects.count() == 2 and refunds() == [(30000, 'a_traiter')]


@pytest.mark.django_db(transaction=True)
def test_two_payments_that_succeed_together(semoa):
    purchase = buying(make_category())
    purchase.pay()
    purchase.pay()
    semoa.state = 'Paid'

    def tell(payment):
        try:
            notify(payment)
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(tell, PaiementModel.objects.all()))
    assert PassModel.objects.count() == 2 and refunds() == [(30000, 'a_traiter')]


def test_the_cancellation_of_the_event_gives_every_buyer_their_money_back(category, purchase, semoa):
    purchase.pay()
    purchase.pay()
    semoa.state = 'Paid'
    for payment in PaiementModel.objects.all():
        notify(payment)  # the second one goes back at once
    event_service().cancel(category.moment.event_id, 'Salle fermée', None)

    assert api.passe()['commandes_billetterie_remboursees'] == 1
    assert api.passe()['commandes_billetterie_remboursees'] == 0
    assert refunds() == [(30000, 'a_traiter')] * 2
    assert RemboursementModel.objects.filter(motif='Événement annulé').count() == 1
    assert purchase.read()['refund'] == 'waiting'
    RemboursementModel.objects.update(statut='envoye')
    assert purchase.read()['refund'] == 'sent'


def test_a_payment_after_the_order_was_erased(purchase, semoa, make_user, client_for):
    purchase.pay()
    OrderModel.objects.update(expires_at=timezone.now() - timedelta(days=3))
    assert order_service().purge() == 1
    semoa.state = 'Paid'
    notify(PaiementModel.objects.get())
    assert refunds() == [(30000, 'a_traiter')]
    # The team still sees it, and its alert leaves
    admin = client_for(make_user(role='admin', admin_sections=['finances']))
    listed = admin.get('/api/v1/admin/paiements/finances/remboursements/')
    assert listed.status_code == 200 and listed.data['results'][0]['type_objet'] == 'billet'
    RemboursementModel.objects.update(statut='envoye')
    worker.passe()
    assert RemboursementModel.objects.get().notifie is True


def test_the_sales_closed_also_close_the_payment(purchase, settings):
    settings.MODULES = {**settings.MODULES, 'billetterie_vente': False}
    assert purchase.pay().status_code == 404
