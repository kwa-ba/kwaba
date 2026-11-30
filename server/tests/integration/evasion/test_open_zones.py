"""ADR-050: a zone is open to travellers when the module is shown and the zone switched open in the back-office."""
from apps.evasion.api import open_zones, switched_open_zones
from apps.evasion.models import EvasionZoneModel
from shared.coastal_zones.api import SEASIDE_ZONES


def test_the_migration_opens_every_seaside_zone():
    assert list(EvasionZoneModel.objects.order_by('code').values_list('code', 'is_open')) == \
        sorted((zone, True) for zone in SEASIDE_ZONES)
    assert open_zones() == list(SEASIDE_ZONES)


def test_closed_zones_are_left_out_in_coast_order():
    EvasionZoneModel.objects.filter(code__in=['baguida', 'avepozo', 'agbodrafo']).update(is_open=False)

    assert open_zones() == ['lome_beach', 'aneho']


def test_no_zone_open_while_the_module_is_hidden(evasion_off):
    assert open_zones() == []
    assert switched_open_zones() == list(SEASIDE_ZONES)
