# The legal notice written in the code until now (updated on 1 January 2027) becomes version 1 of the back-office
# (ADR-097).
from datetime import date

from django.db import migrations

from apps.legal.initial_versions import publish_initial_version


def import_legal_notice(apps, schema_editor):
    publish_initial_version(apps, 'legal_notice', in_force_since=date(2027, 1, 1))


class Migration(migrations.Migration):
    dependencies = [('legal', '0004_legal_notice_document')]

    # A published version cannot be deleted (trigger of 0002): going back leaves it in place
    operations = [migrations.RunPython(import_legal_notice, migrations.RunPython.noop)]
