"""ADR-060: what the agent checks of the offers, and how a correction sends an offer back to the agent."""
import uuid

import pytest

from apps.evasion.application.check_service import CheckService
from apps.evasion.domain.entities import Offer
from apps.evasion.domain.exceptions import CheckRefused

from .fakes import NATURE_FORM, NOW, SEASIDE_FORM, FixedClock, MemoryForms, MemoryOffers

AGENT = uuid.uuid4()
GUIDED = {'first_aid_kit': True, 'guide_included': True, 'guide_name': 'Komi', 'guide_phone': '+22890000000',
          'trail_photos': ['p1']}


def _offer(listing_id, collection='seaside', **fields):
    return Offer(listing_id=listing_id, collection=collection, zone='aneho', country='TG', form_version=1,
                 data=fields.pop('data', {'beach_access_on_foot': True, 'board_type': 'room_only'}), **fields)


def _service(*offers, minutes=20):
    repository = MemoryOffers()
    for offer in offers:
        repository.save(offer)
    return CheckService(offers=repository, forms=MemoryForms(SEASIDE_FORM, NATURE_FORM), clock=FixedClock(),
                        offer_minutes=lambda: minutes)


def test_each_offer_to_check_on_site_lengthens_the_visit():
    listing, other = uuid.uuid4(), uuid.uuid4()
    service = _service(_offer(listing), _offer(listing, 'nature_forest', data=GUIDED),
                       _offer(listing, 'culture_traditions', status='verified'),
                       _offer(other, recheck_mode='remote'))

    assert service.extra_minutes([listing]) == 40
    assert service.extra_minutes([other]) == 0  # checked remotely
    assert _service(_offer(listing), minutes=0).extra_minutes([listing]) == 0


def test_offers_removed_or_to_review_are_not_checked():
    listing = uuid.uuid4()
    service = _service(_offer(listing, removed_at=NOW), _offer(listing, 'nature_forest', needs_review=True))

    assert service.extra_minutes([listing]) == 0
    assert service.pending() == {}


def test_a_listing_is_visited_as_soon_as_one_offer_asks_for_it():
    listing, remote_only = uuid.uuid4(), uuid.uuid4()
    service = _service(_offer(listing, recheck_mode='remote'), _offer(listing, 'nature_forest', data=GUIDED),
                       _offer(remote_only, recheck_mode='remote'))

    assert service.pending() == {str(listing): 'visit', str(remote_only): 'remote'}


def test_the_agent_verifies_or_explains_what_is_not_compliant():
    listing = uuid.uuid4()
    service = _service(_offer(listing), _offer(listing, 'nature_forest', data=GUIDED))

    with pytest.raises(CheckRefused) as refusal:
        service.record(listing, {'seaside': {'compliant': True}, 'nature_forest': {'compliant': False, 'note': 'non'}},
                       AGENT)
    assert refusal.value.errors == {'nature_forest': 'note_too_short'}
    assert service.offers.get(listing, 'seaside').status == 'declared'  # nothing saved

    service.record(listing, {'seaside': {'compliant': True},
                             'nature_forest': {'compliant': False, 'note': 'Pas de trousse de secours.'}}, AGENT)
    seaside, nature = service.offers.get(listing, 'seaside'), service.offers.get(listing, 'nature_forest')
    assert (seaside.status, seaside.checked_by_id, seaside.checked_at) == ('verified', AGENT, NOW)
    assert (nature.status, nature.check_note) == ('non_compliant', 'Pas de trousse de secours.')
    with pytest.raises(CheckRefused, match='not_to_check'):
        service.record(listing, {'seaside': {'compliant': True}}, AGENT)


def test_a_change_of_remote_fields_only_is_checked_remotely():
    offer = _offer(uuid.uuid4(), 'nature_forest', data=GUIDED, status='verified')

    offer.replace_answers(NATURE_FORM, {**GUIDED, 'guide_phone': '+22891000000'})
    assert (offer.status, offer.recheck_mode) == ('declared', 'remote')

    offer.status = 'verified'
    offer.replace_answers(NATURE_FORM, {**GUIDED, 'guide_included': False})
    assert (offer.status, offer.recheck_mode) == ('declared', 'visit')


def test_a_corrected_non_compliant_offer_goes_back_to_the_agent():
    offer = _offer(uuid.uuid4(), status='non_compliant', check_note='Pas de plage.')

    offer.replace_answers(SEASIDE_FORM, offer.data)

    assert (offer.status, offer.recheck_mode) == ('declared', 'visit')
