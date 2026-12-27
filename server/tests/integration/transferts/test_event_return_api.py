"""ADR-083: a return is offered, quoted and booked from the page of its event; the team opens the offer."""
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.transferts import documents, notifications, services
from apps.transferts.models import TransfertModel
from tests.integration.transferts.returns import END, H, START, book, leave_in, open_returns, pay

NIGHT, EVENING = END, START + H


def url(event):
    return f'/api/v1/transferts/event-returns/{getattr(event, "pk", event)}/'


def admin_url(event):
    return f'/api/v1/admin/transferts/event-returns/{event.pk}/'


def booking(departure=NIGHT, **fields):
    return {'departure': f'{departure:%Y-%m-%dT%H:%M}', 'passengers': 2, 'category': 'berline',
            'destination': 'Agoè, Lomé', 'phone': '+228 90 00 00 01', **fields}


def test_the_offer_says_where_when_and_how_many(event):
    assert APIClient().get(url(event)).data == {'offered': False}
    open_returns(event, 3)
    offer = APIClient().get(url(event)).data
    assert offer == {
        'offered': True, 'place': 'Palais des Congrès, Lomé', 'places_left': 2, 'lead_hours': 24, 'waiting_minutes': 30,
        'first_departure': f'{START:%Y-%m-%dT%H:%M}', 'last_departure': f'{END + 3 * H:%Y-%m-%dT%H:%M}',
        'too_late': False, 'options': [],
        'guarantee': {'late_minutes': 45, 'taxi_cap': 10_000}}


def test_the_quote_includes_the_night_bonus(event):
    open_returns(event, 2)
    prices = {}
    for departure in (EVENING, NIGHT):
        options = APIClient().get(url(event), {'departure': f'{departure:%Y-%m-%dT%H:%M}', 'passengers': 2}).data['options']
        prices[departure] = next((o['prix'], o['night_bonus']) for o in options if o['categorie'] == 'berline')
    assert prices == {EVENING: (10_000, 0), NIGHT: (12_000, 2_000)}
    assert APIClient().get(url(event), {'departure': 'tonight'}).status_code == 400


def test_an_event_about_to_end_is_too_late(make_event, event):
    soon = make_event(start=timezone.now() + timedelta(hours=2))
    open_returns(soon, 2)
    assert APIClient().get(url(soon)).data['too_late'] is True


def test_booking_needs_an_account(event, client_for, make_user):
    open_returns(event, 2)
    assert APIClient().post(url(event), booking(), format='json').status_code == 401

    answer = client_for(make_user()).post(url(event), booking(), format='json')
    assert answer.status_code == 201, answer.data
    assert (answer.data['trip_type'], answer.data['pickup_address']) == ('event_return', 'Palais des Congrès, Lomé')
    assert (answer.data['prix'], answer.data['night_bonus'], answer.data['waiting_minutes']) == (12_000, 2_000, 30)
    assert answer.data['arrivee_locale'] == f'{NIGHT:%Y-%m-%dT%H:%M}'  # the time typed is the time in Lomé


@pytest.mark.parametrize('fields', [{'phone': 'abc'}, {'passengers': 0}, {'category': 'camion'}, {'departure': ''}])
def test_a_wrong_booking_is_refused(event, client_for, make_user, fields):
    open_returns(event, 2)
    answer = client_for(make_user()).post(url(event), {**booking(), **fields}, format='json')
    assert answer.status_code == 400 and list(answer.data) == list(fields)


def test_a_full_offer_refuses_the_next_booking(event, client_for, make_user):
    open_returns(event, 2)
    book(event, make_user())
    answer = client_for(make_user()).post(url(event), booking(), format='json')
    assert answer.status_code == 400 and 'Tous les retours' in answer.data['detail']


def test_no_offer_while_the_ticketing_is_hidden(event, settings):
    open_returns(event, 2)
    settings.MODULES = {**settings.MODULES, 'billetterie': False}
    assert APIClient().get(url(event)).status_code == 404


def test_an_unknown_event_offers_nothing(db):
    assert APIClient().get(url(uuid4())).data == {'offered': False}


def test_the_team_opens_the_returns(event, client_for, make_user):
    admin = client_for(make_user(role='admin'))
    assert admin.get(admin_url(event)).data == {'confirmed_drivers': 0, 'seats': 0, 'booked': 0, 'places_left': 0}
    assert admin.put(admin_url(event), {'confirmed_drivers': 4}, format='json').data['seats'] == 3
    book(event, make_user())
    assert admin.get(admin_url(event)).data == {'confirmed_drivers': 4, 'seats': 3, 'booked': 1, 'places_left': 2}

    refused = admin.put(admin_url(event), {'confirmed_drivers': 0}, format='json')
    assert refused.status_code == 400 and 'au moins 2 chauffeurs' in str(refused.data['detail'])
    assert admin.put(admin_url(event), {'confirmed_drivers': 'beaucoup'}, format='json').status_code == 400
    assert client_for(make_user()).put(admin_url(event), {'confirmed_drivers': 9}, format='json').status_code == 403


@pytest.mark.parametrize('language, words', [
    ('fr', ('Retour confirmé', "30 minutes d'attente", 'Votre chauffeur pour le retour')),
    ('en', ('Return confirmed', '30 minutes of waiting', 'Your driver for the return')),
])
def test_the_emails_speak_of_the_event_not_of_a_flight(event, driver, client_for, make_user, fedapay_client, language, words):
    make_user(role='admin')
    traveller = make_user(language=language)
    open_returns(event, 2)
    ride = book(event, traveller)
    pay(ride, client_for(traveller), fedapay_client)
    services.assigner_chauffeur(ride, driver)
    mail.outbox.clear()
    notifications.envoyer_notifications()

    sent = {tuple(m.to): m for m in mail.outbox}
    assert (driver.email,) in sent
    text = '\n'.join(m.subject + '\n' + m.body for m in mail.outbox)
    assert 'Palais des Congrès' in text and all(word in text for word in words)
    for word in ('aéroport', 'airport', 'vol ', 'flight', 'pancarte'):
        assert word not in text.replace('/admin/transferts', '')


def test_the_voucher_of_a_return_is_drawn(event, make_user, monkeypatch):
    open_returns(event, 2)
    drawn = []
    monkeypatch.setattr(documents.Document, 'bloc', lambda self, title, lines, *a, **k: drawn.append((title, dict(lines))))
    assert documents.bon(book(event, make_user()))[:4] == b'%PDF'
    title, lines = drawn[0]
    assert title == 'Votre retour' and lines['Lieu de départ'] == 'Palais des Congrès, Lomé'
    assert not {'Vol', 'Aéroport'} & set(lines)


def test_a_return_that_left_cannot_be_cancelled(event, client_for, make_user, fedapay_client):
    traveller = make_user()
    open_returns(event, 2)
    ride = book(event, traveller)
    client = client_for(traveller)
    pay(ride, client, fedapay_client)
    leave_in(ride, -H)
    answer = client.delete(f'/api/v1/transferts/{ride.pk}/')
    assert answer.status_code == 400 and "L'heure du départ" in answer.data['detail']
    assert TransfertModel.objects.get().statut == 'confirme'
