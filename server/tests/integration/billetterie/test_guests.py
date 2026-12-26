"""ADR-075: guest list in the back-office."""
import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.models import EventModel, EventMomentModel, HouseholdModel, PassModel
from tests.integration.billetterie.test_entrance import call, phone

ADMIN = '/api/v1/admin/billetterie/events/'


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


def make_event(status='published', capacity=20, start=None):
    start = start or timezone.now() + timedelta(hours=3)
    event = EventModel.objects.create(kind='private', title='Mariage', status=status)
    EventMomentModel.objects.create(event=event, name='Réception', starts_at=start, place='Lomé', capacity=capacity,
                                    reserve=2, ends_at=start + timedelta(hours=8))
    return event


@pytest.fixture
def event(db):
    return make_event()


def invite(admin, event, name='Famille Mensah', places=4, **values):
    return admin.post(f'{ADMIN}{event.pk}/guests/', {
        'name': name, 'places': places, 'moments': [str(m.pk) for m in event.moments.all()], **values}, format='json')


def note(admin, event, household, people, coming=True, **values):
    moments = [str(m.pk) for m in event.moments.all()] if coming else []
    return admin.put(f'{ADMIN}{event.pk}/guests/{household.pk}/answer/',
                     {'coming': moments, 'people': people, **values}, format='json')


def test_an_answer_by_phone_lets_the_household_in_with_its_name(admin, event):
    added = invite(admin, event, phone='90 12 34 56', no_smartphone=True)
    assert added.status_code == 201, added.data
    assert added.data['households'][0]['phone'] == '+22890123456'
    household = HouseholdModel.objects.get()
    assert not PassModel.objects.exists()

    done = note(admin, event, household, 3, children=1)
    assert done.status_code == 200, done.data
    assert done.data['moments'][0]['confirmed'] == 3 and done.data['moments'][0]['freed'] == 1

    token = phone(event)
    moment = event.moments.get()
    found = APIClient().get(f'/api/v1/billetterie/entry/{token}/search/', {'moment': moment.pk, 'q': 'mens'}).data
    [ticket] = found['results']
    entered = call(token, 'entries', event, pass_id=str(ticket['id']), count=2, how='name').data
    assert (entered['result'], entered['pass']['left']) == ('entered', 1)
    # Two people are in: the household cannot become one person, nor be taken out
    assert note(admin, event, household, 1).status_code == 409
    assert admin.delete(f'{ADMIN}{event.pk}/guests/{household.pk}/').status_code == 409
    assert PassModel.objects.get().places == 3


def test_the_places_given_never_pass_the_capacity(admin, event):
    for number in range(4):
        assert invite(admin, event, f'Famille {number}').status_code == 201
    refused = invite(admin, event, 'Famille 5')
    assert refused.status_code == 400 and 'places' in refused.data
    first = HouseholdModel.objects.first()
    assert note(admin, event, first, 0, coming=False).status_code == 200
    # Its places go to someone else: it cannot take them back
    assert invite(admin, event, 'Famille 5').status_code == 201
    assert note(admin, event, first, 4).status_code == 400
    assert note(admin, event, first, 2).status_code == 200


@pytest.mark.django_db(transaction=True)
def test_two_answers_at_once_never_share_the_last_places(admin):
    event = make_event(capacity=10)
    households = []
    for number in range(4):
        invite(admin, event, f'Famille {number}', places=2)
        household = HouseholdModel.objects.get(name=f'Famille {number}')
        note(admin, event, household, 0, coming=False)
        households.append(household)
    invite(admin, event, 'Grande famille', places=6)

    def back(household):
        try:
            return note(admin, event, household, 2).status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(back, households)) == [200, 400, 400, 400]


def test_two_households_with_the_same_name_are_confirmed_by_the_team(admin, event):
    invite(admin, event)
    refused = invite(admin, event, 'famille  MENSAH')
    assert refused.status_code == 400 and 'same_name' in refused.data
    assert invite(admin, event, same_name=True).status_code == 201


def test_a_draft_is_prepared_but_not_sent_nor_answered(admin, db):
    event = make_event('draft')
    invite(admin, event)
    household = HouseholdModel.objects.get()
    assert note(admin, event, household, 2).status_code == 409
    sent = f'{ADMIN}{event.pk}/guests/{household.pk}/sent/'
    assert admin.post(sent).status_code == 409
    assert admin.post(f'{ADMIN}{event.pk}/publication/').status_code == 200
    first = admin.post(sent).data['households'][0]
    again = admin.post(sent).data['households'][0]
    assert first['sent_at'] and not first['reminded_at'] and again['reminded_at']


def test_a_public_event_has_no_guests(admin, event):
    EventModel.objects.update(kind='public')
    assert admin.get(f'{ADMIN}{event.pk}/guests/').status_code == 409
    assert invite(admin, event).status_code == 409


def test_other_people_see_nothing(event, client_for, make_user):
    for client in (APIClient(), client_for(make_user()), client_for(make_user(role='admin', admin_sections=['finance']))):
        assert client.get(f'{ADMIN}{event.pk}/guests/').status_code in (401, 403)


def excel(*rows) -> bytes:
    book = Workbook()
    for row in rows:
        book.active.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def send(admin, event, content, name='liste.xlsx', **values):
    return admin.post(f'{ADMIN}{event.pk}/guests/file/', {'file': SimpleUploadedFile(name, content), **values},
                      format='multipart')


def test_an_excel_list_is_checked_then_added(admin, event):
    invite(admin, event, 'Famille Déjà')
    content = excel(['Famille', 'Nombre de places', 'WhatsApp', 'Invité à'], ['Famille Agbeko', 5, 90123456.0, None],
                    ['famille déjà', 2, None, 'Réception'], [None, None, None, None], ['Yao', 'deux', None, None],
                    ['Kofi', 1, '12', 'Mairie'], ['Ama', None, '+33 6 12 34 56 78', 'reception'])
    rows = send(admin, event, content).data['rows']
    assert [(r['line'], r['name'], bool(r['errors']), r['duplicate']) for r in rows] == [
        (2, 'Famille Agbeko', False, False), (3, 'famille déjà', False, True), (5, 'Yao', True, False),
        (6, 'Kofi', True, False), (7, 'Ama', False, False)]
    assert HouseholdModel.objects.count() == 1

    saved = send(admin, event, content, save='1')
    assert saved.status_code == 200, saved.data
    assert set(HouseholdModel.objects.values_list('name', 'places', 'phone')) == {
        ('Famille Déjà', 4, ''), ('Famille Agbeko', 5, '+22890123456'), ('Ama', 1, '+33612345678')}


def test_an_import_beyond_the_capacity_adds_nobody(admin, event):
    content = excel(['Nom', 'Places'], *[[f'Famille {n}', 10] for n in range(3)])
    assert send(admin, event, content, save='1').status_code == 400
    assert not HouseholdModel.objects.exists()


@pytest.mark.parametrize('content', ['Nom;Places\nFamille Agbéko;3\n'.encode('cp1252'),
                                     '\ufeffNom,Places\r\nFamille Agbéko,3\r\n'.encode()])
def test_a_csv_list_whatever_its_encoding(admin, event, content):
    assert send(admin, event, content, 'liste.csv', save='1').status_code == 200
    assert HouseholdModel.objects.get().name == 'Famille Agbéko'


@pytest.mark.parametrize('content', [b'', b'PK\x03\x04broken', b'\x00\x01\x02', b'a;b\n1;2\n', b'Nom;Places\n'])
def test_an_unreadable_file_is_explained(admin, event, content):
    refused = send(admin, event, content)
    assert refused.status_code == 400 and refused.data['file']


def test_the_file_to_fill_in_can_be_sent_back(admin, event):
    file = admin.get(f'{ADMIN}{event.pk}/guests/file/')
    book = load_workbook(io.BytesIO(file.content))
    for column, value in enumerate(['Famille Mensah', 4, '90123456', 'oui', 'Efua', '+33612345678', '', 'Escaliers'], 1):
        book.worksheets[0].cell(2, column, value)
    buffer = io.BytesIO()
    book.save(buffer)
    assert send(admin, event, buffer.getvalue(), save='1').status_code == 200
    saved = HouseholdModel.objects.get()
    assert (saved.places, saved.no_smartphone, saved.helper_name, saved.helper_phone) == (4, True, 'Efua', '+33612345678')


def test_the_list_is_erased_thirty_days_after_the_event(admin, event):
    invite(admin, event)
    note(admin, event, HouseholdModel.objects.get(), 2)
    recent = make_event()
    HouseholdModel.objects.create(event=recent, name='Récent', places=1, token=uuid.uuid4().hex)
    EventMomentModel.objects.filter(event=event).update(starts_at=timezone.now() - timedelta(days=32),
                                                        ends_at=timezone.now() - timedelta(days=31))
    assert api.passe()['foyers_billetterie_effaces'] == 1
    assert HouseholdModel.objects.get().name == 'Récent'
    assert PassModel.objects.get().holder == ''
    assert api.passe()['foyers_billetterie_effaces'] == 0


def test_the_deadline_is_before_the_event(admin, event):
    url = f'{ADMIN}{event.pk}/guests/'
    soon = timezone.now() + timedelta(hours=1)
    assert admin.patch(url, {'answers_until': soon.isoformat()}, format='json').data['answers_until'] == soon
    late = admin.patch(url, {'answers_until': (soon + timedelta(days=9)).isoformat()}, format='json')
    assert late.status_code == 400
