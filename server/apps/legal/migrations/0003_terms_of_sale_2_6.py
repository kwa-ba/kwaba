# The terms of sale written in the code until now (version 2.6, updated on 30 November 2026) become version 1 of the
# back-office (ADR-067). They are already in force: published without notice nor email.
#
# The texts are in apps/legal/initial/: never edit them. They are version 1 as customers accepted it; a change is
# a new version, published from the back-office.
from datetime import date
from pathlib import Path

from django.db import migrations
from django.utils import timezone

INITIAL = Path(__file__).resolve().parent.parent / 'initial'
DOCUMENT = 'terms_of_sale'
IN_FORCE_SINCE = date(2026, 11, 30)


def import_version_2_6(apps, schema_editor):
    Version = apps.get_model('legal', 'LegalDocumentVersionModel')
    if Version.objects.filter(document=DOCUMENT).exists():
        return
    Version.objects.create(
        document=DOCUMENT, status='published', number=1, minor=True, effective_on=IN_FORCE_SINCE,
        published_at=timezone.now(),
        body_fr=(INITIAL / f'{DOCUMENT}.fr.md').read_text(encoding='utf-8').strip(),
        body_en=(INITIAL / f'{DOCUMENT}.en.md').read_text(encoding='utf-8').strip(),
    )


class Migration(migrations.Migration):
    dependencies = [('legal', '0002_published_versions_are_frozen')]

    # A published version cannot be deleted (trigger of 0002): going back leaves it in place
    operations = [migrations.RunPython(import_version_2_6, migrations.RunPython.noop)]
