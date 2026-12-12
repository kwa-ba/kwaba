"""ADR-063: the collections a host is invited to join, while creating a listing and from their space."""
import uuid

from apps.evasion.application.invitation_service import InvitationService
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.entities import Offer

from .fakes import NATURE_FORM, SEASIDE_FORM, coastal_zones, make_service, seaside_collection

HOST = uuid.uuid4()
NATURE = Collection(code='nature_forest', name={'fr': 'Nature'}, tagline={'fr': 'Sentiers'},
                    presentation={'fr': 'Nature.'}, accepted_listing_types=['chambre_hotel'], state='active',
                    position=2)


def _listing(**fields):
    return {'id': uuid.uuid4(), 'host_id': HOST, 'type': 'chambre_hotel', 'city': 'Aného', 'location': '', **fields}


def _invitations(*listings, **options) -> InvitationService:
    zones = coastal_zones()
    zones[-1].localities = ['aneho']
    service = make_service(*listings, zones=zones, **options)
    return InvitationService(catalog=service.catalog, forms=service.forms, offers=service.offers,
                             listings=service.listings)


def _offer(listing, collection='seaside'):
    return Offer(listing_id=listing['id'], collection=collection, zone='aneho', country='TG', form_version=1, data={})


def test_a_place_in_an_open_zone_is_invited_to_its_collections():
    invitation = _invitations().for_place('chambre_hotel', 'Aného', 'Zébé')

    assert invitation.zone == 'aneho'
    assert [c.code for c in invitation.collections] == ['seaside']


def test_the_neighbourhood_can_give_the_zone():
    assert _invitations().for_place('chambre_hotel', 'Lomé', 'Aného').zone == 'aneho'


def test_no_zone_deduced_means_no_invitation():
    invitation = _invitations().for_place('chambre_hotel', 'Kara', '')

    assert (invitation.zone, invitation.collections) == (None, [])


def test_a_type_the_collection_does_not_accept_is_not_invited():
    assert _invitations().for_place('studio', 'Aného', '').collections == []


def test_a_closed_zone_is_not_invited():
    assert _invitations(open_codes=('baguida',)).for_place('chambre_hotel', 'Aného', '').collections == []


def test_a_collection_without_a_form_is_not_invited():
    service = _invitations(collections=[NATURE], openings=[('nature_forest', 'aneho')], forms=())

    assert service.for_place('chambre_hotel', 'Aného', '').collections == []


def test_nothing_is_invited_while_the_module_is_hidden():
    assert _invitations(module_active=False).for_place('chambre_hotel', 'Aného', '').collections == []


def test_the_host_is_invited_for_each_listing_that_could_join():
    aneho, kara = _listing(), _listing(city='Kara')
    other_host = _listing(host_id=uuid.uuid4())

    invited = _invitations(aneho, kara, other_host).for_host(HOST)

    assert {listing_id: [c.code for c in found] for listing_id, found in invited.items()} == {aneho['id']: ['seaside']}


def test_a_collection_already_joined_is_not_invited_again():
    listing = _listing()
    service = _invitations(listing, collections=[NATURE, seaside_collection()], forms=(NATURE_FORM, SEASIDE_FORM),
                           openings=[('nature_forest', 'aneho')])
    service.offers.save(_offer(listing))

    assert [c.code for c in service.for_host(HOST)[listing['id']]] == ['nature_forest']


def test_a_listing_at_its_maximum_of_collections_is_not_invited():
    listing = _listing()
    service = _invitations(listing)
    service.offers.save(_offer(listing))
    service.offers.save(_offer(listing, 'other'))

    assert service.for_host(HOST) == {}

