import uuid

import pytest

from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.exceptions import AnswersRefused, OfferRefused, RemovedByTeam
from apps.evasion.domain.places import Zone

from .fakes import NATURE_FORM, NOW, SEASIDE_FORM, coastal_zones, make_service, seaside_collection

HOST = uuid.uuid4()
SEASIDE_ANSWERS = {'beach_access_on_foot': True, 'board_type': 'room_only'}
NATURE = Collection(code='nature_forest', name={'fr': 'Nature'}, tagline={'fr': 'Sentiers'},
                    presentation={'fr': 'Nature.'}, accepted_listing_types=['auberge', 'chambre_hotel'],
                    state='active', position=2)
CULTURE = Collection(code='culture_traditions', name={'fr': 'Culture'}, tagline={'fr': 'Villages'},
                     presentation={'fr': 'Culture.'}, accepted_listing_types=['auberge'], state='active', position=3)
PLATEAUX = Zone(code='plateaux', country='TG', name={'fr': 'Plateaux'}, position=10, localities=['kpalime'])


def _listing(**fields):
    return {'id': uuid.uuid4(), 'host_id': HOST, 'type': 'chambre_hotel', 'petit_dejeuner': 'inclus',
            'city': 'Aného', 'location': '', **fields}


def _aneho_service(*listings, **options):
    zones = [*coastal_zones()]
    zones[-1].localities = ['aneho']
    return make_service(*listings, zones=zones, **options)


def test_open_zones_are_none_while_the_module_is_hidden():
    assert make_service(open_codes=('aneho', 'baguida')).open_zones() == ['baguida', 'aneho']
    assert make_service(module_active=False).open_zones() == []


def test_switching_a_zone_for_bord_de_mer_records_who_and_when():
    service = make_service()
    admin = uuid.uuid4()

    opening = service.switch_zone('aneho', False, admin)

    assert (opening.collection, opening.is_open, opening.updated_by_id, opening.updated_at) == \
        ('seaside', False, admin, NOW)


def test_the_proposal_deduces_the_zone_and_lists_the_possible_collections():
    listing = _listing(type='auberge', city='Kpalimé')
    service = make_service(listing, collections=[seaside_collection(), NATURE, CULTURE], zones=[PLATEAUX],
                           forms=(SEASIDE_FORM, NATURE_FORM), openings=[('nature_forest', 'plateaux')])

    proposal = service.proposal(listing)

    assert (proposal.zone, proposal.zone_deduced) == ('plateaux', True)
    assert [c.code for c, _ in proposal.collections] == ['nature_forest']  # Culture has no form, seaside no type


def test_without_a_match_the_host_chooses_among_open_zones():
    listing = _listing(city='Lomé')
    service = make_service(listing, open_codes=('baguida', 'aneho'))

    proposal = service.proposal(listing)
    assert proposal.zone is None and [z.code for z in proposal.zone_choices] == ['baguida', 'aneho']
    assert proposal.collections == []
    assert [c.code for c, _ in service.proposal(listing, 'aneho').collections] == ['seaside']
    assert service.proposal(listing, 'lome_beach').zone is None  # closed: not a choice


def test_an_offer_is_created_declared_only_when_complete():
    listing = _listing()
    service = _aneho_service(listing)

    with pytest.raises(AnswersRefused) as refusal:
        service.save_offer(listing, 'seaside', {'beach_access_on_foot': False})
    assert refusal.value.errors == {'beach_access_on_foot': 'field_disqualifying'}
    assert service.offer(listing['id'], 'seaside') is None

    offer = service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)
    assert (offer.status, offer.zone, offer.country, offer.form_version) == ('declared', 'aneho', 'TG', 1)


def test_bord_de_mer_rules_cross_the_listing():
    listing = _listing(petit_dejeuner='non_inclus')
    service = _aneho_service(listing)

    with pytest.raises(AnswersRefused) as refusal:
        service.save_offer(listing, 'seaside', {**SEASIDE_ANSWERS, 'board_type': 'half_board'})
    assert refusal.value.errors == {'board_type': 'breakfast_must_be_included'}


def test_a_collection_the_listing_cannot_join_is_refused():
    listing = _listing(type='studio')
    with pytest.raises(OfferRefused, match='collection_not_proposable'):
        _aneho_service(listing).save_offer(listing, 'seaside', SEASIDE_ANSWERS)


def test_a_listing_joins_two_collections_at_most():
    listing = _listing(type='auberge')
    third = Collection(code='lakes', name={'fr': 'Lacs'}, tagline={'fr': 'L'}, presentation={'fr': 'L.'},
                       accepted_listing_types=['auberge'], state='active', position=4)
    forms = tuple(type(SEASIDE_FORM)(collection=c, number=1, fields=[]) for c in ('nature_forest', 'culture_traditions',
                                                                                  'lakes'))
    service = _aneho_service(listing, collections=[NATURE, CULTURE, third], forms=forms,
                             openings=[(c, 'aneho') for c in ('nature_forest', 'culture_traditions', 'lakes')])
    service.save_offer(listing, 'nature_forest', {})
    service.save_offer(listing, 'culture_traditions', {})

    with pytest.raises(OfferRefused, match='too_many_collections'):
        service.save_offer(listing, 'lakes', {})


def test_a_file_must_belong_to_the_listing_and_the_collection():
    listing, other = _listing(type='auberge'), _listing(type='auberge')
    service = _aneho_service(listing, other, collections=[NATURE], forms=(NATURE_FORM,),
                             openings=[('nature_forest', 'aneho')])
    foreign = service.files.add(other['id'], 'nature_forest', 'trail_photos', 'photo', None)

    with pytest.raises(AnswersRefused) as refusal:
        service.save_offer(listing, 'nature_forest', {'first_aid_kit': True, 'trail_photos': [str(foreign.id)]})
    assert refusal.value.errors == {'trail_photos': 'field_unknown_file'}

    own = service.files.add(listing['id'], 'nature_forest', 'trail_photos', 'photo', None)
    offer = service.save_offer(listing, 'nature_forest', {'first_aid_kit': True, 'trail_photos': [str(own.id)]})
    assert offer.data['trail_photos'] == [str(own.id)]


def test_a_draft_keeps_known_answers_and_says_what_is_missing():
    listing = _listing()
    service = _aneho_service(listing)

    draft, missing = service.save_draft(listing, 'seaside', {'board_type': 'breakfast', 'unknown': 1})

    assert draft.data == {'board_type': 'breakfast'}
    assert missing == ['beach_access_on_foot']
    service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)
    assert service.drafts.get(listing['id'], 'seaside') is None


def test_the_host_cannot_delete_an_offer_removed_by_the_team():
    listing = _listing()
    service = _aneho_service(listing)
    service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)
    service.remove_offer(listing['id'], 'seaside', 'Motif', uuid.uuid4())

    with pytest.raises(RemovedByTeam):
        service.delete_by_host(listing['id'], 'seaside')
    offer = service.save_offer(listing, 'seaside', {**SEASIDE_ANSWERS, 'board_type': 'breakfast'})
    assert offer.removal_reason == 'Motif'  # the host corrects, the offer stays out
    service.restore_offer(listing['id'], 'seaside')
    service.delete_by_host(listing['id'], 'seaside')
    assert service.offer(listing['id'], 'seaside') is None


def test_travellers_see_verified_offers_only():
    listing = _listing()
    service = _aneho_service(listing)
    offer = service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)
    assert service.visible_offers([listing['id']]) == []

    offer.status = 'verified'
    service.offers.save(offer)
    assert [o.collection for o in service.visible_offers([listing['id']])] == ['seaside']
    service.switch_zone('aneho', False, uuid.uuid4())
    assert service.visible_offers([listing['id']]) == []


def test_a_listing_moved_or_retyped_puts_its_offers_to_review():
    listing = _listing()
    service = _aneho_service(listing)
    service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)

    marked = service.review_listing({**listing, 'type': 'studio'})

    assert [(o.needs_review, o.review_reason) for o in marked] == [(True, 'type_not_accepted')]
    offer = service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)
    assert not offer.needs_review


def test_a_type_taken_out_of_a_collection_puts_its_offers_to_review():
    listing = _listing(type='residence')
    service = _aneho_service(listing, collections=[seaside_collection(accepted_listing_types=['residence'])])
    service.save_offer(listing, 'seaside', SEASIDE_ANSWERS)

    assert service.review_collection(seaside_collection(accepted_listing_types=['chambre_hotel'])) == 1
    assert service.offer(listing['id'], 'seaside').needs_review
