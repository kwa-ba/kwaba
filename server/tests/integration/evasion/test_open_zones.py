"""ADR-050, ADR-058: a zone is open to travellers for Bord de mer when the module is shown and the zone switched open
for Bord de mer in the back-office."""
from apps.evasion.api import open_zones, switched_open_zones
from apps.evasion.models import EvasionZoneOpeningModel
from shared.coastal_zones.api import SEASIDE_ZONES

from .conftest import close_for_seaside


def test_the_migration_opens_every_seaside_zone_for_seaside_only():
    assert sorted(EvasionZoneOpeningModel.objects.filter(is_open=True).values_list('collection_id', 'zone_id')) == \
        sorted(('seaside', zone) for zone in SEASIDE_ZONES)
    assert open_zones() == list(SEASIDE_ZONES)


def test_closed_zones_are_left_out_in_coast_order():
    close_for_seaside('baguida', 'avepozo', 'agbodrafo')

    assert open_zones() == ['lome_beach', 'aneho']


def test_no_zone_open_while_the_module_is_hidden(evasion_off):
    assert open_zones() == []
    assert switched_open_zones() == list(SEASIDE_ZONES)
