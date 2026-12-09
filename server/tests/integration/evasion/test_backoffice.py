"""ADR-050, ADR-062: the « Kwa-Ba Évasion » section of the back-office."""
import pytest

from apps.evasion.models import EvasionOfferModel
from shared.activity.infrastructure.persistence.models import ActivityEntryModel

from .conftest import close_for_seaside

ADMIN = '/api/v1/admin/evasion/'


@pytest.fixture
def super_admin(client_for, make_user):
    return client_for(make_user(role='admin', is_superuser=True, is_staff=True, first_name='Godwin', last_name='Kpoglo'))


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['evasion']))


@pytest.fixture
def boards(make_user, make_hebergement, make_offer):
    host = make_user(role='hote', first_name='Kossi', last_name='Mensah')
    aneho = make_offer(make_hebergement(host=host, name='Aného Bay Resort', type='residence'),
                       zone='aneho', board_type='all_inclusive', inclusions=['kayak'], supervised_beach=True)
    baguida = make_offer(make_hebergement(host=host, name='Baguida Lodge', type='chambre_hotel'),
                         zone='baguida', board_type='half_board', status='declared',
                         needs_review=True)
    return {'aneho': aneho, 'baguida': baguida}


def _zone(response, code):
    return next(z for z in response.data['zones'] if z['code'] == code)


def test_zones_from_west_to_east_with_their_offers(admin, boards):
    response = admin.get(f'{ADMIN}zones/')

    assert response.status_code == 200
    assert [z['code'] for z in response.data['zones']] == ['lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho',
                                                          'plateaux', 'centrale', 'kara', 'savanes']
    aneho = _zone(response, 'aneho')
    assert {k: aneho[k] for k in ('code', 'name', 'offers_count', 'open_for')} == \
        {'code': 'aneho', 'name': 'Aného', 'offers_count': 1, 'open_for': ['seaside']}
    assert (aneho['country'], aneho['localities'], aneho['notice']) == ('TG', ['aneho', 'glidji'], None)
    assert _zone(response, 'plateaux')['open_for'] == []
    assert 'is_open' not in aneho
    assert response.data['module_active'] is True
    assert response.data['can_edit'] is False


def test_a_zone_no_longer_opens_from_the_zones_screen(super_admin):
    super_admin.patch(f'{ADMIN}zones/aneho/', {'is_open': False}, format='json')

    assert _zone(super_admin.get(f'{ADMIN}zones/'), 'aneho')['open_for'] == ['seaside']


def test_offers_with_their_listing_host_and_zone(admin, boards):
    close_for_seaside('aneho')

    response = admin.get(f'{ADMIN}offers/')

    assert response.status_code == 200
    assert response.data['totals'] == {'total': 2, 'in_closed_zone': 1, 'to_review': 1}
    row = next(r for r in response.data['results'] if r['zone'] == 'aneho')
    assert (row['listing_name'], row['host_name'], row['zone_open'], row['removed']) == \
        ('Aného Bay Resort', 'Kossi M.', False, False)


@pytest.mark.parametrize('params, expected', [
    ({'zone': 'baguida'}, {'Baguida Lodge'}),
    ({'q': 'aného'}, {'Aného Bay Resort'}),
    ({'zone_fermee': 'true'}, {'Aného Bay Resort'}),
    ({'status': 'declared'}, {'Baguida Lodge'}),
    ({'a_revoir': 'true'}, {'Baguida Lodge'}),
    ({'collection': 'nature_forest'}, set()),
])
def test_filters_of_the_offers(admin, boards, params, expected):
    close_for_seaside('aneho')

    names = {r['listing_name'] for r in admin.get(f'{ADMIN}offers/', params).data['results']}

    assert names == expected


def test_detail_of_an_offer_with_the_questions_of_its_version(admin, boards):
    response = admin.get(f"{ADMIN}offers/{boards['aneho'].listing_id}/seaside/")

    assert response.status_code == 200
    assert response.data['data']['inclusions'] == ['kayak']
    assert 'board_type' in [field['code'] for field in response.data['form']['fields']]
    assert (response.data['removal'], response.data['files'], response.data['check_note']) == (None, {}, '')


def test_an_offer_is_no_longer_reached_without_its_collection(admin, boards):
    assert admin.get(f"{ADMIN}offers/{boards['aneho'].listing_id}/").status_code == 404


def test_an_offer_is_reached_through_its_collection(admin, boards):
    listing = boards['aneho'].listing_id

    assert admin.get(f'{ADMIN}offers/{listing}/seaside/').data['data']['board_type'] == 'all_inclusive'
    assert admin.get(f'{ADMIN}offers/{listing}/nature_forest/').status_code == 404
    response = admin.post(f'{ADMIN}offers/{listing}/seaside/removal/', {'motif': 'Prestations non conformes'},
                          format='json')
    assert response.data['removal']['reason'] == 'Prestations non conformes'


def test_removal_needs_a_reason_then_puts_the_offer_out_and_back(admin, boards):
    url = f"{ADMIN}offers/{boards['aneho'].listing_id}/seaside/removal/"

    assert admin.post(url, {'motif': 'non'}, format='json').status_code == 400
    response = admin.post(url, {'motif': 'Prestations non conformes'}, format='json')

    assert response.status_code == 200
    assert response.data['removal']['reason'] == 'Prestations non conformes'
    offer = EvasionOfferModel.objects.get(pk=boards['aneho'].pk)
    assert offer.is_removed and offer.data['board_type'] == 'all_inclusive'  # what the host entered stays
    assert admin.delete(url).data['removal'] is None
    assert not EvasionOfferModel.objects.get(pk=boards['aneho'].pk).is_removed
    actions = set(ActivityEntryModel.objects.values_list('action', flat=True))
    assert {'evasion_offer_removed', 'evasion_offer_restored'} <= actions


def test_the_section_is_closed_to_other_admins_and_read_only_ones(client_for, make_user, boards):
    other = client_for(make_user(role='admin', admin_sections=['avis']))
    reader = client_for(make_user(role='admin', admin_lecture_seule=True))
    url = f"{ADMIN}offers/{boards['aneho'].listing_id}/seaside/removal/"

    assert other.get(f'{ADMIN}zones/').status_code == 403
    assert reader.get(f'{ADMIN}zones/').status_code == 200
    assert reader.post(url, {'motif': 'Prestations non conformes'}, format='json').status_code == 403
