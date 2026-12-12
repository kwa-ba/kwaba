import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.evasion.management.commands._demo_states import DRAFTS, STATE_OFFERS
from apps.evasion.management.commands.seed_evasion_demo import DEMO_OFFERS
from apps.evasion.infrastructure.lookups.backoffice import listing_name
from apps.evasion.models import EvasionOfferDraftModel, EvasionOfferModel
from shared.coastal_zones.api import SEASIDE_ZONES

from .conftest import LISTINGS


def test_every_coastal_zone_gets_a_demo_board(api_client):
    call_command('seed_demo')
    call_command('seed_evasion_demo')
    call_command('seed_evasion_demo')  # run again: nothing doubled

    assert EvasionOfferModel.objects.count() == len(DEMO_OFFERS) + len(STATE_OFFERS)
    assert set(EvasionOfferModel.objects.values_list('zone_id', flat=True)) == set(SEASIDE_ZONES)
    names = {listing['name'] for listing in api_client.get(LISTINGS, {'collection': 'evasion', 'evasion_collection': 'seaside'}).data['results']}
    assert names == set(DEMO_OFFERS)


def test_other_demo_offers_show_every_state_of_an_offer():
    call_command('seed_demo')
    call_command('seed_evasion_demo')
    call_command('seed_evasion_demo')  # run again: the same states

    states = {listing_name(o.listing_id): (o.status, o.needs_review, o.is_removed)
              for o in EvasionOfferModel.objects.all()}
    assert {name: states[name] for name in STATE_OFFERS} == {
        'Hôtel Baguida Lagune': ('declared', False, False),
        'Auberge des Cocotiers': ('non_compliant', False, False),
        'Résidence Glidji': ('declared', True, False),
        'Villa Rive du Lac': ('verified', False, True),
    }
    assert EvasionOfferModel.objects.get(status='non_compliant').check_note
    assert set(EvasionOfferDraftModel.objects.values_list('collection_id', flat=True)) == {'seaside'}
    assert EvasionOfferDraftModel.objects.count() == len(DRAFTS)


def test_demo_boards_need_the_demo_listings():
    with pytest.raises(CommandError, match='seed_demo'):
        call_command('seed_evasion_demo')


def test_demo_boards_are_refused_in_production(settings):
    settings.FRONTEND_URL = 'https://kwa-ba.com'

    with pytest.raises(CommandError, match='production'):
        call_command('seed_evasion_demo')
