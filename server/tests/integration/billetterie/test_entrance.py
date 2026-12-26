"""ADR-073: tickets and entrance."""
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie.infrastructure.container import event_service, order_service
from apps.billetterie.models import EntryModel, EventModel, EventMomentModel, PassModel, TicketCategoryModel

API = '/api/v1/billetterie/'
DETAILS = {'name': 'Ama Koffi', 'phone': '+22890123456', 'email': 'ama@exemple.com'}


def make_event(price=0, places=1, reserve=2):
    start = timezone.now() + timedelta(hours=2)
    event = EventModel.objects.create(kind='public', title='Soirée', status='published')
    moment = EventMomentModel.objects.create(event=event, name='Soirée', starts_at=start, place='Lomé', capacity=300,
                                             reserve=reserve, ends_at=start + timedelta(hours=6))
    TicketCategoryModel.objects.create(moment=moment, name='VIP', price=price, quantity=50, places=places)
    return event


def buy(event, quantity=1) -> list[PassModel]:
    category = TicketCategoryModel.objects.get(moment__event=event)
    order = APIClient().post(f'{API}orders/', {'category_id': str(category.pk), 'quantity': quantity}, format='json').data
    APIClient().patch(f"{API}orders/{order['token']}/", DETAILS, format='json')
    if category.price:
        order_service().confirm(order['token'], 'ref')
    return list(PassModel.objects.filter(order__token=order['token']))


def phone(event, authorized=True) -> str:
    token = APIClient().post(f'{API}entry/links/{event.entry_link}/', {'person': 'Efua'}, format='json').data['token']
    if authorized:
        done = APIClient().post(f'{API}entry/{token}/authorization/', {'manager_code': event.manager_code}, format='json')
        assert done.status_code == 200, done.data
    return token


def call(token, route, event, **data):
    return APIClient().post(f'{API}entry/{token}/{route}/', {
        'moment_id': str(event.moments.get().pk), 'attempt': str(uuid.uuid4()), **data}, format='json')


@pytest.fixture
def event(db):
    return make_event()


def test_a_free_order_gives_its_tickets_at_once(event):
    first, second = buy(event, 2)
    ticket = APIClient().get(f'{API}tickets/{first.token}/').data
    assert (ticket['holder'], ticket['label'], ticket['code'], ticket['entered']) == ('Ama Koffi', 'VIP', first.code, 0)
    order = APIClient().get(f'{API}orders/{first.order.token}/').data
    assert (order['status'], {t['number'] for t in order['tickets']}) == ('paid', {first.number, second.number})


def test_a_paid_order_gives_its_tickets_once_paid_and_only_once(db):
    event = make_event(price=5000)
    tickets = buy(event, 2)
    order_service().confirm(tickets[0].order.token, 'ref')
    assert PassModel.objects.count() == 2


def test_the_first_reading_enters_the_second_says_when_and_by_whom(event):
    ticket = buy(event)[0]
    token, other = phone(event), phone(event)
    done = call(token, 'readings', event, code=ticket.code).data
    assert (done['result'], done['pass']['holder'], done['counts']) == ('entered', 'Ama Koffi', {'entered': 1, 'expected': 0})

    again = call(other, 'readings', event, code=ticket.code).data
    assert (again['result'], again['before'][0]['device'], again['counts']['entered']) == ('used', 'Accueil 1', 1)


def test_the_same_reading_sent_twice_counts_once(event):
    ticket, token, attempt = buy(event)[0], phone(event), str(uuid.uuid4())
    answers = [call(token, 'readings', event, code=ticket.code, attempt=attempt).data['result'] for _ in range(2)]
    assert answers == ['entered', 'entered'] and EntryModel.objects.count() == 1


def test_a_group_arrives_in_several_times(db):
    event = make_event(places=8)
    ticket, token = buy(event)[0], phone(event)
    assert call(token, 'readings', event, code=ticket.code).data['result'] == 'choose'
    assert not EntryModel.objects.exists()

    first = call(token, 'entries', event, pass_id=str(ticket.pk), count=5, how='code').data
    assert (first['result'], first['pass']['left']) == ('entered', 3)
    refused = call(token, 'entries', event, pass_id=str(ticket.pk), count=4, how='code')
    assert (refused.status_code, refused.data) == (409, {'code': 'wrong_count', 'left': 3})
    call(token, 'entries', event, pass_id=str(ticket.pk), count=3, how='name')
    assert call(token, 'readings', event, code=ticket.code).data['result'] == 'used'


@pytest.mark.django_db(transaction=True)
def test_ten_phones_read_the_same_ticket_at_once():
    event = make_event()
    ticket, token = buy(event)[0], phone(event)

    def read(_):
        try:
            return call(token, 'readings', event, code=ticket.code).data['result']
        finally:
            connection.close()

    with ThreadPoolExecutor(10) as pool:
        answers = list(pool.map(read, range(10)))
    assert sorted(answers) == ['entered'] + ['used'] * 9


def test_unknown_other_event_and_cancelled(event):
    token, other = phone(event), buy(make_event())[0]
    for code in ('nothing', other.code):
        answer = call(token, 'readings', event, code=code).data
        assert (answer['result'], answer['pass']) == ('unknown', None)
    ticket = buy(event)[0]
    PassModel.objects.filter(pk=ticket.pk).update(cancelled=True)
    assert call(token, 'readings', event, code=ticket.code).data['result'] == 'cancelled'


def test_the_cancelled_event_cancels_its_tickets_and_closes_the_entrance(event):
    ticket, token = buy(event)[0], phone(event)
    event_service().cancel(event.pk, 'Salle fermée', None)
    shown = APIClient().get(f'{API}tickets/{ticket.token}/').data
    assert (shown['cancelled'], shown['code']) == (True, None)
    assert call(token, 'readings', event, code=ticket.code).data == {'code': 'closed'}


def test_entry_by_name_without_a_phone(event):
    ticket, token = buy(event)[0], phone(event)
    url = f'{API}entry/{token}/search/?moment={event.moments.get().pk}&q='
    assert APIClient().get(f'{url}a').data['results'] == []
    found = APIClient().get(f'{url}koffi ama').data['results']
    assert [p['number'] for p in found] == [ticket.number]
    assert 'code' not in found[0] and 'token' not in found[0]
    assert call(token, 'entries', event, pass_id=found[0]['id'], count=1, how='name').data['result'] == 'entered'
    assert EntryModel.objects.get().how == 'name'


def test_a_phone_not_accepted_or_taken_away_does_nothing(event, client_for, make_user):
    ticket, token = buy(event)[0], phone(event, authorized=False)
    waiting = APIClient().get(f'{API}entry/{token}/').data
    assert waiting['status'] == 'waiting' and 'moments' not in waiting
    assert call(token, 'readings', event, code=ticket.code).data == {'code': 'not_authorized'}

    admin = client_for(make_user(role='admin', admin_sections=['billetterie']))
    url = f'/api/v1/admin/billetterie/events/{event.pk}/entrance/'
    device = admin.get(url).data['devices'][0]
    assert device['number'] == waiting['number']
    admin.patch(f"{url}{device['id']}/", {'status': 'authorized'}, format='json')
    assert call(token, 'readings', event, code=ticket.code).data['result'] == 'entered'
    admin.patch(f"{url}{device['id']}/", {'status': 'revoked'}, format='json')
    assert call(token, 'readings', event, code=ticket.code).data == {'code': 'not_authorized'}
    # A phone taken away does not come back with the code
    back = APIClient().post(f'{API}entry/{token}/authorization/', {'manager_code': event.manager_code}, format='json')
    assert back.status_code == 409


def test_an_exception_needs_the_manager_and_uses_the_reserve(event):
    token = phone(event)
    person = {'name': 'Kokou Agbeko', 'count': 1, 'reason': 'Oublié dans la liste'}
    wrong = '000000' if event.manager_code != '000000' else '111111'
    assert call(token, 'exceptions', event, **person, manager_code=wrong).data == {'code': 'wrong_code'}
    assert call(token, 'exceptions', event, **person).data == {'code': 'wrong_code'}
    for _ in range(2):
        assert call(token, 'exceptions', event, **person, manager_code=event.manager_code).status_code == 200
    full = call(token, 'exceptions', event, **person, manager_code=event.manager_code)
    assert full.data == {'code': 'no_reserve', 'left': 0}


def test_the_code_of_the_manager_cannot_be_guessed(event, settings):
    settings.LIMITES_ACTIVES = True
    token = phone(event)
    wrong = '000000' if event.manager_code != '000000' else '111111'
    for _ in range(10):
        call(token, 'exceptions', event, name='Kokou', count=1, reason='Oublié', manager_code=wrong)
    good = call(token, 'exceptions', event, name='Kokou', count=1, reason='Oublié', manager_code=event.manager_code)
    assert good.data == {'code': 'wrong_code'}


def test_an_entry_undone_frees_the_place_and_stays_in_the_history(event):
    ticket, token = buy(event)[0], phone(event)
    done = call(token, 'readings', event, code=ticket.code).data['entry']['id']
    assert call(token, 'undo', event, entry_id=str(done), manager_code=event.manager_code).status_code == 200
    assert EntryModel.objects.get().undone_at is not None
    assert call(token, 'readings', event, code=ticket.code).data['result'] == 'entered'


def test_the_link_of_the_reception_opens_the_day_before(event):
    EventMomentModel.objects.update(starts_at=timezone.now() + timedelta(days=3), ends_at=timezone.now() + timedelta(days=4))
    refused = APIClient().post(f'{API}entry/links/{event.entry_link}/', {'person': 'Efua'}, format='json')
    assert refused.data == {'code': 'closed'}
    assert APIClient().post(f'{API}entry/links/nothing/', {'person': 'Efua'}, format='json').status_code == 404
