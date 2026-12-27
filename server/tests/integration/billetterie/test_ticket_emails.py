"""ADR-079: the tickets by e-mail, sent again, lost, and followed by the team."""
import smtplib
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.infrastructure import mailing
from apps.billetterie.infrastructure.container import order_service
from apps.billetterie.models import EventModel, OrderModel, PassModel
from tests.integration.billetterie.test_orders import DETAILS, ORDERS, make_category, order

ADMIN, LOST = '/api/v1/admin/billetterie/events/', '/api/v1/billetterie/lost-tickets/'


@pytest.fixture(autouse=True)
def no_pause(settings):
    settings.PAIEMENTS_PAUSE_EMAIL = 0
    settings.FRONTEND_URL = 'https://kwa-ba.test'


@pytest.fixture
def category(db):
    return make_category(quantity=20)


@pytest.fixture
def team(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


def buy(category, quantity=1, price=15000, language='fr', **details):
    category.price = price
    category.save()
    url = f"{ORDERS}{order(category, quantity).data['token']}/"
    client = APIClient(HTTP_ACCEPT_LANGUAGE=language)
    assert client.patch(url, {**DETAILS, **details}, format='json').status_code == 200
    if price:
        order_service().confirm(url.split('/')[-2], 'pay-1')
    return url


def sent() -> int:
    return api.passe()['billets_envoyes']


def ask(url, **data):
    return APIClient().post(f'{url}sending/', data, format='json')


def pdfs(message) -> list:
    return [a for a in message.attachments if a[2] == 'application/pdf']


def lately(**delta):
    OrderModel.objects.update(sent_at=timezone.now() - timedelta(**delta))


def test_each_ticket_leaves_once_with_its_link_and_its_pdf(category):
    url = buy(category, 2)
    assert APIClient().get(url).data['sending'] == {'state': 'waiting', 'email': 'a•••@exemple.com', 'correctable': True}
    assert (sent(), sent()) == (1, 0)
    message = mail.outbox[0]
    assert message.to == ['ama@exemple.com'] and message.subject == 'Vos billets : Soirée'
    assert f"https://kwa-ba.test/evenements/commande/{url.split('/')[-2]}" in message.body
    tickets = PassModel.objects.all()
    assert {name for name, *_ in pdfs(message)} == {f'billet-{p.number}.pdf' for p in tickets}
    assert all(content.startswith(b'%PDF') for _, content, _ in pdfs(message))
    # The code itself is only in the PDF: the text holds the links
    assert all(f'/evenements/billet/{p.token}' in message.body and p.code not in message.body for p in tickets)
    assert APIClient().get(url).data['sending']['state'] == 'sent'


def test_a_free_order_never_writes_the_name_typed_to_a_stranger(category):
    buy(category, price=0, language='en', name='Win money on evil.example')
    assert sent() == 1
    message = mail.outbox[0]
    assert message.subject == 'Your tickets: Soirée' and '/en/evenements/billet/' in message.body
    assert 'evil.example' not in message.body and pdfs(message)[0][0].startswith('ticket-KB-')


def test_nothing_for_an_unpaid_order_nor_for_an_event_cancelled_or_over(category):
    order(category)
    buy(category)
    event = EventModel.objects.get()
    event.moments.update(starts_at=timezone.now() - timedelta(days=1), ends_at=timezone.now() - timedelta(hours=1))
    assert sent() == 0
    event.moments.update(ends_at=timezone.now() + timedelta(hours=1))
    EventModel.objects.update(status='cancelled', cancelled_at=timezone.now())
    assert sent() == 0


def test_the_buyer_corrects_the_address_the_first_day_only(category):
    url = buy(category, email='ama@exmple.com')
    sent()
    wrong = ask(url, email='ama@')
    assert (wrong.status_code, wrong.data) == (409, {'code': 'wrong_details', 'fields': ['email']})
    assert ask(url, email=' Ama@Exemple.com ').data['sending'] == {
        'state': 'waiting', 'email': 'a•••@exemple.com', 'correctable': True}
    assert sent() == 1 and mail.outbox[-1].to == ['ama@exemple.com']
    OrderModel.objects.update(paid_at=timezone.now() - timedelta(hours=25))
    assert ask(url, email='other@exemple.com').data == {'code': 'ask_team'}


def test_the_same_address_is_not_written_to_twice_in_a_row(category):
    url = buy(category)
    # Still waiting: nothing to add
    assert ask(url).status_code == 200
    assert sent() == 1
    assert ask(url).data == {'code': 'just_sent'}
    lately(minutes=11)
    assert ask(url).data['sending']['state'] == 'waiting'
    assert sent() == 1


def test_a_lost_ticket_never_tells_who_bought(category):
    buy(category)
    buy(category)
    buy(category, email='kofi@exemple.com')
    sent()
    lately(minutes=11)
    mail.outbox.clear()
    known = APIClient().post(LOST, {'email': 'AMA@exemple.com'}, format='json')
    unknown = APIClient().post(LOST, {'email': 'nobody@exemple.com'}, format='json')
    assert (known.status_code, known.data) == (unknown.status_code, unknown.data) == (202, {})
    assert sent() == 2 and {m.to[0] for m in mail.outbox} == {'ama@exemple.com'}


def test_an_outage_is_tried_again_and_a_refused_address_goes_to_the_team(category, team, monkeypatch):
    url = buy(category)
    answers = iter([OSError('down'), smtplib.SMTPRecipientsRefused({})])

    def fail(**values):
        raise next(answers)

    page = f'{ADMIN}{category.moment.event_id}/buyers/'
    with monkeypatch.context() as patch:
        patch.setattr(mailing, 'send_mail', fail)
        assert sent() == 0
        assert team.get(page).data['failed'] == 0
        assert sent() == 0
    found = team.get(page, {'failed': '1'}).data
    assert (found['failed'], found['buyers'][0]['sending'], found['buyers'][0]['phone']) == (1, 'failed', '+22890123456')
    assert APIClient().get(url).data['sending']['state'] == 'failed'
    assert sent() == 0

    again = team.post(f"{page}{found['buyers'][0]['id']}/sending/", {'email': 'ama@juste.com'}, format='json')
    assert (again.data['sending'], again.data['email']) == ('waiting', 'ama@juste.com')
    assert sent() == 1 and mail.outbox[0].to == ['ama@juste.com']


def test_the_team_finds_a_buyer_by_name_phone_or_number(category, team, client_for, make_user):
    buy(category)
    buy(category, name='Kofi Mensah', phone='+22891000000', email='kofi@exemple.com')
    order(category)
    page = f'{ADMIN}{category.moment.event_id}/buyers/'
    assert team.get(page).data['total'] == 2
    number = PassModel.objects.get(holder='Kofi Mensah').number
    for text in ('mensah', '91 00 00', number.lower(), 'KOFI@'):
        found = team.get(page, {'q': text}).data
        assert [b['name'] for b in found['buyers']] == ['Kofi Mensah'], text
    assert found['buyers'][0]['numbers'] == [number]
    assert client_for(make_user(role='admin', admin_sections=['avis'])).get(page).status_code == 403
    EventModel.objects.update(status='cancelled', cancelled_at=timezone.now())
    refused = team.post(f"{page}{found['buyers'][0]['id']}/sending/", {}, format='json')
    assert refused.status_code == 409 and refused.data['detail']


def test_a_very_long_ticket_stays_on_one_page(category):
    EventModel.objects.update(title='Longue soirée & <b>gala</b> ' * 4)
    category.name = 'Catégorie bien trop long'
    buy(category, name='Prénom Très Long ' * 4)
    assert sent() == 1
    assert pdfs(mail.outbox[0])[0][1].count(b'/Type /Page\n') == 1
