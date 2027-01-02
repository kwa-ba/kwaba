"""Emails announcing an important change of a legal document (CGV art. 23.1, ADR-067).

Publishing queues one row per active account; the agenda worker sends them in batches (send_batch, registered in
LegalConfig.ready), so that the publication answers at once whatever the number of accounts.
"""
import logging

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import formats, timezone

from apps.users import api as users
from shared.language.api import in_language, t
from shared.notifications.api import send_mail

from . import documents
from .models import LegalDocumentVersionModel, LegalNoticeModel

logger = logging.getLogger('apps.legal')

# Accounts that book: travellers, and hosts who can book too. The team accounts are left out
RECIPIENT_ROLES = ('voyageur', 'hote')
BATCH_SIZE = 200


def queue(version: LegalDocumentVersionModel) -> int:
    rows = [LegalNoticeModel(version=version, user_id=user_id) for user_id in users.ids_actifs(RECIPIENT_ROLES)]
    LegalNoticeModel.objects.bulk_create(rows, ignore_conflicts=True)
    return len(rows)


def recipient_count() -> int:
    """For the back-office, before publishing: how many accounts an important change would reach."""
    return len(users.ids_actifs(RECIPIENT_ROLES))


def progress(version: LegalDocumentVersionModel) -> dict[str, int]:
    """For the back-office: how many emails are queued, sent and failed."""
    notices = LegalNoticeModel.objects.filter(version=version)
    return {'total': notices.count(), 'sent': notices.filter(sent_at__isnull=False).count(),
            'failed': notices.filter(failed_at__isnull=False).count()}


def send_batch(size: int = BATCH_SIZE) -> dict | None:
    """Sends the next emails of the queue. An account closed since the publication is skipped."""
    batch = list(LegalNoticeModel.objects.filter(sent_at__isnull=True, failed_at__isnull=True)
                 .select_related('version').order_by('id')[:size])
    if not batch:
        return None
    accounts = users.comptes([notice.user_id for notice in batch])
    sent = failed = 0
    for notice in batch:
        account = accounts.get(notice.user_id)
        if _send(notice.version, account):
            notice.sent_at = timezone.now()
            sent += 1
        else:
            notice.failed_at = timezone.now()
            failed += 1
    LegalNoticeModel.objects.bulk_update(batch, ['sent_at', 'failed_at'])
    return {'legal_notices_sent': sent, 'legal_notices_failed': failed}


def _send(version: LegalDocumentVersionModel, account) -> bool:
    if account is None or not account.is_active:
        return False
    with in_language(account.language):
        language = 'en' if account.language == 'en' else 'fr'
        document = documents.title(version.document, language)
        effective_on = formats.date_format(version.effective_on, 'j F Y')
        prefix = '/en' if language == 'en' else ''
        body = render_to_string('emails/legal/document_changed.txt', {
            'first_name': account.first_name, 'document': document, 'effective_on': effective_on,
            'summary': getattr(version, f'change_summary_{language}'),
            'consequence': _consequence(version.document, effective_on),
            'link': f"{settings.FRONTEND_URL.rstrip('/')}{prefix}{documents.page_path(version.document)}",
        })
        subject = t('legal.email_subject', document=document, date=effective_on)
    try:
        return send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [account.email]) > 0
    except Exception:
        logger.exception('Annonce de changement non envoyée (version=%s, user_id=%s)', version.pk, account.id)
        return False


def _consequence(document: str, effective_on: str) -> str:
    """What the change means for the customer: each document has its own template."""
    return render_to_string(f'emails/legal/consequences/{document}.txt', {'effective_on': effective_on}).strip()
