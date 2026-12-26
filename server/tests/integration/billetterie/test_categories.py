"""ADR-068: ticket categories, from the back-office to the public pages."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetterie.models import EventMomentModel, TicketCategoryModel

ADMIN = '/api/v1/admin/billetterie/events/'
PUBLIC = '/api/v1/billetterie/events/'
STANDARD = {'name': 'Standard', 'price': 5000, 'quantity': 200, 'perks': ['Accès à la soirée']}
LOUNGE = {'name': 'Salon Élite', 'price': 150000, 'quantity': 5, 'places': 8, 'max_per_order': 1}


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


def moment(days=30, **fields) -> dict:
    start = timezone.now() + timedelta(days=days)
    return {'name': 'Soirée', 'starts_at': start.isoformat(), 'ends_at': (start + timedelta(hours=6)).isoformat(),
            'place': 'Avépozo', 'capacity': 300, 'reserve': 15, 'categories': [STANDARD, LOUNGE], **fields}


def create(admin, publish=True, **fields) -> dict:
    created = admin.post(ADMIN, {'kind': 'public', 'title': 'Soirée en bord de mer', 'moments': [moment()], **fields},
                         format='json')
    assert created.status_code == 201, created.data
    if publish:
        assert admin.post(f"{ADMIN}{created.data['id']}/publication/").status_code == 200
    return created.data


def test_the_public_page_shows_the_categories_in_order_without_the_figures_of_the_organizer(admin):
    event = create(admin)
    found = APIClient().get(f"{PUBLIC}{event['id']}/").data

    assert [(c['name'], c['price'], c['places']) for c in found['moments'][0]['categories']] == [
        ('Standard', 5000, 1), ('Salon Élite', 150000, 8)]
    shown = set(found) | set(found['moments'][0]) | set(found['moments'][0]['categories'][0])
    assert not shown & {'capacity', 'reserve', 'available', 'quantity', 'created_by_id', 'status'}


def test_categories_are_reordered_corrected_and_removed(admin):
    event = create(admin, publish=False)
    before = event['moments'][0]
    standard, lounge = before['categories']
    sent = moment(id=before['id'], categories=[{**lounge, 'price': 200000}, {**STANDARD, 'name': 'VIP'}])
    after = admin.patch(f"{ADMIN}{event['id']}/", {'moments': [sent]}, format='json').data['moments'][0]

    assert after['id'] == before['id']
    assert [(c['name'], c['price']) for c in after['categories']] == [('Salon Élite', 200000), ('VIP', 5000)]
    assert after['categories'][0]['id'] == lounge['id']
    assert not TicketCategoryModel.objects.filter(pk=standard['id']).exists()


def test_too_many_places_on_sale_are_refused(admin):
    response = admin.post(ADMIN, {'kind': 'public', 'title': 'Concert', 'moments': [
        moment(categories=[{**STANDARD, 'quantity': 286}])]}, format='json')
    assert response.status_code == 400 and 'moments' in response.data


def test_drafts_private_and_cancelled_events_are_hidden(admin):
    draft = create(admin, publish=False)
    private = create(admin, kind='private', moments=[moment(categories=[])])
    cancelled = create(admin)
    admin.post(f"{ADMIN}{cancelled['id']}/cancellation/", {'motif': 'Salle fermée'}, format='json')

    for event in (draft, private, cancelled):
        assert APIClient().get(f"{PUBLIC}{event['id']}/").status_code == 404
    assert APIClient().get(PUBLIC).data['count'] == 0


def test_the_list_shows_the_next_events_first_and_drops_the_past_ones(admin):
    create(admin, title='Plus tard', moments=[moment(days=60)])
    create(admin, title='Bientôt', moments=[moment(days=5), moment(days=6, name='Fin')])
    past = create(admin, title='Passé')
    now = timezone.now()
    EventMomentModel.objects.filter(event_id=past['id']).update(starts_at=now - timedelta(days=2),
                                                                ends_at=now - timedelta(days=1))

    found = APIClient().get(PUBLIC).data
    assert ([e['title'] for e in found['results']], found['count']) == (['Bientôt', 'Plus tard'], 2)


def test_hidden_with_the_module(admin, settings):
    event = create(admin)
    settings.MODULES = {**settings.MODULES, 'billetterie': False}
    assert APIClient().get(PUBLIC).status_code == 404
    assert APIClient().get(f"{PUBLIC}{event['id']}/").status_code == 404
