"""Takes over a legal page written in the code as version 1 of the document (ADR-067, ADR-097), from a migration.

The page is already in force: version 1 is published without notice nor email. The texts are in apps/legal/initial/:
never edit them, a change is a new version published from the back-office.
"""
from datetime import date
from pathlib import Path

from django.utils import timezone

INITIAL = Path(__file__).resolve().parent / 'initial'


def publish_initial_version(apps, document: str, in_force_since: date) -> None:
    version_model = apps.get_model('legal', 'LegalDocumentVersionModel')
    if version_model.objects.filter(document=document).exists():
        return
    version_model.objects.create(
        document=document, status='published', number=1, minor=True, effective_on=in_force_since,
        published_at=timezone.now(), body_fr=_text(document, 'fr'), body_en=_text(document, 'en'))


def _text(document: str, language: str) -> str:
    return (INITIAL / f'{document}.{language}.md').read_text(encoding='utf-8').strip()
