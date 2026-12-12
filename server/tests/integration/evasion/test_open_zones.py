"""ADR-058: the migration opened every seaside zone for Bord de mer only; other collections open zone by zone."""
from apps.evasion.models import EvasionZoneOpeningModel
from shared.coastal_zones.api import SEASIDE_ZONES


def test_the_migration_opens_every_seaside_zone_for_seaside_only():
    assert sorted(EvasionZoneOpeningModel.objects.filter(is_open=True).values_list('collection_id', 'zone_id')) == \
        sorted(('seaside', zone) for zone in SEASIDE_ZONES)
