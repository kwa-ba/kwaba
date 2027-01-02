# The privacy policy written in the code until now (updated on 1 January 2027) becomes version 1 of the back-office
# (ADR-097).
from datetime import date

from django.db import migrations

from apps.legal.initial_versions import publish_initial_version


def import_privacy_policy(apps, schema_editor):
    publish_initial_version(apps, 'privacy_policy', in_force_since=date(2027, 1, 1))


class Migration(migrations.Migration):
    dependencies = [('legal', '0008_privacy_policy_document')]

    # A published version cannot be deleted (trigger of 0002): going back leaves it in place
    operations = [migrations.RunPython(import_privacy_policy, migrations.RunPython.noop)]
