"""EVA-01: the migration of the module is reversible and never touches the listings."""
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

TABLE = 'evasion_evasionoffermodel'


def _migrate(target):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate([target])


def _tables():
    return connection.introspection.table_names()


def test_reverse_migration_drops_the_table_and_keeps_the_listings(make_hebergement):
    listing = make_hebergement()
    listing_columns = {c.name for c in connection.introspection.get_table_description(
        connection.cursor(), 'hebergements_hebergementmodel')}

    _migrate(('evasion', None))
    assert TABLE not in _tables()

    _migrate(('evasion', '0001_evasion_offer'))
    assert TABLE in _tables()
    assert listing_columns == {c.name for c in connection.introspection.get_table_description(
        connection.cursor(), 'hebergements_hebergementmodel')}
    assert type(listing).tous.filter(pk=listing.pk).exists()
