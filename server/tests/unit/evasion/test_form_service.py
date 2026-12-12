import uuid

import pytest

from apps.evasion.application.form_service import FormService
from apps.evasion.domain.entities import Offer
from apps.evasion.domain.exceptions import CatalogRefused

from .fakes import NOW, SEASIDE_FORM, FixedClock, MemoryCollections, MemoryForms, MemoryOffers, seaside_collection

NEW_FIELDS = [
    {'code': 'beach_access_on_foot', 'label': {'fr': 'Plage à pied'}, 'type': 'yes_no', 'required': True,
     'disqualifying': True, 'agent_check': 'visit'},
    {'code': 'board_type', 'label': {'fr': 'Formule'}, 'type': 'choice', 'required': True,
     'options': {'choices': [{'code': 'room_only'}]}},
    {'code': 'lifeguards_hours', 'label': {'fr': 'Horaires des maîtres-nageurs'}, 'type': 'text', 'required': True},
]


def _service(*offers):
    repository = MemoryOffers()
    for offer in offers:
        repository.save(offer)
    return FormService(forms=MemoryForms(SEASIDE_FORM), collections=MemoryCollections(seaside_collection()),
                       offers=repository, clock=FixedClock())


def _offer(data):
    return Offer(listing_id=uuid.uuid4(), collection='seaside', zone='aneho', country='TG', form_version=1,
                 data=data, status='verified')


def test_a_new_version_is_for_new_offers_only():
    complete = _offer({'beach_access_on_foot': True, 'board_type': 'room_only'})
    service = _service(complete)

    version = service.publish('seaside', NEW_FIELDS)

    assert (version.number, version.published_at, len(version.fields)) == (2, NOW, 3)
    assert service.offers.get(complete.listing_id, 'seaside').form_version == 1
    assert service.offers_on_older_versions('seaside') == 1


def test_applying_it_keeps_the_answers_and_marks_incomplete_offers_to_review():
    complete = _offer({'beach_access_on_foot': True, 'board_type': 'room_only', 'lifeguards_hours': '9h-18h'})
    incomplete = _offer({'beach_access_on_foot': True, 'board_type': 'room_only'})
    service = _service(complete, incomplete)
    service.publish('seaside', NEW_FIELDS)

    assert service.apply_to_existing('seaside') == (2, 1)
    assert not service.offers.get(complete.listing_id, 'seaside').needs_review
    moved = service.offers.get(incomplete.listing_id, 'seaside')
    assert (moved.form_version, moved.needs_review, moved.review_reason) == (2, True, 'form_changed')
    assert service.offers_on_older_versions('seaside') == 0


def test_wrong_definitions_are_refused():
    with pytest.raises(CatalogRefused) as refusal:
        _service().publish('seaside', [{'code': 'x1', 'label': {'fr': 'X'}, 'type': 'color'}])
    assert 'x1' in refusal.value.errors
    with pytest.raises(CatalogRefused):
        _service().publish('seaside', [])
    assert _service().publish('unknown', NEW_FIELDS) is None
