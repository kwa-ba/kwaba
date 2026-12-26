"""ADR-075: card of a guest, its answer and the phones that may show it."""
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.models import EventModel, EventMomentModel, GuestPhoneModel, HouseholdModel, PassModel, VoiceModel
from tests.integration.billetterie.test_entrance import call, phone
from tests.integration.billetterie.test_guests import ADMIN, admin, event, invite, make_event, note  # noqa: F401

API = '/api/v1/billetterie/invitations/'
FIRST, SECOND, THIRD = 'a' * 32, 'b' * 32, 'c' * 32


@pytest.fixture
def household(admin, event):  # noqa: F811
    event.answers_until = timezone.now() + timedelta(hours=1)
    event.save()
    invite(admin, event)
    return HouseholdModel.objects.get()


def open_card(household, key=FIRST):
    return APIClient().post(f'{API}{household.token}/', {'phone': key}, format='json')


def answer(household, people=3, key=FIRST, coming=None, **values):
    coming = [str(i.moment_id) for i in household.invited.all()] if coming is None else coming
    return APIClient().put(f'{API}{household.token}/answer/', {'phone': key, 'coming': coming, 'people': people, **values},
                           format='json')


def ask(household, key, person='Afi Mensah'):
    return APIClient().post(f'{API}{household.token}/access/', {'phone': key, 'person': person}, format='json')


def test_the_guest_answers_then_gets_a_code_for_the_confirmed_places(event, household):  # noqa: F811
    before = open_card(household).data
    assert (before['state'], before['can_answer'], before['moments'][0]['code']) == ('open', True, None)
    after = answer(household, children=1).data
    code = after['moments'][0]['code']
    assert (after['household']['people'], after['household']['children'], after['can_answer']) == (3, 1, True)
    read = call(phone(event), 'readings', event, code=code).data
    assert (read['result'], read['pass']['holder'], read['pass']['places']) == ('choose', 'Famille Mensah', 3)
    household.refresh_from_db()
    assert household.answered_how == 'online'
    # Changes its mind: the code no longer lets anyone in
    assert answer(household, 0, coming=[]).data['moments'][0]['code'] is None
    assert call(phone(event), 'readings', event, code=code).data['result'] == 'cancelled'


def test_never_more_than_the_places_given_nor_another_moment(household):
    assert answer(household, 5).status_code == 409
    assert answer(household, 2, coming=[str(uuid.uuid4())]).data['code'] == 'wrong'
    assert not PassModel.objects.exists()


def test_another_phone_sees_nothing_until_it_is_accepted(admin, event, household):  # noqa: F811
    answer(household)
    locked = open_card(household, SECOND)
    assert set(locked.data) == {'state', 'style', 'request'} and locked.data['state'] == 'other_phone'
    assert 'Mensah' not in locked.content.decode()
    assert answer(household, 1, SECOND).data == {'code': 'other_phone'}

    assert ask(household, SECOND).data['request'] == 'waiting'
    ask(household, SECOND)
    [request] = admin.get(f'{ADMIN}{event.pk}/guests/').data['requests']
    assert (request['person'], request['household'], request['places']) == ('Afi Mensah', 'Famille Mensah', 3)
    url = f"{ADMIN}{event.pk}/phones/{request['id']}/"
    assert admin.patch(url, {'accepted': False}, format='json').data['requests'] == []
    assert open_card(household, SECOND).data['request'] == 'refused'
    # Refused once: it cannot ask again and again
    ask(household, SECOND)
    assert admin.get(f'{ADMIN}{event.pk}/guests/').data['requests'] == []

    admin.patch(url, {'accepted': True}, format='json')
    shown = open_card(household, SECOND).data
    assert (shown['state'], shown['phones'], shown['moments'][0]['code']) == (
        'open', 2, open_card(household).data['moments'][0]['code'])
    assert PassModel.objects.get().places == 3


def test_a_shared_link_cannot_flood_the_host(household):
    answer(household)
    statuses = [ask(household, f'{n:032x}').status_code for n in range(7)]
    assert statuses == [200] * 5 + [409] * 2


@pytest.mark.django_db(transaction=True)
def test_only_one_of_two_phones_answering_at_once_is_the_first(admin):  # noqa: F811
    found = make_event()
    EventModel.objects.update(answers_until=timezone.now() + timedelta(hours=1))
    invite(admin, found)
    household = HouseholdModel.objects.get()

    def send(key):
        try:
            return answer(household, 2, key).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(3) as pool:
        assert sorted(pool.map(send, (FIRST, SECOND, THIRD))) == [200, 409, 409]
    assert GuestPhoneModel.objects.count() == 1


def test_an_answer_noted_by_the_team_gives_the_code_to_the_first_phone(admin, event, household):  # noqa: F811
    note(admin, event, household, 2)
    assert open_card(household).data['moments'][0]['code']
    assert open_card(household, SECOND).data['state'] == 'other_phone'


def test_after_the_deadline_the_card_stays_but_no_longer_answers(household):
    answer(household)
    EventModel.objects.update(answers_until=timezone.now() - timedelta(minutes=1))
    card = open_card(household).data
    assert card['can_answer'] is False and card['moments'][0]['code']
    assert answer(household, 1).data == {'code': 'closed'}


def test_a_new_link_replaces_the_former_one_and_its_code(admin, event, household):  # noqa: F811
    code = answer(household).data['moments'][0]['code']
    assert admin.post(f'{ADMIN}{event.pk}/guests/{household.pk}/renewal/').status_code == 200
    assert open_card(household).status_code == 404
    household.refresh_from_db()
    fresh = open_card(household, SECOND).data['moments'][0]['code']
    token = phone(event)
    assert call(token, 'readings', event, code=code).data['result'] == 'cancelled'
    assert call(token, 'readings', event, code=fresh).data['result'] == 'choose'


def test_a_helper_answers_in_the_name_of_someone(household):
    HouseholdModel.objects.update(helper_name='Efua', helper_phone='+33612345678')
    answer(household, 1)
    household.refresh_from_db()
    assert household.answered_how == 'helper'


def test_a_guest_asks_to_be_called_then_answers(admin, event, household):  # noqa: F811
    APIClient().post(f'{API}{household.token}/call/', {'phone': FIRST}, format='json')
    assert admin.get(f'{ADMIN}{event.pk}/guests/').data['households'][0]['call_asked_at']
    note(admin, event, household, 2)
    assert not admin.get(f'{ADMIN}{event.pk}/guests/').data['households'][0]['call_asked_at']


def test_drafts_and_cancelled_events(event, household):  # noqa: F811
    EventModel.objects.update(status='draft')
    assert open_card(household).status_code == 404
    EventModel.objects.update(status='cancelled')
    cancelled = open_card(household).data
    assert cancelled['state'] == 'cancelled' and 'household' not in cancelled
    assert open_card(household, 'not-a-key').status_code == 400


def test_the_text_of_the_card(admin, event, household):  # noqa: F811
    url = f'{ADMIN}{event.pk}/card/'
    saved = admin.put(url, {'hosts': ' Awa  & Koffi ', 'intro': 'Avec leurs familles,', 'contact_phone': '90 12 34 56'}, format='json')
    assert saved.data['card']['hosts'] == 'Awa & Koffi' and saved.data['card']['contact_phone'] == '+22890123456'
    assert open_card(household).data['event']['card']['intro'] == 'Avec leurs familles,'
    refused = admin.put(url, {'hosts': 'A' * 81, 'contact_phone': '12'}, format='json')
    assert set(refused.data) == {'hosts', 'contact_phone'}


def test_the_voices_are_recorded_replaced_and_erased(admin, event, household, settings, tmp_path):  # noqa: F811
    settings.MEDIA_ROOT = tmp_path
    url = f'{ADMIN}{event.pk}/voices/ee/'

    def send(content):
        return admin.put(url, {'file': SimpleUploadedFile('voix.mp3', content)}, format='multipart')

    assert send(b'<script>').status_code == 400
    assert send(b'ID3' + b'\0' * 50).data['voices'][0]['name'] == 'Éwé'
    send(b'OggS' + b'\0' * 50)
    assert VoiceModel.objects.get().file.name.endswith('.ogg')
    assert open_card(household).data['voices'][0]['language'] == 'ee'
    assert admin.put(url.replace('/ee/', '/xx/'), {'file': SimpleUploadedFile('v.mp3', b'ID3')}, format='multipart').status_code == 404
    EventMomentModel.objects.update(starts_at=timezone.now() - timedelta(days=32), ends_at=timezone.now() - timedelta(days=31))
    api.passe()
    assert not VoiceModel.objects.exists() and not GuestPhoneModel.objects.exists()
