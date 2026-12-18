"""JSON of the versions, for the back-office and the public page."""
from apps.users import api as users

from . import markup, notices, versions
from .models import LegalDocumentVersionModel as Version


def summary(version: Version | None, names: dict | None = None) -> dict | None:
    """A version without its texts: history lines, version in force, announced version."""
    if version is None:
        return None
    names = names if names is not None else _names([version])
    return {
        'id': str(version.id), 'number': version.number, 'status': version.status, 'minor': version.minor,
        'effective_on': version.effective_on, 'published_at': version.published_at,
        'published_by': names.get(version.published_by_id, ''),
        'change_summary_fr': version.change_summary_fr, 'change_summary_en': version.change_summary_en,
        'notices': notices.progress(version) if version.published_at and not version.minor else None,
    }


def history(document: str) -> list[dict]:
    published = versions.published(document)
    names = _names(published)
    return [summary(v, names) for v in published]


def full(version: Version | None) -> dict | None:
    """A version with its texts and what prevents publishing them (for a draft)."""
    if version is None:
        return None
    names = _names([version])
    return {
        **summary(version, names), 'body_fr': version.body_fr, 'body_en': version.body_en,
        'updated_at': version.updated_at, 'updated_by': names.get(version.updated_by_id, ''),
        'problems': versions.problems(version) if version.status == 'draft' else {},
    }


def public(version: Version, language: str) -> dict:
    parsed = markup.parse(getattr(version, f'body_{language}'))
    return {'number': version.number, 'effective_on': version.effective_on, 'language': language,
            'blocks': parsed.blocks, 'headings': markup.headings(parsed.blocks)}


def _names(items: list[Version]) -> dict:
    ids = {i for v in items for i in (v.published_by_id, v.updated_by_id) if i}
    return {pk: account.get_full_name() or account.email for pk, account in users.comptes(ids).items()}
