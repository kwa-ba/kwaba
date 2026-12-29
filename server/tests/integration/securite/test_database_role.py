"""Rights of the PostgreSQL role of the API in production (deploy/vps/postgres/roles.sql, ADR-091)."""
from pathlib import Path

import pytest
from django.db import ProgrammingError, connection, transaction

ROLES = Path(__file__).resolve().parents[4] / 'deploy' / 'vps' / 'postgres' / 'roles.sql'
APPEND_ONLY = {'activity_entry', 'contrats_preinscription', 'finance_mouvement', 'finance_parametre_histo',
               'finance_correspondance_histo'}

pytestmark = pytest.mark.django_db


@pytest.fixture
def cursor():
    """Role created as the deployment does, twice (it runs again at each one), and undone with the test."""
    script = ROLES.read_text().replace(":'app_password'", "'only-for-this-test'")
    with connection.cursor() as cursor:
        cursor.execute(script)
        cursor.execute(script)
        yield cursor


def _tables_without(cursor, right: str) -> set[str]:
    cursor.execute("SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'"
                   " AND NOT has_table_privilege('kwaba_app', oid, %s)", [right])
    return {name for (name,) in cursor.fetchall()}


def test_the_application_reads_and_adds_rows_everywhere(cursor):
    assert _tables_without(cursor, 'SELECT') == set()
    assert _tables_without(cursor, 'INSERT') == set()


@pytest.mark.parametrize('right', ['UPDATE', 'DELETE'])
def test_only_the_append_only_tables_are_closed_to_changes(cursor, right):
    assert _tables_without(cursor, right) == APPEND_ONLY


def test_a_table_created_by_a_later_migration_is_open_too(cursor):
    cursor.execute('CREATE TABLE public.later_migration (id serial PRIMARY KEY)')
    cursor.execute('SET LOCAL ROLE kwaba_app')
    cursor.execute('INSERT INTO later_migration DEFAULT VALUES')
    cursor.execute('RESET ROLE')


@pytest.mark.parametrize('statement', [
    'CREATE TABLE public.intruder (id int)',
    'ALTER TABLE users_user ADD COLUMN intruder int',
    'DROP TRIGGER trg_finance_mouvement_ajout_seul ON finance_mouvement',
    'TRUNCATE activity_entry',
    'CREATE ROLE intruder SUPERUSER',
    "COPY (SELECT 1) TO PROGRAM 'true'",
])
def test_the_application_cannot_touch_the_schema_nor_the_server(cursor, statement):
    cursor.execute('SET LOCAL ROLE kwaba_app')
    with pytest.raises(ProgrammingError), transaction.atomic():
        cursor.execute(statement)
    cursor.execute('RESET ROLE')
