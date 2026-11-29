import pytest

from apps.evasion.api import open_zones
from shared.coastal_zones.api import SEASIDE_ZONES, ZONES, is_seaside_zone


@pytest.fixture
def evasion_on(settings):
    settings.MODULES = {**settings.MODULES, 'evasion': True}
    return settings


def test_every_seaside_zone_is_open_by_default(evasion_on):
    evasion_on.EVASION_ZONES = []

    assert open_zones() == list(SEASIDE_ZONES)


def test_only_the_configured_zones_open_in_coast_order(evasion_on):
    evasion_on.EVASION_ZONES = ['aneho', 'lome_beach']

    assert open_zones() == ['lome_beach', 'aneho']


def test_unknown_or_inland_codes_open_nothing(evasion_on):
    evasion_on.EVASION_ZONES = ['anecho', 'grand_lome']

    assert open_zones() == []


def test_no_zone_while_the_module_is_hidden(settings):
    settings.MODULES = {**settings.MODULES, 'evasion': False}
    settings.EVASION_ZONES = []

    assert open_zones() == []


def test_greater_lome_is_a_zone_but_not_a_seaside_one():
    assert 'grand_lome' in ZONES
    assert not is_seaside_zone('grand_lome')
    assert all(is_seaside_zone(zone) for zone in SEASIDE_ZONES)
