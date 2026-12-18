# A published version is the text customers accepted (CGV art. 23.1, ADR-067): the database refuses to change or
# delete it, whoever writes (the application, a script or an administrator in psql). A draft stays free, and its
# publication (draft → published) is the only change allowed to a row.
from django.db import migrations

FROZEN = [
    """
    CREATE OR REPLACE FUNCTION legal_published_version_is_frozen()
    RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF OLD.status = 'published' THEN
            RAISE EXCEPTION 'La version % de % est publiée : % refusée. Publiez une nouvelle version.',
                OLD.number, OLD.document, TG_OP;
        END IF;
        IF TG_OP = 'DELETE' THEN
            RETURN OLD;
        END IF;
        RETURN NEW;
    END $$
    """,
    """
    CREATE TRIGGER trg_legal_published_version_is_frozen
        BEFORE UPDATE OR DELETE ON legal_document_version
        FOR EACH ROW EXECUTE FUNCTION legal_published_version_is_frozen()
    """,
]

UNDO = [
    'DROP TRIGGER IF EXISTS trg_legal_published_version_is_frozen ON legal_document_version',
    'DROP FUNCTION IF EXISTS legal_published_version_is_frozen()',
]


class Migration(migrations.Migration):
    dependencies = [('legal', '0001_initial')]

    operations = [migrations.RunSQL(sql=FROZEN, reverse_sql=UNDO)]
