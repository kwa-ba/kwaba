"""ADR-074: colours and QR code of an event."""
import pytest

from apps.billetterie.models import EventModel
from tests.unit.billetterie.test_style import TERRE, changed

ADMIN = '/api/v1/admin/billetterie/events/'


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


@pytest.mark.django_db
def test_the_team_chooses_the_colours_also_once_published(admin):
    event = EventModel.objects.create(kind='private', title='Mariage', status='published')
    assert admin.get(f'{ADMIN}{event.pk}/').data['style'] is None

    saved = admin.put(f'{ADMIN}{event.pk}/style/', TERRE, format='json')
    assert saved.status_code == 200, saved.data
    assert saved.data['style']['code']['initials'] == 'A&K'
    assert admin.get(f'{ADMIN}{event.pk}/').data['style']['colours'][3]['name'] == 'Vert sauge'


@pytest.mark.django_db
def test_a_pale_code_is_refused_and_nothing_changes(admin):
    event = EventModel.objects.create(kind='private', title='Mariage')
    refused = admin.put(f'{ADMIN}{event.pk}/style/', changed(code__dots={'colour': 2, 'shade': 0}), format='json')
    assert refused.status_code == 400 and 'code' in refused.data
    assert admin.put(f'{ADMIN}{event.pk}/style/', [], format='json').status_code == 400
    assert EventModel.objects.get().style == {}
