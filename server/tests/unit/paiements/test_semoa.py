"""Semoa (CashPay) adapter, client and notifications (ADR-084), without the network."""
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import jwt
import pytest
import requests

from apps.paiements.application.ports import (
    CollectionRequest, CollectionStatus, Payer, PayerPhoneRequired, ProviderError,
)
from apps.paiements.infrastructure.providers.semoa import http_client, webhook
from apps.paiements.infrastructure.providers.semoa.adapter import SEMOA
from tests.fake_semoa import API_KEY, SETTINGS, FakeSemoa, Response, signed

AMOUNT = 63_600


@pytest.fixture(autouse=True)
def semoa(settings, monkeypatch):
    settings.SEMOA, settings.BACKEND_URL = SETTINGS, 'https://preprod.test'
    fake = FakeSemoa()
    monkeypatch.setattr(requests, 'request', fake.request)
    monkeypatch.setattr(http_client.Semoa, '_token', None)
    return fake


def _start(phone='+22890000000'):
    return SEMOA.collection.start(CollectionRequest(
        payment_id='P1', amount=AMOUNT, description='Kwa-Ba RES-1', return_url='https://site.test/retour',
        payer=Payer('Ama', 'Mensah', 'ama@test.tg', phone),
        expires_at=datetime(2026, 12, 28, 19, 30, tzinfo=timezone(timedelta(hours=1)))))


def _read(semoa, state='Paid', **changes):
    transaction_id = _start().transaction_id
    semoa.state, semoa.changes = state, changes
    return SEMOA.collection.read(transaction_id, amount=AMOUNT, amount_eur=None)


# --- Client -----------------------------------------------------------------------------------------------------------

def test_the_order_carries_what_semoa_asks_for(semoa):
    started = _start()
    assert (started.transaction_id, started.payment_url) == ('ORDER-1', 'https://lk.semoa.tg/ORDER-1')
    assert semoa.orders['ORDER-1'] == {
        'amount': AMOUNT, 'currency': 'XOF', 'merchant_reference': 'P1', 'description': 'Kwa-Ba RES-1',
        'client': {'lastname': 'Mensah', 'firstname': 'Ama', 'email': 'ama@test.tg', 'phone': '+22890000000'},
        'callback_url': 'https://preprod.test/api/v1/paiements/webhooks/semoa/',
        'redirect_url': 'https://site.test/retour', 'date_expiration': '2026-12-28 18:30:00'}


def test_a_token_is_used_again_and_renewed_once_when_refused(semoa):
    _start(), _start()
    assert semoa.tokens == 1

    semoa.refused_tokens = 1
    _start()
    assert semoa.tokens == 2

    semoa.refused_tokens = 2
    with pytest.raises(ProviderError):
        _start()
    assert semoa.tokens == 3


def test_a_token_about_to_expire_is_replaced(semoa, monkeypatch):
    monkeypatch.setattr(http_client.Semoa, '_token', ('old', http_client.time.time() + 30))
    _start()
    assert semoa.tokens == 1


@pytest.mark.parametrize('answer', [
    Response(201, {'order_reference': 'ORDER-1'}), Response(201, None), Response(201, []),
    Response(400, {'error': 'merchant_reference already used'}), Response(500, None)])
def test_an_order_without_a_payment_page_is_an_error(semoa, answer):
    semoa.answer = answer
    with pytest.raises(ProviderError):
        _start()


def test_refused_credentials_and_an_unreachable_semoa_are_provider_errors(monkeypatch):
    monkeypatch.setattr(requests, 'request', lambda *a, **k: Response(403, {'error': 'no'}))
    with pytest.raises(ProviderError, match='Identifiants'):
        _start()

    def unreachable(*args, **kwargs):
        raise requests.ConnectionError('password=secret')

    monkeypatch.setattr(requests, 'request', unreachable)
    with pytest.raises(ProviderError, match='injoignable') as error:
        _start()
    assert 'secret' not in str(error.value)


# --- Adapter ----------------------------------------------------------------------------------------------------------

def test_no_order_is_created_without_the_phone_of_the_payer(semoa):
    with pytest.raises(PayerPhoneRequired):
        _start(phone='')
    assert semoa.orders == {}


@pytest.mark.parametrize('state, status', [
    ('Paid', CollectionStatus.PAID), ('Excess', CollectionStatus.PAID), ('Excess Refunded', CollectionStatus.PAID),
    ('Pending', CollectionStatus.WAITING), ('Canceling', CollectionStatus.WAITING), ('Error', CollectionStatus.WAITING),
    ('Partial', CollectionStatus.WAITING), ('Reviewed', CollectionStatus.WAITING),
    ('Refund Processing', CollectionStatus.WAITING), ('Partial Refunded', CollectionStatus.WAITING),
    ('Canceled', CollectionStatus.CANCELLED), ('Expired', CollectionStatus.CANCELLED),
    ('Refunded', CollectionStatus.CANCELLED), ('Something new', CollectionStatus.WAITING),
    (None, CollectionStatus.WAITING)])
def test_each_state_of_semoa(semoa, state, status):
    assert _read(semoa, state).status == status


@pytest.mark.parametrize('changes', [
    {'billed_amount': AMOUNT - 1}, {'billed_amount': None}, {'billed_amount': 'abc'}, {'currency': 'EUR'}])
def test_another_amount_or_currency_is_never_a_payment(semoa, changes):
    assert _read(semoa, **changes).status == CollectionStatus.WAITING


@pytest.mark.parametrize('gateway, method', [
    ('FloozTG-Ecom-Semoa', 'flooz'), ('MIXX_BY_YAS', 'mixx'), ('TmoneyGateway1', 'mixx'),
    ('Semoa-Orabank-Ngenius', 'card'), ('SandboxSemoa', 'SandboxSemoa')])
def test_the_method_used_is_the_one_the_ledger_knows(semoa, gateway, method):
    semoa.gateway = gateway
    assert _read(semoa).method == method


@pytest.mark.parametrize('payments', [None, [], [{}], [{'gateway': None}], ['x']])
def test_a_payment_without_its_gateway_is_still_a_payment(semoa, payments):
    state = _read(semoa, payments=payments)
    assert (state.status, state.method) == (CollectionStatus.PAID, '')


def test_semoa_collects_only_switched_on_and_fully_configured(settings):
    assert SEMOA.collection.is_active()
    settings.SEMOA = {**SETTINGS, 'PASSWORD': ''}
    assert not SEMOA.collection.is_active()
    settings.SEMOA = {**SETTINGS, 'MODE': 'off'}
    assert not SEMOA.collection.is_active()


def test_switched_off_a_payment_already_started_is_still_read(semoa, settings):
    transaction_id = _start().transaction_id
    settings.SEMOA, semoa.state = {**SETTINGS, 'MODE': 'off'}, 'Paid'
    assert SEMOA.collection.read(transaction_id, amount=AMOUNT, amount_eur=None).status == CollectionStatus.PAID

    settings.SEMOA = dict.fromkeys(SETTINGS, '')
    with pytest.raises(ProviderError, match='SEMOA_API_URL'):
        SEMOA.collection.read(transaction_id, amount=AMOUNT, amount_eur=None)


# --- Notifications ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('wrap', [
    lambda token: token, lambda token: json.dumps({'data': token}), lambda token: urlencode({'token': token})])
def test_the_token_is_found_wherever_the_body_carries_it(wrap):
    assert webhook.order_reference(wrap(signed('ORDER-1')).encode(), API_KEY) == 'ORDER-1'


@pytest.mark.parametrize('body', [
    b'', b'\xff\xfe', b'{"order_reference": "ORDER-1", "state": "Paid"}',
    signed('ORDER-1', key='another-key-of-at-least-32-bytes!').encode(),
    signed('ORDER-1', exp=datetime.now(timezone.utc) - timedelta(hours=1)).encode(),
    signed('').encode(),
    jwt.encode({'order_reference': 'ORDER-1'}, None, algorithm='none').encode(),
    jwt.encode({'order_reference': 'ORDER-1'}, API_KEY * 2, algorithm='HS512').encode()])
def test_anything_not_signed_by_semoa_is_refused(body):
    with pytest.raises(webhook.InvalidNotification):
        webhook.order_reference(body, API_KEY)
