"""ADR-080: the partners engraved on the crown of an event."""
import pytest
from rest_framework.test import APIClient

from apps.billetterie.models import EventModel

ADMIN = '/api/v1/admin/billetterie/events/'


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


@pytest.fixture
def event(db):
    return EventModel.objects.create(kind='public', title='Soirée', status='published')


def send(client, event, partners):
    return client.put(f'{ADMIN}{event.pk}/partners/', {'partners': partners}, format='json')


def test_the_partners_are_shown_in_their_order_also_once_published(admin, event):
    answer = send(admin, event, ['  Radio   Lagune ', '', 'Banque Horizon'])
    assert answer.status_code == 200
    assert answer.data['partners'] == ['Radio Lagune', 'Banque Horizon']
    assert APIClient().get(f'/api/v1/billetterie/events/{event.pk}/').data['partners'] == ['Radio Lagune', 'Banque Horizon']
    assert send(admin, event, []).data['partners'] == []


@pytest.mark.parametrize('partners', [
    [f'Partenaire {n}' for n in range(7)], ['x' * 25], ['Radio Lagune', 'radio lagune'], 'Radio Lagune', [{'nom': 'x'}], None,
])
def test_what_the_crown_cannot_carry_is_refused(admin, event, partners):
    answer = send(admin, event, partners)
    assert answer.status_code == 400
    assert 'partners' in answer.data
    event.refresh_from_db()
    assert event.partners == []


def test_a_private_event_has_no_partners(admin, event):
    EventModel.objects.update(kind='private')
    assert send(admin, event, ['Radio Lagune']).status_code == 409


def test_only_the_team_changes_the_partners(client_for, make_user, event):
    assert send(client_for(make_user(role='voyageur')), event, ['Radio Lagune']).status_code == 403
