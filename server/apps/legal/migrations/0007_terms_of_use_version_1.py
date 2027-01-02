# The terms of use written in the code until now (updated on 23 October 2026) become version 1 of the back-office
# (ADR-097).
from datetime import date

from django.db import migrations

from apps.legal.initial_versions import publish_initial_version


def import_terms_of_use(apps, schema_editor):
    publish_initial_version(apps, 'terms_of_use', in_force_since=date(2026, 10, 23))


class Migration(migrations.Migration):
    dependencies = [('legal', '0006_terms_of_use_document')]

    # A published version cannot be deleted (trigger of 0002): going back leaves it in place
    operations = [migrations.RunPython(import_terms_of_use, migrations.RunPython.noop)]
