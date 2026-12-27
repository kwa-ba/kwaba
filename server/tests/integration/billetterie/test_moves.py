"""ADR-078: date or place changed after the publication, and who is told."""
import smtplib
import uuid
from datetime import timedelta

import pytest
from django.core import mail
from django.core.files.base import ContentFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie import api
from apps.billetterie.infrastructure import mailing
from apps.billetterie.infrastructure.container import order_service
from apps.billetterie.models import EventModel, HouseholdModel, OrderModel, PassModel, RideModel, VoiceModel
from tests.integration.billetterie.test_entrance import call, phone
from tests.integration.billetterie.test_guests import ADMIN, invite, make_event, note
from tests.integration.billetterie.test_orders import DETAILS, EVENTS, ORDERS, make_category, order

KEY = 'a' * 64


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


@pytest.fixture(autouse=True)
def no_pause(settings):
    settings.PAIEMENTS_PAUSE_EMAIL = 0


def move(admin, event, *, days=0, hours=0, place=None):
    shift = timedelta(days=days, hours=hours)
    return admin.post(f'{ADMIN}{event.pk}/move/', {'moments': [
        {'id': str(m.pk), 'starts_at': (m.starts_at + shift).isoformat(), 'ends_at': (m.ends_at + shift).isoformat(),
         'place': place or m.place} for m in event.moments.all()]}, format='json')


def buy(category, price=15000, **details):
    category.price = price
    category.save()
    token = order(category).data['token']
    url = f'{ORDERS}{token}/'
    assert APIClient().patch(url, {**DETAILS, **details}, format='json').status_code == 200
    if price:
        order_service().confirm(token, 'pay-1')
    # The tickets have already left: see test_ticket_emails.py
    OrderModel.objects.filter(token=token).update(sent_at=timezone.now())
    return url


def pdfs(message) -> list:
    return [a for a in message.attachments if a[2] == 'application/pdf']


def card(household, key=KEY):
    return APIClient().post(f'/api/v1/billetterie/invitations/{household.token}/', {'phone': key}, format='json').data


# Rules

def test_only_the_date_and_the_place_of_a_published_event_to_come(admin, db):
    event = make_category().moment.event
    moment = event.moments.get()
    assert move(admin, event).status_code == 400
    assert move(admin, event, days=-30).status_code == 400
    url = f'{ADMIN}{event.pk}/move/'
    one = {'id': str(moment.pk), 'starts_at': moment.starts_at, 'ends_at': moment.starts_at, 'place': 'Lomé'}
    assert admin.post(url, {'moments': [one]}, format='json').status_code == 400
    assert admin.post(url, {'moments': [{**one, 'id': str(uuid.uuid4())}]}, format='json').status_code == 400
    assert admin.post(url, {}, format='json').status_code == 400

    done = move(admin, event, days=7, place='  Palais   des Congrès ')
    assert done.status_code == 200, done.data
    assert done.data['moments'][0]['place'] == 'Palais des Congrès'
    assert done.data['moments'][0]['categories'][0]['price'] == 15000
    [former] = done.data['warnings']['moments']
    assert (former['place'], former['date_changed'], former['place_changed']) == ('Lomé', True, True)
    assert APIClient().get(f'{EVENTS}{event.pk}/').data['moments'][0]['starts_at'] == moment.starts_at + timedelta(days=7)

    EventModel.objects.update(status='draft')
    assert move(admin, event, days=7).status_code == 409
    EventModel.objects.update(status='cancelled')
    assert move(admin, event, days=7).status_code == 409


def test_a_moment_started_or_with_people_in_does_not_move(admin, db):
    event = make_event()
    invite(admin, event)
    note(admin, event, HouseholdModel.objects.get(), 3)
    call(phone(event), 'entries', event, pass_id=str(PassModel.objects.get().pk), count=1, how='name')
    refused = move(admin, event, days=7)
    assert refused.status_code == 409 and 'déjà entrées' in refused.data['detail']

    started = make_event(start=timezone.now() - timedelta(hours=1))
    assert move(admin, started, days=7).status_code == 409


def test_only_the_team_of_the_ticketing(client_for, make_user, db):
    event = make_event()
    assert move(APIClient(), event, days=7).status_code in (401, 403)
    assert move(client_for(make_user(role='admin', admin_sections=['finance'])), event, days=7).status_code == 403


# Guests

def test_each_household_is_told_once_and_its_code_stays(admin, db):
    event = make_event(start=timezone.now() + timedelta(days=40))
    for name in ('Mensah', 'Koffi', 'Pas envoyée'):
        invite(admin, event, name, 2)
    mensah, koffi, unsent = (HouseholdModel.objects.get(name=n) for n in ('Mensah', 'Koffi', 'Pas envoyée'))
    note(admin, event, mensah, 2)
    admin.post(f'{ADMIN}{event.pk}/guests/{koffi.pk}/sent/')
    code = PassModel.objects.get().code

    done = move(admin, event, days=7)
    assert done.data['warnings']['households'] == 2
    url = f'{ADMIN}{event.pk}/guests/'
    told = {h['name']: h['to_warn'] for h in admin.get(url).data['households']}
    assert told == {'Mensah': True, 'Koffi': True, 'Pas envoyée': False}
    assert PassModel.objects.get().code == code and not PassModel.objects.get().cancelled

    # Called by the team
    called = admin.post(f'{url}{koffi.pk}/warned/')
    assert not next(h for h in called.data['households'] if h['name'] == 'Koffi')['to_warn']
    # Opens the card: it says what changed, and still does the next time
    for _ in range(2):
        shown = card(mensah)
        assert shown['news'][0]['date_changed'] and not shown['news'][0]['place_changed']
    assert not any(h['to_warn'] for h in admin.get(url).data['households'])
    assert card(unsent)['news'] == []


def test_another_phone_neither_reads_the_news_nor_counts_as_told(admin, db):
    event = make_event(start=timezone.now() + timedelta(days=40))
    invite(admin, event)
    household = HouseholdModel.objects.get()
    note(admin, event, household, 2)
    assert card(household)['state'] == 'open'
    move(admin, event, days=7)
    assert 'news' not in card(household, 'b' * 64)
    assert admin.get(f'{ADMIN}{event.pk}/guests/').data['households'][0]['to_warn']


def test_moved_back_before_being_told_nothing_to_say(admin, db):
    event = make_event(start=timezone.now() + timedelta(days=40))
    invite(admin, event)
    note(admin, event, HouseholdModel.objects.get(), 2)
    assert move(admin, event, days=7).data['warnings']['households'] == 1
    assert move(admin, event, days=-7).data['warnings']['households'] == 0


def test_a_new_date_reopens_the_answers_but_a_new_place_does_not(admin, db):
    event = make_event(start=timezone.now() + timedelta(days=10))
    EventModel.objects.update(answers_until=timezone.now() - timedelta(days=1))
    invite(admin, event)
    household = HouseholdModel.objects.get()
    note(admin, event, household, 2)
    move(admin, event, place='Kpalimé')
    assert not card(household)['can_answer']
    move(admin, event, days=1)
    shown = card(household)
    assert shown['can_answer'] and shown['answers_until'] < event.moments.get().starts_at
    # A deadline that still makes sense is kept
    kept = shown['answers_until']
    move(admin, event, days=3)
    assert card(household)['answers_until'] == kept


def test_a_recording_that_says_the_former_date_is_no_longer_played(admin, db):
    event = make_event(start=timezone.now() + timedelta(days=40))
    invite(admin, event)
    voice = VoiceModel(event=event, language='ee')
    voice.file.save('x.mp3', ContentFile(b'ID3'), save=True)
    household = HouseholdModel.objects.get()
    assert len(card(household)['voices']) == 1
    assert admin.get(f'{ADMIN}{event.pk}/').data['voices'][0]['outdated'] is False
    move(admin, event, days=7)
    assert card(household)['voices'] == []
    assert admin.get(f'{ADMIN}{event.pk}/').data['voices'][0]['outdated'] is True
    voice.file.delete()


def test_after_a_cancellation_the_list_stays_open_to_tell_the_guests(admin, db):
    event = make_event()
    invite(admin, event)
    household = HouseholdModel.objects.get()
    note(admin, event, household, 2)
    card(household)
    cancelled = admin.post(f'{ADMIN}{event.pk}/cancellation/', {'motif': 'Salle inondée'}, format='json')
    assert cancelled.data['warnings']['households'] == 1
    url = f'{ADMIN}{event.pk}/guests/'
    assert admin.get(url).data['households'][0]['to_warn']
    assert not admin.post(f'{url}{household.pk}/warned/').data['households'][0]['to_warn']
    assert invite(admin, event, 'Autre').status_code == 409


# Buyers

def test_the_buyers_get_one_email_in_their_language(admin, db):
    category = make_category(quantity=5)
    event = category.moment.event
    buy(category)
    buy(category, email='john@example.com')
    OrderModel.objects.filter(email='john@example.com').update(language='en')
    order(category)
    assert move(admin, event, days=7, place='Kpalimé').data['warnings']['buyers'] == 2
    assert api.passe()['acheteurs_billetterie_prevenus'] == 2
    french, english = sorted(mail.outbox, key=lambda m: m.to)
    assert french.subject == 'Nouvelle date et nouveau lieu : Soirée' and 'restent valables' in french.body
    assert 'Kpalimé' in french.body and 'remboursement' in french.body
    # The PDF of the ticket says the new date
    assert [name for name, *_ in pdfs(french)] == [f'billet-{PassModel.objects.get(order__email="ama@exemple.com").number}.pdf']
    assert english.subject.startswith('New date and new place') and '/en/evenements/commande/' in english.body
    assert api.passe()['acheteurs_billetterie_prevenus'] == 0
    assert admin.get(f'{ADMIN}{event.pk}/').data['warnings']['buyers'] == 0
    # One that buys now knows the new date
    buy(category)
    assert api.passe()['acheteurs_billetterie_prevenus'] == 0


def test_a_cancellation_is_told_too_with_the_refund_only_when_paid(admin, db):
    category = make_category()
    buy(category)
    buy(category, price=0, email='free@example.com')
    admin.post(f'{ADMIN}{category.moment.event_id}/cancellation/', {'motif': 'Pluie'}, format='json')
    assert api.passe()['acheteurs_billetterie_prevenus'] == 2
    paid, free = sorted(mail.outbox, key=lambda m: m.to)
    assert '15\u202f000' in paid.body.replace(' ', '\u202f').replace('\xa0', '\u202f') and 'Pluie' not in paid.body
    assert 'remboursé' not in free.body


def test_an_email_that_does_not_arrive_is_given_to_the_team(admin, db, monkeypatch):
    category = make_category()
    buy(category)
    move(admin, category.moment.event, days=7)
    answers = iter([OSError('down'), smtplib.SMTPRecipientsRefused({})])

    def fail(**values):
        raise next(answers)

    monkeypatch.setattr(mailing, 'send_mail', fail)
    url = f'{ADMIN}{category.moment.event_id}/'
    assert api.passe()['acheteurs_billetterie_prevenus'] == 0
    assert admin.get(url).data['warnings']['to_call'] == []
    api.passe()
    found = admin.get(url).data['warnings']
    assert found['buyers'] == 1 and found['to_call'][0]['phone'] == '+22890123456'


def test_a_new_day_gives_thirty_days_to_be_refunded(admin, db):
    category = make_category(quantity=1)
    url = buy(category)
    refund = f'{url}refund/'
    assert APIClient().post(refund).data == {'code': 'no_refund'}
    # An hour the same day is told, but gives no refund
    noon = category.moment.starts_at.replace(hour=12)
    category.moment.event.moments.update(starts_at=noon, ends_at=noon + timedelta(hours=6))
    move(admin, category.moment.event, hours=1)
    assert APIClient().get(url).data['change']['date_changed']
    assert APIClient().post(refund).data == {'code': 'no_refund'}
    move(admin, category.moment.event, days=20)
    change = APIClient().get(url).data['change']
    assert change['day_changed'] and change['refund_until'] > timezone.now() + timedelta(days=29)
    ticket = APIClient().get(url).data['tickets'][0]['token']
    assert APIClient().get(f'/api/v1/billetterie/tickets/{ticket}/').data['change']['date_changed']

    done = APIClient().post(refund)
    assert (done.data['status'], done.data['refund_asked']) == ('refund_due', True)
    assert PassModel.objects.get().cancelled
    assert APIClient().post(refund).status_code == 200
    # The place is on sale again, and this buyer is no longer told anything
    assert order(category).status_code == 201
    assert api.passe()['acheteurs_billetterie_prevenus'] == 0


def test_no_refund_once_the_thirty_days_are_over_nor_for_a_used_ticket(admin, db):
    category = make_category()
    event = category.moment.event
    url = buy(category)
    move(admin, event, days=60)
    change = event.changes.get()
    change.made_at -= timedelta(days=31)
    change.save()
    OrderModel.objects.update(expires_at=timezone.now() - timedelta(days=40))
    assert APIClient().get(url).data['change']['refund_until'] is None
    assert APIClient().post(f'{url}refund/').status_code == 409
    change.made_at += timedelta(days=30)
    change.save()
    moment = event.moments.get()
    moment.starts_at = timezone.now() + timedelta(hours=2)
    moment.save()
    call(phone(event), 'entries', event, pass_id=str(PassModel.objects.get().pk), count=1, how='name')
    assert APIClient().post(f'{url}refund/').data == {'code': 'used'}


def test_the_rides_booked_for_the_former_hour_are_shown_to_the_team(admin, db):
    event = make_category().moment.event
    start = event.moments.get().starts_at
    api.add_ride(event_id=event.pk, journey_id=uuid.uuid4(), direction='outward', provider='transfer',
                 booking_id=uuid.uuid4(), starts_at=start, price=4000, driver_share=3400)
    assert RideModel.objects.count() == 1
    assert move(admin, event, days=7).data['warnings']['rides'] == 1
