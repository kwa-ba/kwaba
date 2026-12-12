"""ADR-058: collections, zones, localities, notices and openings in the back-office."""
import pytest

from apps.evasion.models import EvasionCollectionModel, EvasionZoneOpeningModel
from shared.activity.infrastructure.persistence.models import ActivityEntryModel

ADMIN = '/api/v1/admin/evasion/'


@pytest.fixture
def super_admin(client_for, make_user):
    return client_for(make_user(role='admin', is_superuser=True, is_staff=True, first_name='Godwin', last_name='Kpoglo'))


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['evasion'], first_name='Afi', last_name='Mensah'))


def test_collections_by_position_with_their_translations(admin):
    response = admin.get(f'{ADMIN}collections/')

    assert response.status_code == 200
    assert [c['code'] for c in response.data['results']] == ['seaside', 'nature_forest', 'culture_traditions']
    assert response.data['results'][1]['name'] == {'fr': 'Nature et forêt', 'en': 'Nature and forest'}
    assert response.data['can_switch_zones'] is False


def test_the_team_creates_a_draft_then_activates_it(admin):
    created = admin.post(f'{ADMIN}collections/', {'code': 'lakes', 'name': {'fr': 'Lacs'},
                                                  'accepted_listing_types': ['auberge']}, format='json')
    assert created.status_code == 201
    assert created.data['state'] == 'draft'

    refused = admin.patch(f'{ADMIN}collections/lakes/', {'state': 'active'}, format='json')
    assert refused.status_code == 400
    assert 'state' in refused.data

    response = admin.patch(f'{ADMIN}collections/lakes/', {
        'tagline': {'fr': 'Au bord des lacs'}, 'presentation': {'fr': 'Pour les logements au bord des lacs.'},
        'state': 'active'}, format='json')
    assert response.status_code == 200
    assert EvasionCollectionModel.objects.get(code='lakes').state == 'active'
    assert ActivityEntryModel.objects.filter(action='evasion_collection_saved').count() == 2


def test_the_internal_note_records_its_author(admin):
    response = admin.put(f'{ADMIN}collections/nature_forest/note/', {'text': 'Appeler le guide avant la visite.'},
                         format='json')

    assert response.status_code == 200
    assert response.data['internal_note']['text'] == 'Appeler le guide avant la visite.'
    assert response.data['internal_note']['updated_by'] == 'Afi M.'


def test_only_a_super_admin_opens_a_zone_for_a_collection(admin, super_admin):
    url = f'{ADMIN}collections/nature_forest/openings/plateaux/'
    assert admin.patch(url, {'is_open': True}, format='json').status_code == 403

    response = super_admin.patch(url, {'is_open': True}, format='json')

    assert response.status_code == 200
    row = next(r for r in response.data['results'] if r['zone'] == 'plateaux')
    assert (row['is_open'], row['updated_by']) == (True, 'Godwin K.')
    assert EvasionZoneOpeningModel.objects.get(collection_id='nature_forest', zone_id='plateaux').is_open
    assert not EvasionZoneOpeningModel.objects.filter(collection_id='seaside', zone_id='plateaux').exists()
    assert super_admin.patch(f'{ADMIN}collections/nature_forest/openings/dakar/', {'is_open': True},
                             format='json').status_code == 404


def test_the_team_creates_a_zone_and_sets_its_localities_and_notice(admin):
    created = admin.post(f'{ADMIN}zones/', {'code': 'grand_popo', 'country': 'BJ', 'name': {'fr': 'Grand-Popo'},
                                            'position': 30}, format='json')
    assert created.status_code == 201

    admin.put(f'{ADMIN}zones/grand_popo/localities/', {'localities': ['Grand-Popo', 'Avlo']}, format='json')
    response = admin.put(f'{ADMIN}zones/grand_popo/notice/',
                         {'kind': 'info', 'text': {'fr': 'Route en travaux.'}}, format='json')

    zone = next(z for z in response.data['zones'] if z['code'] == 'grand_popo')
    assert (zone['country'], zone['localities']) == ('BJ', ['avlo', 'grand popo'])
    assert (zone['notice']['kind'], zone['notice']['updated_by']) == ('info', 'Afi M.')
    assert admin.delete(f'{ADMIN}zones/grand_popo/notice/').status_code == 200


def test_wrong_entries_are_refused_field_by_field(admin):
    response = admin.post(f'{ADMIN}zones/', {'code': 'X', 'country': 'Togo', 'name': {}}, format='json')

    assert response.status_code == 400
    assert set(response.data) == {'code'}
    response = admin.patch(f'{ADMIN}zones/plateaux/', {'country': 'Togo', 'name': {'xx': 'Plateaux'}}, format='json')
    assert set(response.data) == {'country', 'name'}


def test_read_only_admins_read_but_do_not_change(client_for, make_user):
    reader = client_for(make_user(role='admin', admin_lecture_seule=True))

    assert reader.get(f'{ADMIN}collections/').status_code == 200
    assert reader.patch(f'{ADMIN}collections/seaside/', {'icon': 'sun'}, format='json').status_code == 403
