import uuid
from datetime import datetime, timezone

from apps.evasion.domain import rules
from apps.evasion.domain.collections import cross_rule_errors
from apps.evasion.domain.entities import Offer

from .fakes import NATURE_FORM, SEASIDE_FORM, seaside_collection


def _offer(**fields):
    values = {'listing_id': uuid.uuid4(), 'collection': 'seaside', 'zone': 'aneho', 'country': 'TG',
              'form_version': 1, 'status': 'verified'}
    return Offer(**{**values, **fields})


def _visible(offer, **context):
    return rules.is_visible_to_traveller(offer, **{'collection_active': True, 'zone_open': True,
                                                   'listing_published': True, **context})


def test_only_verified_offers_in_open_zones_of_active_collections_are_visible():
    assert _visible(_offer())
    assert not _visible(_offer(status='declared'))
    assert not _visible(_offer(status='non_compliant'))
    assert not _visible(_offer(), zone_open=False)
    assert not _visible(_offer(), collection_active=False)
    assert not _visible(_offer(), listing_published=False)
    assert not _visible(_offer(needs_review=True))


def test_an_offer_taken_out_by_the_team_is_hidden():
    offer = _offer()
    offer.remove('Formule trompeuse', uuid.uuid4(), datetime(2026, 12, 9, tzinfo=timezone.utc))
    assert not _visible(offer)


def test_proposable_needs_an_active_collection_an_accepted_type_and_an_open_zone():
    seaside = seaside_collection()
    pairs = {('seaside', 'aneho')}

    assert rules.is_proposable(seaside, 'chambre_hotel', 'aneho', pairs)
    assert not rules.is_proposable(seaside, 'studio', 'aneho', pairs)
    assert not rules.is_proposable(seaside, 'chambre_hotel', 'baguida', pairs)
    assert not rules.is_proposable(seaside, 'chambre_hotel', None, pairs)
    assert not rules.is_proposable(seaside_collection(state='draft'), 'chambre_hotel', 'aneho', pairs)


def test_why_an_offer_is_to_review():
    seaside = seaside_collection()
    assert rules.review_reason(seaside, 'studio', 'aneho', {('seaside', 'aneho')}) == rules.TYPE_NOT_ACCEPTED
    assert rules.review_reason(seaside, 'chambre_hotel', 'baguida', {('seaside', 'aneho')}) == rules.ZONE_CLOSED
    assert rules.review_reason(seaside, 'chambre_hotel', 'aneho', {('seaside', 'aneho')}) == ''


def test_a_board_with_breakfast_needs_the_breakfast_included():
    assert cross_rule_errors('seaside', {'petit_dejeuner': 'non_inclus'}, {'board_type': 'half_board'}) == \
        {'board_type': 'breakfast_must_be_included'}
    assert cross_rule_errors('seaside', {'petit_dejeuner': 'inclus'}, {'board_type': 'half_board'}) == {}
    assert cross_rule_errors('nature_forest', {}, {}) == {}


def test_changing_a_checked_field_sends_a_verified_offer_back_to_declared():
    offer = _offer(collection='nature_forest', data={'first_aid_kit': True, 'guide_name': 'A'})

    offer.replace_answers(NATURE_FORM, {'first_aid_kit': True, 'guide_name': 'B'})
    assert (offer.status, offer.recheck_mode) == ('declared', 'remote')

    offer = _offer(collection='nature_forest', data={'first_aid_kit': True, 'guide_name': 'A'})
    offer.replace_answers(NATURE_FORM, {'first_aid_kit': True, 'guide_included': True, 'guide_name': 'B'})
    assert (offer.status, offer.recheck_mode) == ('declared', 'visit')


def test_unchecked_notes_change_nothing():
    offer = _offer(data={'host_notes': 'a'})
    offer.replace_answers(SEASIDE_FORM, {'host_notes': 'b'})
    assert offer.status == 'verified'
