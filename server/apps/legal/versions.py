"""Draft, checks and publication of the versions of a legal document (ADR-067)."""
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from . import cited_articles, markup, notices
from .documents import NOTICE_DAYS, notice_article
from .models import DRAFT, PUBLISHED, LegalDocumentVersionModel as Version

LANGUAGES = ('fr', 'en')


class LegalError(Exception):
    """Refusal explained to the admin, as {field: [messages]}."""

    def __init__(self, errors: dict[str, list[str]]):
        super().__init__(errors)
        self.errors = errors


def draft(document: str) -> Version | None:
    return Version.objects.filter(document=document, status=DRAFT).first()


def published(document: str) -> list[Version]:
    return list(Version.objects.filter(document=document, status=PUBLISHED).order_by('-number'))


def in_force(document: str, today: date | None = None) -> Version | None:
    """The last published version whose effective date has come."""
    return (Version.objects.filter(document=document, status=PUBLISHED, effective_on__lte=today or timezone.localdate())
            .order_by('-number').first())


def upcoming(document: str, today: date | None = None) -> Version | None:
    """A published version not in force yet: the one the accounts were warned about."""
    return (Version.objects.filter(document=document, status=PUBLISHED, effective_on__gt=today or timezone.localdate())
            .order_by('-number').first())


def start_draft(document: str, by_id) -> Version:
    """The draft, created from the last published text when there is none."""
    existing = draft(document)
    if existing:
        return existing
    last = Version.objects.filter(document=document, status=PUBLISHED).order_by('-number').first()
    return Version.objects.create(document=document, body_fr=last.body_fr if last else '',
                                  body_en=last.body_en if last else '', updated_by_id=by_id)


def save_draft(document: str, by_id, **texts: str) -> Version:
    """Saves the texts of the draft, even with errors: the checks only block the publication."""
    version = start_draft(document, by_id)
    for name in ('body_fr', 'body_en', 'change_summary_fr', 'change_summary_en'):
        if name in texts:
            setattr(version, name, (texts[name] or '').strip())
    version.updated_by_id = by_id
    version.save()
    return version


def discard_draft(document: str) -> bool:
    return Version.objects.filter(document=document, status=DRAFT).delete()[0] > 0


def problems(version: Version) -> dict[str, list[str]]:
    """What prevents publishing the texts: syntax of each language and articles cited by the code."""
    found: dict[str, list[str]] = {}
    for language in LANGUAGES:
        body = getattr(version, f'body_{language}')
        errors = markup.parse(body).errors
        errors += [f'L\'article {number} est cité par le code ({usage}) : gardez-le.'
                   for number, usage in cited_articles.missing(version.document, body).items()]
        if errors:
            found[f'body_{language}'] = errors
    return found


def earliest_effective_date(today: date | None = None) -> date:
    return (today or timezone.localdate()) + timedelta(days=NOTICE_DAYS)


def publish(document: str, by_id, *, minor: bool, effective_on: date | None, today: date | None = None) -> Version:
    """Publishes the draft. An important change takes effect NOTICE_DAYS after today at the earliest and is announced
    by email to the accounts; a minor correction takes effect today, without email. Neither takes effect before a
    version already announced. A document without notice article (the legal notice) only has minor versions."""
    today = today or timezone.localdate()
    minor = minor or notice_article(document) is None
    with transaction.atomic():
        version = Version.objects.select_for_update().filter(document=document, status=DRAFT).first()
        if version is None:
            raise LegalError({'detail': ['Aucun brouillon à publier.']})
        # Never before the version already announced: it would take effect with its changes, without the notice
        announced = upcoming(document, today)
        not_before = announced.effective_on if announced else today
        errors = problems(version)
        if not minor:
            for field, messages in _retired_variables(version).items():
                errors[field] = errors.get(field, []) + messages
            errors.update(_announcement_problems(version, effective_on, max(earliest_effective_date(today), not_before)))
        if errors:
            raise LegalError(errors)
        last = Version.objects.filter(document=document, status=PUBLISHED).aggregate(n=Max('number'))['n'] or 0
        version.status, version.number, version.minor = PUBLISHED, last + 1, minor
        version.effective_on = not_before if minor else effective_on
        version.published_at, version.published_by_id = timezone.now(), by_id
        version.save()
        if not minor:
            notices.queue(version)
    return version


def _retired_variables(version: Version) -> dict[str, list[str]]:
    """Variables of a former rule left in a text, by language, with the one to write instead."""
    found: dict[str, list[str]] = {}
    for language in LANGUAGES:
        body = getattr(version, f'body_{language}')
        messages = [f'« {{{{ {old} }}}} » affiche un ancien barème : remplacez-le par « {{{{ {new} }}}} », seul sur sa '
                    'ligne.'
                    for old, new in markup.RETIRED_VARIABLES.items() if markup.uses_variable(body, old)]
        if messages:
            found[f'body_{language}'] = messages
    return found


def _announcement_problems(version: Version, effective_on: date | None, earliest: date) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}
    if effective_on is None or effective_on < earliest:
        errors['effective_on'] = [f'Au plus tôt le {earliest:%d/%m/%Y} : {NOTICE_DAYS} jours de préavis '
                                  f'({notice_article(version.document)}), et jamais avant une version déjà annoncée.']
    for language in LANGUAGES:
        if not getattr(version, f'change_summary_{language}'):
            errors[f'change_summary_{language}'] = ['Résumez les changements : ce texte part dans l\'email.']
    return errors
