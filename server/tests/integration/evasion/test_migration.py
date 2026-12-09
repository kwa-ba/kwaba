"""EVA-01, ADR-058: the migrations of the module are reversible and never touch the listings."""
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

TABLE = 'evasion_evasionoffermodel'


def _migrate(target):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate([target])
    return executor.loader.project_state([target]).apps if target[1] else None


def _tables():
    return connection.introspection.table_names()


def _listing_columns():
    return {c.name for c in connection.introspection.get_table_description(
        connection.cursor(), 'hebergements_hebergementmodel')}


def test_reverse_migration_drops_the_table_and_keeps_the_listings(make_hebergement):
    listing = make_hebergement()
    listing_columns = _listing_columns()

    _migrate(('evasion', None))
    assert TABLE not in _tables()

    _migrate(('evasion', '0001_evasion_offer'))
    assert TABLE in _tables()
    assert listing_columns == _listing_columns()
    assert type(listing).tous.filter(pk=listing.pk).exists()


def test_the_catalog_migration_keeps_the_seaside_switches_both_ways(make_hebergement):
    listing = make_hebergement()
    old = _migrate(('evasion', '0002_zones_and_removal'))
    old.get_model('evasion', 'EvasionZoneModel').objects.filter(code='baguida').update(is_open=False)

    new = _migrate(('evasion', '0003_collections_zones_openings'))
    openings = new.get_model('evasion', 'EvasionZoneOpeningModel').objects
    assert not openings.get(collection_id='seaside', zone_id='baguida').is_open
    assert openings.get(collection_id='seaside', zone_id='aneho').is_open
    assert not openings.filter(collection_id='nature_forest').exists()
    collections = new.get_model('evasion', 'EvasionCollectionModel').objects
    assert dict(collections.values_list('code', 'state')) == {
        'seaside': 'active', 'nature_forest': 'draft', 'culture_traditions': 'draft'}

    old = _migrate(('evasion', '0002_zones_and_removal'))
    zones = old.get_model('evasion', 'EvasionZoneModel').objects
    assert dict(zones.values_list('code', 'is_open')) == {
        'lome_beach': True, 'baguida': False, 'avepozo': True, 'agbodrafo': True, 'aneho': True}
    assert type(listing).tous.filter(pk=listing.pk).exists()

    _migrate(('evasion', '0003_collections_zones_openings'))
