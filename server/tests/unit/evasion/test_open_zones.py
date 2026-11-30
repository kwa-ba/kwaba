from shared.coastal_zones.api import SEASIDE_ZONES, ZONES, is_seaside_zone


def test_greater_lome_is_a_zone_but_not_a_seaside_one():
    assert 'grand_lome' in ZONES
    assert not is_seaside_zone('grand_lome')
    assert all(is_seaside_zone(zone) for zone in SEASIDE_ZONES)
