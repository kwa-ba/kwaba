"""ADR-077: entrance without network, on one main phone only (R29)."""
import uuid
from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie.domain.entry import code_key
from apps.billetterie.models import EntryDeviceModel, EntryModel, HouseholdModel, PassModel
from tests.integration.billetterie.test_entrance import API, buy, call, make_event, phone
from tests.integration.billetterie.test_guests import ADMIN, admin, invite, note  # noqa: F401
from tests.integration.billetterie.test_guests import event as wedding  # noqa: F401


@pytest.fixture
def event(db):
    return make_event(places=4)


def device(token) -> EntryDeviceModel:
    return EntryDeviceModel.objects.get(token=token)


def kept(token):
    return APIClient().get(f'{API}entry/{token}/offline/')


def recorded(ticket, count=1, ago=0, **data):
    return {'attempt': str(uuid.uuid4()), 'pass_id': str(ticket.pk), 'count': count, 'how': 'code',
            'at': (timezone.now() - timedelta(minutes=ago)).isoformat(), **data}


def send(token, *entries, sent_at=None):
    return APIClient().post(f'{API}entry/{token}/offline/', {
        'sent_at': (sent_at or timezone.now()).isoformat(), 'entries': list(entries)}, format='json')


def become_main(token, event, **data):
    return APIClient().post(f'{API}entry/{token}/main/', {'manager_code': event.manager_code, **data}, format='json')


def test_the_first_phone_is_the_main_one_and_there_is_only_one(event):
    first, second = phone(event), phone(event)
    assert (device(first).is_main, device(second).is_main) == (True, False)
    assert APIClient().get(f'{API}entry/{second}/').data['main'] == {'label': 'Accueil 1', 'person': 'Efua'}
    with pytest.raises(IntegrityError), transaction.atomic():
        EntryDeviceModel.objects.filter(token=second).update(is_main=True)


def test_a_waiting_phone_does_not_learn_which_one_is_the_main(event):
    phone(event)
    assert 'main' not in APIClient().get(f'{API}entry/{phone(event, authorized=False)}/').data


def test_only_the_main_phone_keeps_the_list_and_never_a_usable_code(event):
    ticket = buy(event)[0]
    first, second = phone(event), phone(event)
    answer = kept(first)
    assert [p['key'] for p in answer.data['passes']] == [code_key(ticket.code)]
    text = answer.content.decode()
    assert ticket.code not in text and ticket.token not in text
    assert (device(first).list_count, device(first).list_at is not None) == (1, True)
    refused = kept(second)
    assert (refused.status_code, refused.data['code']) == (409, 'not_main')


def test_a_silent_main_phone_is_replaced_only_once_it_has_stopped(event):
    first, second = phone(event), phone(event)
    APIClient().get(f'{API}entry/{first}/')
    EntryDeviceModel.objects.filter(token=first).update(seen_at=timezone.now() - timedelta(minutes=5))
    refused = become_main(second, event)
    assert (refused.status_code, refused.data['code'], refused.data['label']) == (409, 'main_silent', 'Accueil 1')
    assert become_main(second, event, stopped=True).status_code == 200
    assert (device(first).is_main, device(second).is_main) == (False, True)


def test_a_main_phone_with_network_is_replaced_at_once(event):
    first, second = phone(event), phone(event)
    APIClient().get(f'{API}entry/{first}/')
    assert become_main(second, event).status_code == 200
    assert become_main(first, event, manager_code='x').data['code'] == 'wrong_code'


def test_what_was_recorded_without_network_is_counted_once(event):
    ticket = buy(event)[0]
    token = phone(event)
    kept(token)
    done = recorded(ticket, 3, ago=20)
    assert send(token, done).data == {'done': [uuid.UUID(done['attempt'])], 'over': []}
    assert send(token, done).data['done'] == [uuid.UUID(done['attempt'])]
    entry = EntryModel.objects.get()
    assert (entry.count, entry.offline) == (3, True)
    assert abs((timezone.now() - entry.at) - timedelta(minutes=20)) < timedelta(seconds=10)
    assert call(token, 'readings', event, code=ticket.code).data['pass']['left'] == 1


def test_an_entry_whose_answer_was_lost_is_not_counted_again(event):
    ticket = buy(event)[0]
    token, attempt = phone(event), str(uuid.uuid4())
    kept(token)
    call(token, 'entries', event, pass_id=str(ticket.pk), count=2, how='code', attempt=attempt)
    send(token, recorded(ticket, 2, attempt=attempt))
    assert EntryModel.objects.count() == 1


def test_people_let_in_twice_during_a_cut_are_all_counted_and_reported(event):
    ticket = buy(event, 2)[0]
    first, second = phone(event), phone(event)
    kept(first)
    call(second, 'entries', event, pass_id=str(ticket.pk), count=3, how='code')
    answer = send(first, recorded(ticket, 4)).data
    assert answer['over'] == [{'holder': 'Ama Koffi', 'number': ticket.number, 'count': 3}]
    moment = APIClient().get(f'{API}entry/{first}/').data['moments'][0]
    # The other ticket, for four, is still expected in full
    assert (moment['entered'], moment['expected']) == (7, 4)


def test_the_clock_of_the_phone_may_be_wrong(event):
    token = phone(event)
    ticket = buy(event)[0]
    kept(token)
    clock = timezone.now() - timedelta(days=400)
    send(token, {**recorded(ticket), 'at': (clock - timedelta(minutes=10)).isoformat()}, sent_at=clock)
    assert abs((timezone.now() - EntryModel.objects.get().at) - timedelta(minutes=10)) < timedelta(seconds=10)


def test_entries_are_accepted_after_another_phone_became_main_never_once_removed(event):
    ticket = buy(event)[0]
    first, second = phone(event), phone(event)
    kept(first)
    become_main(second, event)
    assert send(first, recorded(ticket)).status_code == 200
    EntryDeviceModel.objects.filter(token=first).update(status='revoked')
    assert send(first, recorded(ticket)).data['code'] == 'not_authorized'
    # Never the main one: it had no list
    assert send(second, recorded(ticket)).data['code'] == 'not_main'


def test_a_ticket_of_another_event_is_left_out(event):
    other = buy(make_event())[0]
    token = phone(event)
    kept(token)
    assert len(send(token, recorded(other)).data['done']) == 1
    assert EntryModel.objects.count() == 0


def test_a_replaced_or_cancelled_ticket_is_known_without_network(event):
    from apps.billetterie.infrastructure.persistence.invitation_models import RetiredCodeModel
    ticket = buy(event)[0]
    RetiredCodeModel.objects.create(code='ancien', ticket=ticket)
    PassModel.objects.filter(pk=ticket.pk).update(cancelled=True)
    answer = kept(phone(event)).data
    assert answer['passes'][0]['cancelled'] is True
    assert answer['retired'] == [{'key': code_key('ancien'), 'pass_id': ticket.pk}]


def test_the_kept_list_hides_the_guests_of_honour(admin, wedding):  # noqa: F811
    invite(admin, wedding, honour=True, title='Ministre')
    answer = kept(phone(wedding))
    [found] = answer.data['passes']
    assert found['honour'] is True and set(found) == {'id', 'key', 'moment_id', 'honour', 'cancelled'}
    assert 'Mensah' not in answer.content.decode() and 'Ministre' not in answer.content.decode()


def test_the_team_chooses_the_main_phone_and_sees_who_entered_beyond_the_places(admin, wedding):  # noqa: F811
    invite(admin, wedding)
    note(admin, wedding, HouseholdModel.objects.get(), 4)
    ticket = PassModel.objects.get()
    first, second = phone(wedding), phone(wedding)
    kept(first)
    call(second, 'entries', wedding, pass_id=str(ticket.pk), count=2, how='code')
    send(first, recorded(ticket, 4))
    url = f'{ADMIN}{wedding.pk}/entrance/'
    shown = admin.get(url).data
    assert [(o['places'], o['entered']) for o in shown['over']] == [(4, 6)]
    EntryDeviceModel.objects.update(seen_at=timezone.now() - timedelta(minutes=5))
    main = f'{url}{device(second).pk}/main/'
    assert (admin.post(main, {}, format='json').status_code, APIClient().post(main, {}, format='json').status_code) == (409, 401)
    after = admin.post(main, {'stopped': True}, format='json').data['devices']
    assert [d['is_main'] for d in after] == [False, True]
    admin.patch(f'{url}{device(second).pk}/', {'status': 'authorized', 'role': 'protocol'}, format='json')
    assert device(second).is_main is False
