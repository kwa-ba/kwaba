"""Follow-up of the payments in the back-office (ADR-085): the list, a payment read again, what the team must look at,
and the state of the providers. Only the HTTP calls to Semoa are simulated."""
from datetime import timedelta

import pytest
import requests
from django.utils import timezone

from apps.finance import api as finance
from apps.finance.models import CompteArgentModel
from apps.paiements.infrastructure.providers.semoa.http_client import Semoa
from apps.paiements.models import PaiementModel
from shared.activity.models import ActivityEntryModel
from tests.fake_semoa import SETTINGS, FakeSemoa, signed

PAGE = '/api/v1/admin/paiements/finances/collections/'
WEBHOOK = '/api/v1/paiements/webhooks/semoa/'


@pytest.fixture(autouse=True)
def semoa(settings, monkeypatch):
    settings.SEMOA = SETTINGS
    settings.FEDAPAY = {'SECRET_KEY': '', 'ENV': 'sandbox', 'WEBHOOK_SECRET': '', 'EXPIRATION_MINUTES': 30}
    fake = FakeSemoa()
    monkeypatch.setattr(requests, 'request', fake.request)
    monkeypatch.setattr(Semoa, '_token', None)
    finance.activer_compte_argent('SEMOA', actif=True, par_id=None)
    return fake


@pytest.fixture
def team(make_user, client_for):
    def client(*permissions, sections=('finances',)):
        return client_for(make_user(role='admin', admin_sections=list(sections), admin_permissions=list(permissions)))
    return client


@pytest.fixture
def pay(make_user, make_hebergement, client_for):
    """A stay whose payment page was opened at Semoa: (booking id, payment)."""
    phones = (f'+2289000000{n}' for n in range(10))

    def start(nights=3, **traveller):
        api = client_for(make_user(phone=next(phones), **traveller))
        first = timezone.localdate() + timedelta(days=30)
        booking = api.post('/api/v1/reservations/', {
            'hebergement': str(make_hebergement(price_per_night=20_000).id), 'check_in': first.isoformat(),
            'check_out': (first + timedelta(days=nights)).isoformat(), 'guests_count': 2}, format='json').data['id']
        assert api.post(f'/api/v1/paiements/reservations/{booking}/payer/').status_code == 200
        return PaiementModel.objects.get(reservation_id=booking)
    return start


def _ids(answer):
    return [row['id'] for row in answer.data['results']]


def test_every_payment_is_listed_with_its_number_at_the_provider(team, pay):
    payment = pay(first_name='Ama', last_name='Koffi')
    answer = team().get(PAGE)
    row = answer.data['results'][0]
    assert (row['id'], row['transaction_id'], row['provider'], row['status'], row['payer'], row['amount']) == (
        str(payment.pk), 'ORDER-1', 'Semoa', 'en_attente', 'Ama Koffi', payment.montant)
    assert row['reference'] == payment.reference and row['can_recheck']
    assert answer.data['can_operate'] is False


def test_a_payment_is_found_by_reference_number_or_id(team, pay):
    wanted, _other = pay(), pay()
    client = team()
    for text in (wanted.reference, wanted.transaction_id, str(wanted.pk), str(wanted.reservation_id)):
        assert _ids(client.get(PAGE, {'q': f' {text} '})) == [str(wanted.pk)], text
    assert _ids(client.get(PAGE, {'q': 'unknown'})) == []


def test_the_filters_narrow_the_list(team, pay):
    waiting, paid = pay(), pay()
    PaiementModel.objects.filter(pk=paid.pk).update(statut='reussi')
    client = team()
    assert _ids(client.get(PAGE, {'status': 'reussi'})) == [str(paid.pk)]
    assert _ids(client.get(PAGE, {'status': 'en_attente'})) == [str(waiting.pk)]
    assert _ids(client.get(PAGE, {'provider': 'fedapay'})) == []
    assert len(_ids(client.get(PAGE, {'status': 'unknown'}))) == 2


def test_a_payment_read_again_is_confirmed_only_if_the_provider_says_so(team, pay, semoa):
    payment = pay()
    client, address = team('finance_operations'), f'{PAGE}{payment.pk}/recheck/'
    assert client.post(address).data['status'] == 'en_attente'

    semoa.state = 'Paid'
    assert client.post(address).data['status'] == 'reussi'
    entry = ActivityEntryModel.objects.filter(action='payment_rechecked').order_by('-created_at').first()
    assert entry.details['status'] == 'reussi'
    # Settled: there is nothing left to read
    assert client.post(address).status_code == 409


def test_the_team_is_told_when_the_provider_cannot_be_read(team, pay, monkeypatch):
    payment = pay()

    def unreachable(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, 'request', unreachable)
    answer = team('finance_operations').post(f'{PAGE}{payment.pk}/recheck/')
    assert answer.status_code == 502 and 'Semoa' in answer.data['detail']


def test_reading_again_and_handling_need_the_permission(team, pay):
    payment = pay()
    for action in ('recheck', 'issue-handled'):
        assert team().post(f'{PAGE}{payment.pk}/{action}/').status_code == 403
    assert team(sections=('avis',)).get(PAGE).status_code == 403


@pytest.mark.parametrize('state, changes, issue, status', [
    ('Paid', {'billed_amount': 1}, 'amount_mismatch', 'en_attente'),
    ('Partial', {}, 'partial', 'en_attente'),
    ('Reviewed', {}, 'unknown_state', 'en_attente'),
    ('Excess', {}, 'overpaid', 'reussi'),
])
def test_what_must_be_looked_at_is_kept_on_the_payment(team, pay, semoa, client, state, changes, issue, status):
    payment = pay()
    semoa.state, semoa.changes = state, changes
    client.post(WEBHOOK, signed(payment.transaction_id), content_type='application/jwt')
    payment.refresh_from_db()
    assert (payment.issue, payment.statut) == (issue, status) and payment.issue_seen_at
    answer = team().get(PAGE, {'to_review': 'true'})
    assert _ids(answer) == [str(payment.pk)] and answer.data['to_review'] == 1


def test_an_issue_is_handled_with_a_note(team, pay, semoa):
    payment = pay()
    semoa.state = 'Partial'
    client = team('finance_operations')
    client.post(f'{PAGE}{payment.pk}/recheck/')
    address = f'{PAGE}{payment.pk}/issue-handled/'
    assert client.post(address, {'note': 'ok'}, format='json').status_code == 400
    assert client.post(address, {'note': 'Client rappelé, il complète demain'}, format='json').status_code == 200
    assert client.get(PAGE).data['to_review'] == 0
    assert client.post(address, {'note': 'Encore une fois'}, format='json').status_code == 409
    assert ActivityEntryModel.objects.get(action='payment_issue_handled').details['note'].startswith('Client rappelé')

    # Read again in the same state: still handled. In another one: to look at again
    client.post(f'{PAGE}{payment.pk}/recheck/')
    assert client.get(PAGE).data['to_review'] == 0
    semoa.state = 'Reviewed'
    client.post(f'{PAGE}{payment.pk}/recheck/')
    assert client.get(PAGE).data['to_review'] == 1
    # Back to normal: nothing to look at
    semoa.state = 'Paid'
    client.post(f'{PAGE}{payment.pk}/recheck/')
    assert client.get(PAGE).data['to_review'] == 0


def test_an_unknown_payment_is_not_found(team):
    address = f'{PAGE}00000000-0000-4000-8000-000000000000'
    client = team('finance_operations')
    assert client.post(f'{address}/recheck/').status_code == 404
    assert client.post(f'{address}/issue-handled/', {'note': 'Rien à voir'}, format='json').status_code == 404


def test_the_state_of_a_provider_never_shows_a_setting(team, pay, semoa, client, settings):
    payment = pay()
    semoa.state = 'Paid'
    client.post(WEBHOOK, signed(payment.transaction_id), content_type='application/jwt')
    client.post(WEBHOOK, 'forged', content_type='application/jwt')
    CompteArgentModel.objects.filter(code='SEMOA').update(actif=False)
    settings.SEMOA = {**SETTINGS, 'PASSWORD': ''}

    answer = team().get(f'{PAGE}providers/')
    state = {provider['name']: provider for provider in answer.data}
    assert (state['semoa']['mode'], state['semoa']['active'], state['semoa']['missing_settings']) == (
        'sandbox', False, ['SEMOA_PASSWORD'])
    assert state['semoa']['account']['open'] is False and state['semoa']['last_paid_at']
    assert state['semoa']['notifications']['received']
    assert state['semoa']['notifications']['refused']['reason'] == 'signature_invalide'
    assert (state['fedapay']['mode'], state['paypal']['active']) == ('off', False)
    content = answer.content.decode()
    assert not any(SETTINGS[name] in content for name in ('API_KEY', 'CLIENT_SECRET', 'USERNAME'))


def test_the_rate_counts_the_settled_payments_only(team, pay):
    paid, cancelled, _waiting = pay(), pay(), pay()
    PaiementModel.objects.filter(pk=paid.pk).update(statut='reussi')
    PaiementModel.objects.filter(pk=cancelled.pk).update(statut='annule')
    stats = team().get(f'{PAGE}stats/').data
    expected = {'paid': 1, 'not_paid': 1, 'waiting': 1, 'rate': 50}
    assert stats['providers'] == [{'label': 'Semoa', **expected}]
    assert [{k: v for k, v in day.items() if k != 'date'} for day in stats['days']] == [expected]
