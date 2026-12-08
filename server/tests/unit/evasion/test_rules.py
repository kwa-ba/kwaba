import uuid
from datetime import datetime, timezone

import pytest

from apps.evasion.domain import rules
from apps.evasion.domain.collections.seaside import check_listing
from apps.evasion.domain.entities import Offer
from apps.evasion.domain.exceptions import OfferRefused


def _offer(**fields):
    return Offer(listing_id=uuid.uuid4(), coastal_zone='aneho', board_type='room_only', **fields)


def test_selected_codes_keep_the_reference_order():
    assert rules.in_order(('a', 'b', 'c'), ['c', 'a', 'x']) == ['a', 'c']


def test_a_visible_offer_needs_an_open_zone_and_a_published_listing():
    offer = _offer()
    assert rules.is_visible_to_traveller(offer, zone_open=True, listing_published=True)
    assert not rules.is_visible_to_traveller(offer, zone_open=False, listing_published=True)
    assert not rules.is_visible_to_traveller(offer, zone_open=True, listing_published=False)


def test_an_offer_taken_out_by_the_team_is_hidden():
    offer = _offer()
    offer.remove('Formule trompeuse', uuid.uuid4(), datetime(2026, 12, 9, tzinfo=timezone.utc))
    assert not rules.is_visible_to_traveller(offer, zone_open=True, listing_published=True)


def test_seaside_needs_a_structured_establishment():
    with pytest.raises(OfferRefused) as refusal:
        check_listing('villa', 'inclus', 'room_only')
    assert refusal.value.key == 'evasion.listing_type_not_eligible'


def test_a_board_with_breakfast_needs_the_breakfast_included():
    check_listing('chambre_hotel', 'non_inclus', 'room_only')
    with pytest.raises(OfferRefused) as refusal:
        check_listing('chambre_hotel', 'non_inclus', 'half_board')
    assert refusal.value.key == 'evasion.breakfast_must_be_included'
