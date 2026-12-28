"""Stays paid with Semoa through the real flow (ADR-084): only the HTTP calls to Semoa are simulated."""
from datetime import timedelta
from types import SimpleNamespace

import pytest
import requests
from django.utils import timezone

from apps.finance import api as finance
from apps.finance.models import CompteArgentModel, MouvementModel
from apps.paiements.application import refunds, worker
from apps.paiements.infrastructure.providers.semoa.http_client import Semoa
from apps.paiements.models import PaiementModel, RemboursementModel
from apps.reservations import api as reservations
from apps.reservations.models import ReservationModel
from tests.fake_semoa import SETTINGS, FakeSemoa, signed

WEBHOOK = '/api/v1/paiements/webhooks/semoa/'
FEDAPAY_OFF = {'SECRET_KEY': '', 'ENV': 'sandbox', 'WEBHOOK_SECRET': '', 'EXPIRATION_MINUTES': 30}


@pytest.fixture(autouse=True)
def semoa(settings, monkeypatch, make_user):
    settings.SEMOA, settings.FEDAPAY = SETTINGS, FEDAPAY_OFF
    settings.PAIEMENT_HORS_LIGNE, settings.PAIEMENTS_PAUSE_EMAIL = False, 0
    fake = FakeSemoa()
    monkeypatch.setattr(requests, 'request', fake.request)
    monkeypatch.setattr(Semoa, '_token', None)
    finance.activer_compte_argent('SEMOA', actif=True, par_id=None)
    return fake


@pytest.fixture
def stay(make_user, make_hebergement, client_for):
    traveller = make_user(phone='+22890000000')
    api = client_for(traveller)
    listing = make_hebergement(price_per_night=20_000)

    def book():
        start = timezone.localdate() + timedelta(days=30)
        answer = api.post('/api/v1/reservations/', {
            'hebergement': str(listing.id), 'check_in': start.isoformat(),
            'check_out': (start + timedelta(days=3)).isoformat(), 'guests_count': 2}, format='json')
        assert answer.status_code == 201, answer.content
        return ReservationModel.objects.get(pk=answer.data['id'])

    def pay(booking):
        return api.post(f'/api/v1/paiements/reservations/{booking.id}/payer/')

    def started():
        booking = book()
        answer = pay(booking)
        assert answer.status_code == 200, answer.content
        return booking, PaiementModel.objects.get(reservation_id=booking.id)

    return SimpleNamespace(api=api, traveller=traveller, book=book, pay=pay, started=started)


def _notify(client, reference, **claims):
    return client.post(WEBHOOK, signed(reference, **claims), content_type='application/jwt')


def _collected(booking) -> int:
    return MouvementModel.objects.filter(reservation_id=booking.id, compte_argent_id='SEMOA', nature_id='T01').count()


def test_a_stay_paid_with_semoa_is_confirmed_and_written_on_its_account(stay, semoa, client):
    booking, payment = stay.started()
    order = semoa.orders[payment.transaction_id]
    assert (payment.prestataire, payment.url_paiement) == ('semoa', 'https://lk.semoa.tg/ORDER-1')
    assert (order['amount'], order['merchant_reference']) == (payment.montant, str(payment.pk))
    # The invoice closes with the booking
    assert order['date_expiration'] == f'{booking.expire_le:%Y-%m-%d %H:%M:%S}'

    semoa.state = 'Paid'
    assert _notify(client, payment.transaction_id).status_code == 200
    assert _notify(client, payment.transaction_id).status_code == 200

    booking.refresh_from_db()
    assert booking.status == 'confirmed' and _collected(booking) == 1
    lines = MouvementModel.objects.filter(reservation_id=booking.id)
    assert sum(line.montant for line in lines) == payment.montant
    assert {(line.compte_argent_id, line.moyen_paiement_id) for line in lines} == {('SEMOA', 'MOOV')}


def test_the_sandbox_method_unknown_to_the_ledger_is_accepted(stay, semoa, client):
    booking, payment = stay.started()
    semoa.state, semoa.gateway = 'Paid', 'SandboxSemoa'
    _notify(client, payment.transaction_id)
    booking.refresh_from_db()
    assert booking.status == 'confirmed' and _collected(booking) == 1


def test_a_notification_confirms_nothing_until_semoa_says_paid(stay, semoa, client):
    booking, payment = stay.started()
    # The notification says « Paid », the order read again does not; a failure leaves the other tries open
    for state in ('Pending', 'Error', 'Partial'):
        semoa.state = state
        assert _notify(client, payment.transaction_id, state='Paid').status_code == 200
        booking.refresh_from_db()
        assert booking.status == 'pending'

    semoa.state = 'Paid'
    _notify(client, payment.transaction_id)
    booking.refresh_from_db()
    assert booking.status == 'confirmed'


def test_an_order_paid_for_another_amount_is_not_a_payment(stay, semoa, client):
    booking, payment = stay.started()
    semoa.state, semoa.changes = 'Paid', {'billed_amount': payment.montant - 100}
    _notify(client, payment.transaction_id)
    booking.refresh_from_db()
    assert booking.status == 'pending' and _collected(booking) == 0


def test_a_lost_notification_is_caught_up_by_the_worker(stay, semoa):
    booking, _ = stay.started()
    semoa.state = 'Paid'
    worker.passe()
    booking.refresh_from_db()
    assert booking.status == 'confirmed'


def test_a_forged_notification_is_refused(stay, semoa, client, settings):
    booking, payment = stay.started()
    semoa.state = 'Paid'
    assert _notify(client, payment.transaction_id, key='another-key-of-at-least-32-bytes!').status_code == 400
    settings.SEMOA = {**SETTINGS, 'API_KEY': ''}
    assert _notify(client, payment.transaction_id).status_code == 503
    booking.refresh_from_db()
    assert booking.status == 'pending'


def test_an_error_while_handling_a_notification_asks_semoa_to_send_it_again(stay, semoa, client, monkeypatch):
    _, payment = stay.started()

    def fail(reference):
        raise RuntimeError

    monkeypatch.setattr('apps.paiements.infrastructure.providers.semoa.webhook.handle_notification', fail)
    assert _notify(client, payment.transaction_id).status_code == 500


def test_a_traveller_without_a_phone_is_asked_for_it(stay, semoa):
    stay.traveller.phone = None
    stay.traveller.save()
    answer = stay.pay(stay.book())
    assert answer.status_code == 400 and 'numéro de téléphone' in answer.content.decode()
    assert semoa.orders == {}


def test_no_invoice_is_created_while_the_ledger_account_is_closed(stay, semoa):
    CompteArgentModel.objects.filter(code='SEMOA').update(actif=False)
    assert stay.pay(stay.book()).status_code == 400
    assert semoa.orders == {}


def test_a_cancelled_stay_is_refunded_by_hand(stay, semoa, client, client_for, make_user):
    booking, payment = stay.started()
    semoa.state = 'Paid'
    _notify(client, payment.transaction_id)
    reservations.annuler(ReservationModel.objects.get(pk=booking.pk), 'voyageur')

    refund = RemboursementModel.objects.get(reservation_id=booking.id)
    assert refund.statut == 'a_traiter' and 'support de Semoa' in refund.derniere_erreur
    assert refunds.envoyer_remboursements() == 0

    admin = client_for(make_user(role='admin', is_superuser=True, is_staff=True))
    answer = admin.post(f'/api/v1/admin/paiements/finances/remboursements/{refund.pk}/manuel/', {'reference': 'SEMOA-42'},
                        format='json')
    assert answer.status_code == 200, answer.content
    out = MouvementModel.objects.get(reservation_id=booking.id, nature_id='T05', sens='sortie')
    assert (out.compte_argent_id, out.montant) == ('SEMOA', refund.montant)


def test_the_site_is_told_who_collects(api_client, settings):
    config = api_client.get('/api/v1/paiements/config/').data
    assert (config['moyens'], config['prestataires']) == (
        ['mobile_money', 'carte'], {'mobile_money': 'Semoa', 'carte': 'Semoa'})

    settings.SEMOA = {**SETTINGS, 'MODE': 'off'}
    assert api_client.get('/api/v1/paiements/config/').data['moyens'] == []

    settings.FEDAPAY = {**FEDAPAY_OFF, 'SECRET_KEY': 'sk_sandbox_test'}
    config = api_client.get('/api/v1/paiements/config/').data
    assert config['prestataires'] == {'mobile_money': 'FedaPay', 'carte': 'FedaPay'}


def test_an_account_without_its_accounting_number_stays_closed():
    with pytest.raises(finance.VirementRefuse, match='SYSCOHADA'):
        CompteArgentModel.objects.filter(code='PAYPAL').update(actif=False)
        finance.activer_compte_argent('PAYPAL', actif=True, par_id=None)
    openable = {a['code'] for a in finance.comptes_argent() if a['ouvrable']}
    assert 'SEMOA' in openable and 'PAYPAL' not in openable
