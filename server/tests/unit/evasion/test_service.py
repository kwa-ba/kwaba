import uuid

import pytest

from apps.evasion.domain.exceptions import RemovedByTeam

from .fakes import NOW, make_service

HOST = uuid.uuid4()


def _hotel(**fields):
    return {'id': uuid.uuid4(), 'host_id': HOST, 'type': 'chambre_hotel', 'petit_dejeuner': 'inclus', **fields}


def test_open_zones_are_none_while_the_module_is_hidden():
    assert make_service(open_codes=('aneho', 'baguida')).open_zones() == ['baguida', 'aneho']
    assert make_service(module_active=False).open_zones() == []


def test_switching_a_zone_records_who_and_when():
    service = make_service()
    admin = uuid.uuid4()

    opening = service.switch_zone('aneho', False, admin)

    assert (opening.collection, opening.is_open, opening.updated_by_id, opening.updated_at) == \
        ('seaside', False, admin, NOW)
    assert 'aneho' not in service.switched_open_zones()
    assert service.switch_zone('unknown', True, admin) is None


def test_saving_again_keeps_the_removal_by_the_team():
    listing = _hotel()
    service = make_service(listing)
    service.save_offer(listing, {'coastal_zone': 'aneho', 'board_type': 'room_only'})
    service.remove_offer(listing['id'], 'Formule trompeuse', uuid.uuid4())

    offer = service.save_offer(listing, {'coastal_zone': 'baguida', 'board_type': 'breakfast'})

    assert offer.coastal_zone == 'baguida'
    assert offer.removal_reason == 'Formule trompeuse'


def test_the_host_cannot_delete_an_offer_removed_by_the_team():
    listing = _hotel()
    service = make_service(listing)
    service.save_offer(listing, {'coastal_zone': 'aneho', 'board_type': 'room_only'})
    service.remove_offer(listing['id'], 'Motif', uuid.uuid4())

    with pytest.raises(RemovedByTeam):
        service.delete_by_host(listing['id'])
    service.restore_offer(listing['id'])
    service.delete_by_host(listing['id'])
    assert service.offer_of(listing['id']) is None


def test_the_host_sees_their_offer_in_a_closed_zone_travellers_do_not():
    listing = _hotel()
    service = make_service(listing, open_codes=('baguida',))
    offer = service.save_offer(listing, {'coastal_zone': 'aneho', 'board_type': 'room_only'})

    assert service.can_see(offer, listing, HOST)
    assert not service.can_see(offer, listing, uuid.uuid4())
    assert not service.can_see(offer, listing, None)
