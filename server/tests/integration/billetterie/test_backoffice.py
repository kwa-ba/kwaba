"""ADR-068: events in the back-office."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.billetterie.models import EventModel, EventMomentModel
from shared.activity.infrastructure.persistence.models import ActivityEntryModel

EVENTS = '/api/v1/admin/billetterie/events/'


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


def moment(**fields) -> dict:
    start = timezone.now() + timedelta(days=30)
    return {'name': 'Réception', 'starts_at': start.isoformat(), 'ends_at': (start + timedelta(hours=6)).isoformat(),
            'place': 'Salle des Palmiers, Lomé', 'capacity': 300, 'reserve': 15, **fields}


@pytest.fixture
def created(admin):
    response = admin.post(EVENTS, {'kind': 'private', 'title': 'Mariage', 'moments': [moment()]}, format='json')
    assert response.status_code == 201, response.data
    return response.data


def test_the_team_creates_a_draft(created):
    assert (created['status'], created['moments'][0]['available']) == ('draft', 285)
    assert EventModel.objects.get().created_by_id is not None
    assert ActivityEntryModel.objects.filter(action='billetterie_event_saved').count() == 1


def test_wrong_entries_are_refused_and_nothing_is_saved(admin):
    response = admin.post(EVENTS, {'kind': 'secret', 'title': 'ab', 'moments': [moment(reserve=300)]}, format='json')

    assert response.status_code == 400
    assert set(response.data) == {'kind', 'title', 'moments'}
    assert not EventModel.objects.exists()


def test_a_draft_is_corrected_and_its_moments_keep_their_id(admin, created):
    kept = created['moments'][0]['id']
    response = admin.patch(f"{EVENTS}{created['id']}/", {
        'moments': [moment(id=kept, capacity=320), moment(name='Mairie', entry_control=False)]}, format='json')

    assert response.status_code == 200
    assert response.data['title'] == 'Mariage'
    assert {m['name']: m['capacity'] for m in response.data['moments']} == {'Réception': 320, 'Mairie': 300}
    assert EventMomentModel.objects.get(name='Réception').pk == EventMomentModel.objects.get(pk=kept).pk


def test_an_incomplete_moment_is_refused_when_correcting(admin, created):
    response = admin.patch(f"{EVENTS}{created['id']}/", {'moments': [{'name': 'Mairie'}]}, format='json')

    assert response.status_code == 400
    assert EventMomentModel.objects.get().name == 'Réception'


def test_a_moment_of_another_event_is_never_changed(admin, created):
    other = admin.post(EVENTS, {'kind': 'public', 'title': 'Concert', 'moments': [moment(name='Concert')]},
                       format='json').data
    stolen = created['moments'][0]['id']
    admin.patch(f"{EVENTS}{other['id']}/", {'moments': [moment(id=stolen, name='Volé')]}, format='json')

    assert EventMomentModel.objects.get(pk=stolen).name == 'Réception'


def test_published_then_no_longer_editable_then_cancelled(admin, created):
    url = f"{EVENTS}{created['id']}/"
    assert admin.post(f'{url}publication/').data['status'] == 'published'
    assert admin.post(f'{url}publication/').status_code == 409
    assert admin.patch(url, {'title': 'Autre titre'}, format='json').status_code == 409

    assert admin.post(f'{url}cancellation/', {'motif': ''}, format='json').status_code == 400
    cancelled = admin.post(f'{url}cancellation/', {'motif': 'Salle fermée'}, format='json')
    assert (cancelled.data['status'], cancelled.data['cancellation_reason']) == ('cancelled', 'Salle fermée')
    assert admin.post(f'{url}cancellation/', {'motif': 'Encore une fois'}, format='json').status_code == 409


def test_the_list_filters_by_kind_and_status(admin, created):
    admin.post(EVENTS, {'kind': 'public', 'title': 'Concert'}, format='json')

    assert admin.get(EVENTS).data['count'] == 2
    assert [e['title'] for e in admin.get(f'{EVENTS}?kind=public').data['results']] == ['Concert']
    assert admin.get(f'{EVENTS}?status=published').data['count'] == 0


def test_an_unknown_event_answers_404(admin):
    url = f'{EVENTS}00000000-0000-0000-0000-000000000000/'
    assert admin.get(url).status_code == 404
    assert admin.post(f'{url}publication/').status_code == 404


def test_closed_to_the_other_sections_to_readers_and_to_the_public(client_for, make_user):
    assert client_for(make_user(role='admin', admin_sections=['evasion'])).get(EVENTS).status_code == 403
    assert client_for(make_user(role='voyageur')).get(EVENTS).status_code == 403
    reader = client_for(make_user(role='admin', admin_lecture_seule=True))
    assert reader.get(EVENTS).status_code == 200
    assert reader.post(EVENTS, {'kind': 'public', 'title': 'Concert'}, format='json').status_code == 403


def test_hidden_module_answers_404(admin, settings):
    settings.MODULES = {**settings.MODULES, 'billetterie': False}
    assert admin.get(EVENTS).status_code == 404
    assert admin.post(EVENTS, {'kind': 'public', 'title': 'Concert'}, format='json').status_code == 404
